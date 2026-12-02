"""Private Unix socket client. The web container has no Docker socket."""
import http.client
import json
import os
import socket

class WorkerUnavailable(Exception):
    pass

class UnixConnection(http.client.HTTPConnection):
    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        self.sock.connect(os.environ.get("AFTERGRID_WORKER_SOCKET", "/run/aftergrid/worker.sock"))

def call(path, payload=None, timeout=20):
    conn = UnixConnection("localhost", timeout=timeout)
    try:
        conn.request("GET" if payload is None else "POST", path,
                     body=None if payload is None else json.dumps(payload),
                     headers={"Content-Type": "application/json"})
        response = conn.getresponse()
        return response.status, json.loads(response.read())
    except (OSError, ValueError, http.client.HTTPException) as exc:
        raise WorkerUnavailable("Module manager unavailable") from exc
    finally:
        conn.close()

# Fixed binary operations for the reviewed reader prerequisite. No caller
# controls the worker URL, method, filenames or executable arguments.
READER_LIMIT=4*1024**3+3*2_000_000+65536

def upload_reader(source,length):
    if type(length) is not int or not 0<length<=READER_LIMIT:
        raise ValueError("Reader package size invalid")
    conn=UnixConnection("localhost",timeout=60,blocksize=1024*1024)
    try:
        conn.request("POST","/portable-reader/upload",body=source,
                     headers={"Content-Type":"application/zip","Content-Length":str(length)})
        response=conn.getresponse()
        return response.status,json.loads(response.read(65537))
    except (OSError,ValueError,http.client.HTTPException) as exc:
        raise WorkerUnavailable("Reader transfer worker unavailable") from exc
    finally:conn.close()

def download_reader():
    conn=UnixConnection("localhost",timeout=60)
    try:
        conn.request("GET","/portable-reader/download")
        response=conn.getresponse()
        if response.status!=200:
            conn.close()
            return response.status,None,None,0
        length=int(response.getheader("Content-Length","0"))
        if not 0<length<=READER_LIMIT or response.getheader("Content-Type")!="application/zip":
            raise ValueError("Reader transfer response invalid")
        return 200,conn,response,length
    except (OSError,ValueError,http.client.HTTPException) as exc:
        conn.close()
        raise WorkerUnavailable("Reader transfer worker unavailable") from exc
