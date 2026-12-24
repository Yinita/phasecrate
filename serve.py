"""Loopback-only, no account, no telemetry. Never serve project root or inbox."""
from __future__ import annotations

import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
import os
import re
import secrets
import threading
import urllib.parse
import webbrowser

import numpy as np

from studio import SITE, RATE
from studio.vocals import separate, verified, WEIGHTS

gate=threading.Lock()
MIME={".js":"text/javascript",".css":"text/css",".html":"text/html; charset=utf-8",
      ".svg":"image/svg+xml",".ttf":"font/ttf",".webp":"image/webp",".mp3":"audio/mpeg",
      ".flac":"audio/flac",".wav":"audio/wav",".json":"application/json",".txt":"text/plain"}
MAX=150*RATE*2*4


class StudioHandler(BaseHTTPRequestHandler):
    server_version="Phasecrate/1"
    def log_message(self,*args): pass

    def valid_host(self):
        return self.headers.get("Host") == self.server.host_port

    def begin(self,code,mime,length):
        self.send_response(code)
        self.send_header("Content-Type",mime)
        self.send_header("Content-Length",str(length))
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Cross-Origin-Resource-Policy","same-origin")
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Frame-Options","DENY")

    def data(self,code,value):
        payload=json.dumps(value,ensure_ascii=False).encode("utf-8")
        self.begin(code,"application/json",len(payload))
        self.end_headers()
        if self.command!="HEAD": self.wfile.write(payload)

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        if not self.valid_host(): return self.data(403,{"error":"host"})
        parts=urllib.parse.urlsplit(self.path)
        if self.server.library and parts.path.startswith("/crate/"):
            return self.server.library.get(self,parts.path)
        path=urllib.parse.unquote(parts.path).lstrip("/") or "index.html"
        if path=="edits/": path="edits/index.html"
        if path=="local-status":
            return self.data(200,{"token":self.server.token,"separation":self.server.model})
        if parts.scheme or parts.netloc or not re.fullmatch(r"[a-zA-Z0-9_/. -]+",path):
            return self.data(404,{})
        dest=(SITE/path).resolve()
        if not dest.is_relative_to(SITE.resolve()) or dest.suffix not in MIME or not dest.is_file():
            return self.data(404,{})
        return self.serve_file(dest,MIME[dest.suffix])

    def serve_file(self,dest,content_type):
        end=total=dest.stat().st_size
        start=0
        request_range=self.headers.get("Range","")
        if request_range:
            m=re.fullmatch(r"bytes=(\d+)-(\d*)",request_range)
            if m:
                start=int(m[1])
                end=min(total,int(m[2])+1) if m[2] else total
            if not m or start>=end:
                self.begin(416,"application/octet-stream",0)
                self.send_header("Content-Range",f"bytes */{total}")
                self.end_headers()
                return
        self.begin(206 if request_range else 200,content_type,end-start)
        self.send_header("Accept-Ranges","bytes")
        if request_range: self.send_header("Content-Range",f"bytes {start}-{end-1}/{total}")
        self.end_headers()
        if self.command=="HEAD":return
        try:
            with dest.open("rb") as file:
                file.seek(start)
                while start<end:
                    chunk=file.read(min(65536,end-start))
                    if not chunk:break
                    self.wfile.write(chunk)
                    start+=len(chunk)
        except (ConnectionResetError,BrokenPipeError,ConnectionAbortedError):pass

    def do_POST(self):
        if self.server.library and self.path.startswith("/crate/"):
            return self.server.library.post(self,gate)
        if self.path!="/local-isolate":return self.data(404,{})
        if (not self.valid_host() or self.headers.get("Origin")!="http://"+self.server.host_port
                or not secrets.compare_digest(self.headers.get("X-Phasecrate",""),self.server.token)
                or self.headers.get("Content-Type")!="application/octet-stream"):
            return self.data(403,{"error":"请从本机工作台发起分离。"})
        if not self.server.model:return self.data(503,{"error":"请先运行 setup.cmd 安装人声分离模型。"})
        try: size=int(self.headers.get("Content-Length","0"))
        except ValueError: size=-1
        if size<2*RATE or size>MAX or size%8:
            return self.data(400,{"error":"需要 0.25–150 秒的立体声音频。"})
        if not gate.acquire(blocking=False):return self.data(409,{"error":"正在处理另一个片段，请稍后再试。"})
        try:
            self.connection.settimeout(120)
            raw=self.rfile.read(size)
            if len(raw)!=size:raise ValueError("音频数据不完整。")
            x=np.frombuffer(raw,dtype="<f4").reshape(-1,2)
            if not np.isfinite(x).all() or np.max(np.abs(x))>8: raise ValueError("无效的音频数据。")
            out=separate(x,cache=False)
            if np.linalg.norm(out)<1e-2*np.linalg.norm(x):raise ValueError("人声太弱，请调整起点。")
            payload=out.astype("<f4",copy=False).tobytes()
            self.begin(200,"application/octet-stream",len(payload))
            self.end_headers()
            self.wfile.write(payload)
        except (ConnectionResetError,ConnectionAbortedError,BrokenPipeError): pass
        except ValueError as exc:self.data(400,{"error":str(exc)})
        except Exception: self.data(500,{"error":"分离失败，请检查本地模型和内存。"})
        finally:gate.release()


def make_server(port,library=False):
    catalog=None
    if library:
        from studio.library_server import LocalLibrary
        catalog=LocalLibrary()
    httpd=ThreadingHTTPServer(("127.0.0.1",port),StudioHandler)
    httpd.library=catalog
    httpd.token=secrets.token_urlsafe(32)
    httpd.model=verified(WEIGHTS)
    httpd.host_port="127.0.0.1:"+str(httpd.server_port)
    return httpd


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--port",type=int,default=0)
    p.add_argument("--no-browser",action="store_true")
    p.add_argument("--library",action="store_true",help="打开私有曲库与本机试听导出")
    args=p.parse_args()
    try:
        httpd=make_server(args.port,library=args.library)
    except (OSError,ValueError) as error:
        p.error(str(error))
    url="http://"+httpd.host_port+(httpd.library.base if httpd.library else "/")
    print("Phasecrate  "+url+"   (Ctrl + C to close)",flush=True)
    if not args.no_browser:webbrowser.open(url)
    try:httpd.serve_forever()
    except KeyboardInterrupt:pass
    finally:httpd.server_close()
