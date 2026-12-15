"""Disposable real Kiwix acquisition and no-network reader smoke.
Uses exact official metalink evidence from run 46267651306. Does not publish a
catalog, install an appliance, or claim a full Kopia recovery.
"""
import base64
import json
import os
from pathlib import Path
import shutil
import socket
import sqlite3
import subprocess
import sys
import time
import urllib.request
from urllib.parse import urljoin, urlsplit, unquote
from html.parser import HTMLParser
import re
import xml.etree.ElementTree as ET

sys.path.insert(0,"/app")
from downloads import Downloads, metadata, checksum, indexed_books
from backup_export import export_content_metadata

CANDIDATES=[
    ("/zim/wikipedia/wikipedia_en_knots_maxi_2026-10.zim",14093352,
     "29a3ffa52a725d0ef9dd5359d27b864ec8454c61430c0bfb15fd1929f4b73390"),
    ("/zim/wikipedia/wikipedia_en_climate-change_mini_2026-10.zim",12143778,
     "dbcc313b4dd30cf7abbb1e6481c493d82937262158ea97624ca879a0bcf98b67"),
]

# Separate optional acceptance group; preserve original starter smoke.
EDUCATION=[
    ("/zim/wikipedia/wikipedia_en_mathematics_mini_2026-06.zim",58395788,
     "d77564b03e42f94541b0d11f6c85d32a4b265980bb3a9d371ed4ac290426d48d"),
    ("/zim/wikipedia/wikipedia_en_chemistry_mini_2026-10.zim",23322446,
     "560be082e8bb14cf3736489e680aa83b8f918b0ad00cc2a2adfe811844109259"),
    ("/zim/wikipedia/wikipedia_en_physics_mini_2026-10.zim",53103685,
     "b7c409786d17cbaee9fb8d8baa9d7f9210747240d482cd98ba4b518796ff710c"),
]
# Official metadata verified in run 48320098922. Includes optional
# iFixit for noncommercial-use technical review; not a publication approval.
PREPAREDNESS={
    # Large optional reference; official metadata in run 49210238924.
    "preparedness-wikipedia-mini":[
        ("/zim/wikipedia/wikipedia_en_all_mini_2026-09.zim",14386799064,
         "350d8956ee3d7abe2839c464c3a983f93d6934a16c7f04b10715b49439dfd349"),
    ],
    # Exact official metadata from run 49210238924; optional broad reference.
    "preparedness-wikibooks":[
        ("/zim/wikibooks/wikibooks_en_all_nopic_2026-10.zim",3544612812,
         "bda3410005656daeb523c81774e151b750cd5a8828f081ded0848cd7fdccba7c"),
    ],
    # Expansion metadata verified in run 48421301289; review only new archives.
    "preparedness-expansion-food-wood":[
        ("/zim/zimit/based.cooking_en_all_2026-11.zim",23023253,
         "54f071a598988c7a548ee57854391ad4bb283ca1d78b5a79455ceaec7274725a"),
        ("/zim/stack_exchange/cooking.stackexchange.com_en_all_2026-10.zim",238098128,
         "b5dc3a79b681be1afea32dd65e837c604e7dd7072f51622414a7a1d61fc52541"),
        ("/zim/stack_exchange/woodworking.stackexchange.com_en_all_2026-10.zim",106657287,
         "2ba925d1028f9442c153569701868b5b7abc6dbb2551c620680a92be9272b062"),
    ],
    "preparedness-expansion-repair":[
        ("/zim/stack_exchange/diy.stackexchange.com_en_all_2026-10.zim",2086024326,
         "df795a094698282164ddee422814f88bf84841a2413c89ac23401efd71f22731"),
    ],
    "preparedness-expansion-tech":[
        ("/zim/zimit/developer.mozilla.org_en_all_2026-11.zim",587508281,
         "f129084fd06c56de9ff77b0a4270fe3e4364c197beabb521aacb1285eb0521f9"),
    ],
    "preparedness-small":[
        ("/zim/stack_exchange/outdoors.stackexchange.com_en_all_2026-10.zim",141820374,
         "73752057bd2253af6cf80c69caf0def158bcf378188f0fbc7ab8ed07bbbe9bc5"),
        ("/zim/wikipedia/wikipedia_en_medicine_mini_2026-10.zim",174350854,
         "c66f27274775870cec7e0c230c7e7626d367633b1f26c4a74499c249ddac0822"),
        ("/zim/stack_exchange/sustainability.stackexchange.com_en_all_2026-10.zim",27687333,
         "1516f252827b1409b7b55c1a44671e7e59b857bf2bb3732f3af62c996e40412f"),
        ("/zim/stack_exchange/ham.stackexchange.com_en_all_2026-10.zim",77108284,
         "cb8a0cd7ae0078279ace1cd2a05e60505aa2494c29e82dac1942bf4cd54fcf9c"),
    ],
    "preparedness-garden-repair":[
        ("/zim/stack_exchange/gardening.stackexchange.com_en_all_2026-10.zim",933097375,
         "8079b77ba40d830c31cdfa0e3f43a100e9d9488d856b10ffb3aca4e829594e6e"),
        ("/zim/stack_exchange/mechanics.stackexchange.com_en_all_2026-10.zim",341672133,
         "3b8790dcde480f466d0d55fae23941cdb1f06ff464a77168f27110f98d8eb923"),
    ],
    "preparedness-nhs-review":[
        ("/zim/zimit/nhs.uk_en_medicines_2026-09b.zim",15322705,
         "349f7bc833aa1cfedd1cdd10fbb9ae575aac63b22e17639bfaee6568b6668b62"),
    ],
    "preparedness-ifixit":[
        ("/zim/ifixit/ifixit_en_all_2025-12.zim",3570695757,
         "9bb5f3408707fd0300c6ef47a425c3217187f144cd9154a928183816aa72eead"),
    ],
    "preparedness-ready":[
        ("/zim/zimit/ready.gov_en_all_2026-10.zim",2063895408,
         "c88ce03db2a6dd855c1075d87abb6dceac678718e0dd3fa7912009469b9ca225"),
    ],
}
GROUP=os.environ.get("AFTERGRID_CONTENT_GROUP","starter")
if GROUP=="education":
    CANDIDATES=EDUCATION
