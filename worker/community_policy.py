"""M3 stateless pilot policy. No runtime approval registry or lifecycle integration.

Review metadata comes from trusted core code, never from a Marketplace row.
Both source and fully resolved Compose are checked; callers must not execute
a different config after validation. JSON is a strict subset of YAML.
"""
import copy
import hashlib
import ipaddress
import json
import re

MAX_BYTES=64*1024
ID=r"community-[a-z0-9]+(?:-[a-z0-9]+)*"
VERSION=r"(?:0|[1-9][0-9]{0,5})(?:\.(?:0|[1-9][0-9]{0,5})){2}"
IMAGE=r"[a-z0-9][a-z0-9./_-]*@sha256:[a-f0-9]{64}"
HASH=r"[a-f0-9]{64}"
REVIEW_FIELDS={"id","version","architectures","image","port","container_port",
               "user","tmpfs","manifest_sha256","compose_sha256","license","source"}
MANIFEST_FIELDS={"id","name","category","description","upstream","port","dependencies",
                 "readiness_url","loopback_only","lan_shareable","setup_note"}


def require(ok):
    if not ok:raise ValueError("Module does not match the reviewed stateless policy")


def unique(pairs):
    result={}
    for key,value in pairs:
        require(key not in result)
        result[key]=value
    return result


def parse(raw):
    require(isinstance(raw,bytes) and 0<len(raw)<=MAX_BYTES)
    try:return json.loads(raw.decode("utf-8"),object_pairs_hook=unique,
                          parse_constant=lambda value:require(False))
    except (UnicodeError,RecursionError,TypeError,ValueError):
        raise ValueError("Invalid reviewed module JSON") from None


def matches(value,pattern,limit=256):
    return isinstance(value,str) and len(value)<=limit and bool(re.fullmatch(pattern,value))


def port(value):
    return type(value) is int and 1024<=value<=65535


def review_policy(review):
    require(isinstance(review,dict) and set(review)==REVIEW_FIELDS)
    require(matches(review["id"],ID,40) and matches(review["version"],VERSION,24))
    require(matches(review["image"],IMAGE) and port(review["port"]) and port(review["container_port"]))
    require(matches(review["user"],r"[1-9][0-9]{0,8}:[1-9][0-9]{0,8}",20))
    require(type(review["tmpfs"]) is bool)
    require(matches(review["manifest_sha256"],HASH,64) and matches(review["compose_sha256"],HASH,64))
    architectures=review["architectures"]
    require(isinstance(architectures,list) and 1<=len(architectures)<=2
            and all(x in ("amd64","arm64") for x in architectures)
            and len(set(architectures))==len(architectures))
    require(matches(review["license"],r"[A-Za-z0-9.+-]+",64))
    require(matches(review["source"],r"https://[A-Za-z0-9.-]+/[A-Za-z0-9._/-]+",256))


def expected_source(review):
    ident=review["id"]
    service={"image":review["image"],"user":review["user"],"init":True,
             "restart":"unless-stopped","read_only":True,"cap_drop":["ALL"],
             "security_opt":["no-new-privileges:true"],
             "ports":["${AFTERGRID_MODULE_BIND:-127.0.0.1}:"+str(review["port"])+":"+str(review["container_port"])],
             "networks":{"apps":{"aliases":["aftergrid-"+ident]}}}
    if review["tmpfs"]:service["tmpfs"]=["/tmp"]
    return {"services":{ident:service},"networks":{"apps":{"external":True,"name":"aftergrid-apps"}}}


def validate_source(review,manifest_raw,compose_raw,architecture):
    review_policy(review)
    require(architecture in review["architectures"])
    for raw,field in ((manifest_raw,"manifest_sha256"),(compose_raw,"compose_sha256")):
        require(isinstance(raw,bytes) and 0<len(raw)<=MAX_BYTES)
        require(hashlib.sha256(raw).hexdigest()==review[field])
    manifest=parse(manifest_raw)
    require(isinstance(manifest,dict) and set(manifest)==MANIFEST_FIELDS)
    ident=review["id"]
    require(manifest["id"]==ident and type(manifest["port"]) is int and manifest["port"]==review["port"])
    require(manifest["dependencies"]==[] and manifest["loopback_only"] is True and manifest["lan_shareable"] is True)
    require(manifest["upstream"]==review["source"])
    require(manifest["readiness_url"]=="http://aftergrid-"+ident+":"+str(review["container_port"])+"/")
    for field,limit in (("name",80),("category",40),("description",500),("setup_note",500)):
        value=manifest[field]
        require(isinstance(value,str) and 0<len(value)<=limit and all(ord(c)>=32 for c in value))
    # Before invoking Compose, refuse file-based includes, extends, env_files,
    # profiles, extra services and every other non-reviewed source field.
    source=parse(compose_raw)
    require(canonical(source)==canonical(expected_source(review)))
    return manifest


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)


def validate_resolved(review,raw,bind):
    review_policy(review)
    require(isinstance(bind,str))
    try:address=ipaddress.ip_address(bind)
    except (TypeError,ValueError):raise ValueError("Invalid reviewed LAN binding") from None
    # Initial pilot uses IPv4 loopback or private LAN only, not a wildcard.
    private=any(address in ipaddress.ip_network(net) for net in
                ("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16"))
    require(address.version==4 and (str(address)=="127.0.0.1" or private))
    config=parse(raw)
    ident=review["id"]
    expected=expected_source(review)
    expected["name"]="aftergrid-"+ident
    service=expected["services"][ident]
    service["ports"]=[{"mode":"ingress","host_ip":str(address),"target":review["container_port"],
                       "published":str(review["port"]),"protocol":"tcp"}]
    # Native Compose inserts null command/entrypoint and empty IPAM defaults.
    # Ignore ONLY those exact no-op values; non-null overrides or IPAM
    # settings remain forbidden. Keep the actual effective config intact.
    normalized=copy.deepcopy(config)
    require(isinstance(normalized,dict))
    services=normalized.get("services")
    networks=normalized.get("networks")
    require(isinstance(services,dict) and isinstance(networks,dict))
    actual=services.get(ident)
    network=networks.get("apps")
    require(isinstance(actual,dict) and isinstance(network,dict))
    for field in ("command","entrypoint"):
        if field in actual and actual[field] is None:actual.pop(field)
    if "ipam" in network and network["ipam"]=={}:network.pop("ipam")
    if actual.get("security_opt")==["no-new-privileges=true"]:
        actual["security_opt"]=["no-new-privileges:true"]
    require(canonical(normalized)==canonical(expected))
    return config
