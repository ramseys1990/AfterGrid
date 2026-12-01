"""Offline verification of exact registry image identity, before archive admission.

The caller must supply a digest pinned in the installed, reviewed release.
Package-provided digests are evidence, never authority. No Docker, filesystem,
network or tag mutation here. Preserve raw registry response bytes.
"""
import hashlib
import json
import re

MAX_MANIFEST=2_000_000
SHA=re.compile(r"sha256:[a-f0-9]{64}")
INDEX_TYPES={"application/vnd.oci.image.index.v1+json","application/vnd.docker.distribution.manifest.list.v2+json"}
MANIFEST_TYPES={"application/vnd.oci.image.manifest.v1+json","application/vnd.docker.distribution.manifest.v2+json"}
CONFIG_TYPES={"application/vnd.oci.image.config.v1+json","application/vnd.docker.container.image.v1+json"}
PLATFORMS={"linux/amd64","linux/arm64"}

def digest(raw):
    return "sha256:"+hashlib.sha256(raw).hexdigest()

def unique(pairs):
    value={}
    for key,item in pairs:
        if key in value:raise ValueError("Duplicate registry JSON key")
        value[key]=item
    return value

def invalid_constant(_):
    raise ValueError("Invalid registry JSON constant")

def checked_json(raw,expected):
    if not isinstance(expected,str) or not SHA.fullmatch(expected):
        raise ValueError("Invalid expected registry digest")
    if not isinstance(raw,bytes) or not 0<len(raw)<=MAX_MANIFEST or digest(raw)!=expected:
        raise ValueError("Registry evidence digest or size mismatch")
    try:
        value=json.loads(raw.decode("utf-8"),object_pairs_hook=unique,parse_constant=invalid_constant)
    except (UnicodeError,RecursionError,ValueError) as exc:
        raise ValueError("Invalid registry evidence JSON") from exc
    if not isinstance(value,dict):raise ValueError("Expected registry object")
    return value

def descriptor(value,types=None):
    if not isinstance(value,dict):raise ValueError("Invalid registry descriptor")
    sha=value.get("digest")
    size=value.get("size")
    if not isinstance(sha,str) or not SHA.fullmatch(sha) or type(size) is not int or not 0<size<=MAX_MANIFEST:
        raise ValueError("Invalid registry descriptor identity")
    if types is not None and value.get("mediaType") not in tuple(types):
        raise ValueError("Unsupported registry descriptor type")
    return sha,size

def verify(pinned_digest,platform,root_bytes,manifest_bytes,config_bytes):
    """Return the authenticated image config ID and ordered uncompressed layer IDs.

    A manifest index may select exactly one matching platform. Config bytes are
    themselves checked and must identify that same platform. Layer IDs are
    prerequisites for future archive verification, not evidence that any
    supplied layer or Docker archive is safe yet.
    """
    if platform not in tuple(PLATFORMS):raise ValueError("Unsupported platform")
    os_name,arch=platform.split("/")
    root=checked_json(root_bytes,pinned_digest)
    if type(root.get("schemaVersion")) is not int or root["schemaVersion"]!=2:
        raise ValueError("Unsupported registry schema")
    selected=pinned_digest
    if root.get("mediaType") in tuple(INDEX_TYPES):
        entries=root.get("manifests")
        if not isinstance(entries,list) or not 1<=len(entries)<=1000:
            raise ValueError("Invalid registry index")
        matches=[]
        for item in entries:
            if not isinstance(item,dict):raise ValueError("Invalid index entry")
            target=item.get("platform")
            if isinstance(target,dict) and target.get("os")==os_name and target.get("architecture")==arch:
                # Reject variants that are not the default supported CPU ABI.
                if target.get("variant","") not in (("", "v8") if arch=="arm64" else ("",)):
                    continue
                matches.append(item)
        if len(matches)!=1:raise ValueError("Missing or ambiguous platform")
        selected,size=descriptor(matches[0],MANIFEST_TYPES)
        if not isinstance(manifest_bytes,bytes) or len(manifest_bytes)!=size:
            raise ValueError("Platform manifest size mismatch")
        manifest=checked_json(manifest_bytes,selected)
    elif root.get("mediaType") in tuple(MANIFEST_TYPES):
        if manifest_bytes is not None:raise ValueError("Unexpected child manifest")
        manifest=root
    else:raise ValueError("Unsupported registry media type")
    if type(manifest.get("schemaVersion")) is not int or manifest["schemaVersion"]!=2 or manifest.get("mediaType") not in tuple(MANIFEST_TYPES):
        raise ValueError("Unsupported image manifest")
    ident,size=descriptor(manifest.get("config"),CONFIG_TYPES)
    if not isinstance(config_bytes,bytes) or len(config_bytes)!=size:
        raise ValueError("Image config size mismatch")
    config=checked_json(config_bytes,ident)
    if config.get("os")!=os_name or config.get("architecture")!=arch:
        raise ValueError("Image config platform mismatch")
    rootfs=config.get("rootfs")
    layers=manifest.get("layers")
    if not isinstance(rootfs,dict) or rootfs.get("type")!="layers" or not isinstance(layers,list) or len(layers)>128:
        raise ValueError("Unsupported image layers")
    diffs=rootfs.get("diff_ids")
    if not isinstance(diffs,list) or len(diffs)!=len(layers) or any(not isinstance(x,str) or not SHA.fullmatch(x) for x in diffs):
        raise ValueError("Invalid image layer identities")
    return {"platform":platform,"manifest_digest":selected,"image_id":ident,"diff_ids":diffs}