elif GROUP in PREPAREDNESS:
    CANDIDATES=PREPAREDNESS[GROUP]
elif GROUP!="starter":
    raise ValueError("Unknown content test group")

def wait_complete(manager):
    # Larger archives get a separate bounded test budget, not a runtime policy.
    deadline=time.monotonic()+(5400 if GROUP=="preparedness-wikipedia-mini" else 1200 if GROUP=="preparedness-wikibooks" else 900 if GROUP in PREPAREDNESS else 420)
    while time.monotonic()<deadline:
        rows=manager.list()
        if any(row["state"]=="failed" for row in rows):
            raise RuntimeError("Native queue failed: "+repr(rows))
        if len(rows)==len(CANDIDATES) and all(row["state"]=="complete" for row in rows):
            return
        time.sleep(.5)
    raise RuntimeError("Native queue did not finish in bounded time")

def assert_archives(content):
    books=indexed_books(content)
    assert len(books)==len(CANDIDATES)
    for key,size,digest in CANDIDATES:
        name=Path(key).name
        path=content/name
        assert path.is_file() and not path.is_symlink()
        assert path.stat().st_size==size and checksum(path)==digest
        assert len([b for b in books if b.get("path") in (name,"./"+name)])==1
    return books

def prepare(root):
    state=root/"state"
    content=root/"library"
    state.mkdir()
    content.mkdir()
    started=time.monotonic()
    free_before=shutil.disk_usage(content).free
    if GROUP=="preparedness-wikipedia-mini":
        assert free_before>=20*1024**3, "Large archive test requires 20 GiB free after image build"
    manager=Downloads(state,content)
    manager.start()
    try:
        for key,size,digest in CANDIDATES:
            assert metadata(key)==(size,digest),"Upstream identity changed; review before publication"
            manager.enqueue(key,expected=(size,digest))
        wait_complete(manager)
        assert_archives(content)
    finally:
        manager.close()
    if GROUP in PREPAREDNESS:
        print("Preparedness acquisition:",json.dumps({"group":GROUP,
            "archive_bytes":sum(size for _,size,_ in CANDIDATES),
            "free_before_bytes":free_before,"free_after_bytes":shutil.disk_usage(content).free,
            "elapsed_seconds":round(time.monotonic()-started,1)}),flush=True)
        return
    export=root/"export"
    export.mkdir()
    export_content_metadata(state,export)
    print("Real reviewed ZIM bytes downloaded, SHA-256 verified, native index created; stable queue metadata exported.")

# Review-only evidence, not an automatic rights clearance. Limit the crawl to
# a few native HTML pages in the one already verified local archive.
def sample_attribution(fetch,start,page):
    class Page(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.links=[]
            self.text=[]
        def handle_starttag(self,tag,attrs):
            if tag=="a":
                href=dict(attrs).get("href")
                if href:self.links.append(href)
        def handle_data(self,data):
            self.text.append(data)
    base="http://127.0.0.1:18777"
    # OPDS may point to the book root, which redirects to its main article.
    # Use the actual local response URL as the base for relative links.
    parts=urlsplit(start).path.split("/")
    if len(parts)>=3 and parts[1]=="content" and parts[2]:
        prefix="/".join(parts[:3])+"/"
    elif len(parts)>=2 and parts[1] and parts[1] not in {"catalog","search","skin","viewer"}:
        # Older kiwix-serve uses /<book>/<article>.
        prefix="/"+parts[1]+"/"
    else:
        raise AssertionError("Unrecognized local reader path: "+start[:200])
    pending=[(start,page)]
    seen=set()
    rows=[]
    def priority(path):
        value=unquote(path).lower()
        return 0 if any(x in value for x in ("license","copyright","terms-and-conditions","website-information","privacy","disclaimer","accessibility")) else 1 if any(x in value for x in ("/guide/","/medicines/","publications","make-a-plan","build-a-kit","water","food","power-outages")) else 2 if any(x in value for x in ("/device/","/category/","/wiki/")) else 3
    while pending and len(seen)<12:
        pending.sort(key=lambda x:priority(x[0]))
        path,raw=pending.pop(0)
        if path in seen:continue
        seen.add(path)
        try:
            if raw is None:
                path,raw=fetch(path,with_path=True)
                if not (path==prefix.rstrip("/") or path.startswith(prefix)):
                    continue
        except OSError:
            continue
        parser=Page()
        parser.feed(raw.decode("utf-8",errors="replace"))
        body=" ".join(" ".join(parser.text).split())
        lower=body.lower()
        # Only retain bounded attribution indicators and URLs, never article
        # bodies, unrelated remote URLs or an assertion of legal compliance.
        license_links=[x for x in parser.links if any(t in x.lower() for t in ("creativecommons.org/licenses/","nationalarchives.gov.uk/doc/open-government-licence","/info/licensing","terms-and-conditions","website-information","copyright","disclaimer"))]
        source_links=[x for x in parser.links if urlsplit(x).hostname in {"www.ifixit.com","ifixit.com","www.nhs.uk","nhs.uk","www.ready.gov","ready.gov","www.fema.gov","fema.gov","www.dhs.gov","dhs.gov"}]
        credit=re.search(r"(?:written by|author:|created by|contributed by|last reviewed|page reviewed|next review due|copyright|open government licence|creative commons|cc by.nc.sa|public domain|third.party|endorsement)[^<]{0,90}",body,re.I)
        rows.append({"path":path[:240],"author_marker":any(x in lower for x in ("written by","author:","contributed by","created by")),
            "license_marker":any(x in lower for x in ("creative commons","cc by-nc-sa","open government licence","all rights reserved","public domain","copyright","third-party","third party")),
            "review_date_marker":any(x in lower for x in ("last reviewed","page reviewed","next review due","last updated")),
            "license_links":[x[:240] for x in license_links[:3]],"publisher_links":[x[:240] for x in source_links[:3]],
            "notice_sample":credit.group(0)[:100] if credit else ""})
        for href in parser.links:
            target=urlsplit(urljoin(base+path,href))
            local=target.path
            if (target.scheme=="http" and target.netloc=="127.0.0.1:18777" and local.startswith(prefix)
                and not target.query and local not in seen and not any(x[0]==local for x in pending)
                and len(local)<=512 and not re.search(r"\\.(?:jpg|jpeg|png|gif|svg|css|js|webp|pdf|mp4|woff2?)$",local,re.I)):
                pending.append((local,None))
        pending=sorted(pending,key=lambda x:priority(x[0]))[:40]
    print("Archive attribution sample:",json.dumps(rows),flush=True)

def read_offline(content):
    books=assert_archives(content)
    assert {name for _,name in socket.if_nameindex()}=={"lo"}
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    proc=subprocess.Popen(["kiwix-serve","--port=18777","--library",str(content/"library.xml")],
                          cwd=content,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
    try:
        def fetch(path,with_path=False):
            with opener.open("http://127.0.0.1:18777"+path,timeout=5) as response:
                assert response.status==200
                final=urlsplit(response.geturl())
                assert final.scheme=="http" and final.netloc=="127.0.0.1:18777"
                raw=response.read(2*1024*1024)
                return (final.path,raw) if with_path else raw
        for _ in range(60):
            if proc.poll() is not None:
                raise RuntimeError("Offline Kiwix server exited: "+proc.stderr.read(2000).decode(errors="replace"))
            try:
                raw=fetch("/catalog/v2/entries")
                break
            except OSError:time.sleep(.25)
        else:raise RuntimeError("Offline reader startup timeout")
        entries=ET.fromstring(raw).findall(".//{http://www.w3.org/2005/Atom}entry")
        assert len(entries)==len(books),"Offline catalog is missing indexed archives"
        # Follow the reader's own OPDS HTML links rather than assuming the
        # ZIM metadata book name is the filename-derived server identifier.
        # See https://kiwix-tools.readthedocs.io/en/latest/kiwix-serve.html
        ns="{http://www.w3.org/2005/Atom}"
        expected_ids={book.get("id") for book in books}
        observed_ids=set()
        for entry in entries:
            ident=entry.findtext(ns+"id","").removeprefix("urn:uuid:")
            observed_ids.add(ident)
            links=[link.get("href","") for link in entry.findall(ns+"link") if link.get("type")=="text/html"]
            assert len(links)==1, "Missing unique local reader link"
            target=urlsplit(links[0])
            assert not target.scheme and not target.netloc and target.path.startswith("/") and not target.path.startswith("//")
            final_path,page=fetch(links[0],with_path=True)
            assert len(page)>500 and b"<html" in page.lower(),"No article HTML from local archive"
            print("Offline article HTML served:",entry.findtext(ns+"title",""))
            if GROUP in {"preparedness-ifixit","preparedness-nhs-review","preparedness-ready"}:
                sample_attribution(fetch,final_path,page)
        assert observed_ids==expected_ids,"Reader archive IDs differ from native library"
    finally:
        proc.terminate()
        try:proc.wait(timeout=10)
        except subprocess.TimeoutExpired:proc.kill();proc.wait()

def verify(root):
    assert {name for _,name in socket.if_nameindex()}=={"lo"}
    # Restore native metadata and actual library bytes to a distinct directory.
    # This exercises the existing export envelope, not a Kopia snapshot.
    restored=root/"restored"
    restored.mkdir()
    state=restored/"state"
    state.mkdir()
    content=restored/"library"
    shutil.copytree(root/"library",content)
    saved=json.loads((root/"export"/"content-metadata.json").read_text())
    (state/"downloads.sqlite3").write_bytes(base64.b64decode(saved["downloads_sqlite3"],validate=True))
    with sqlite3.connect(state/"downloads.sqlite3") as con:
        for key,size,digest in CANDIDATES:
            assert con.execute("SELECT state,size,digest FROM downloads WHERE key=?",(key,)).fetchone()==("complete",size,digest)
    manager=Downloads(state,content)
    name=Path(CANDIDATES[0][0]).name
    other=Path(CANDIDATES[1][0]).name
    manager.local_action(name,"remove")
    assert not (content/name).exists() and (content/".removed"/name).is_file()
    assert (content/other).is_file() and len(indexed_books(content))==len(CANDIDATES)-1
    for key,size,digest in CANDIDATES[1:]:
        remaining=content/Path(key).name
        assert remaining.stat().st_size==size and checksum(remaining)==digest
    manager.local_action(name,"restore")
    assert_archives(content)
    read_offline(content)
    print("Disconnected restored library: all exact archives readable, remove/restore preserved unrelated content.")

if __name__=="__main__":
    root=Path(sys.argv[2]).resolve()
    if sys.argv[1]=="prepare":prepare(root)
    elif sys.argv[1]=="verify":verify(root)
    elif sys.argv[1]=="read":
        assert GROUP in PREPAREDNESS
        read_offline(root/"library")
        print("All reviewed preparedness archives readable without external network.",flush=True)
    else:raise SystemExit("prepare or verify required")
