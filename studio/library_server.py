"""Optional private library mode for the Phasecrate loopback server.

Routes accept short IDs and fixed choices. They never accept commands, URLs,
file paths, new roots, recipes or upload destinations from the browser.
"""
from __future__ import annotations

import json
from pathlib import Path
import re
import secrets

from . import RENDERS
from .recordings import checked_source, load, page_html

STYLES={
    "halo":"Big Room 130 BPM",
    "prism":"Big Room 128 BPM",
    "kiln":"Raw Hard Techno 160 BPM",
    "foundry":"Industrial Hard Techno 156 BPM",
    "swell":"Liquid DnB 168 BPM",
    "rain":"UK Garage 132 BPM",
    "parlor":"Ragtime 120 BPM",
    "alloy":"Hard Techno 160 BPM",
    "flare":"Hard Techno 156 BPM",
}
NAMED={"swell","rain","parlor","alloy","flare"}
TYPES={".mp3":"audio/mpeg",".wav":"audio/wav",".flac":"audio/flac",".opus":"audio/ogg",
       ".ogg":"audio/ogg",".webm":"audio/webm",".aac":"audio/aac",".m4a":"audio/mp4",
       ".mp4":"video/mp4",".aiff":"audio/aiff",".aif":"audio/aiff",".txt":"text/plain; charset=utf-8"}


def validate(value,index):
    if type(value)!=dict or set(value)!={"code","style","mode","at","bpm","bars","full"}:
        raise ValueError("请重新选择录音和风格。")
    code=value["code"]
    if type(code)!=str or not re.fullmatch("[0-9a-f]{8}",code):
        raise ValueError("录音编号无效。")
    source=checked_source(index,code)
    at=value["at"]
    if at is not None or value["style"]=="piano":
        if type(at) not in (int,float) or not 0<=at<index["items"][code]["seconds"]:
            raise ValueError("起点超出了录音范围。")
    style=value["style"]
    if type(style)!=str or (style!="piano" and style not in STYLES):
        raise ValueError("请选择列表中的风格。")
    bpm=value["bpm"]
    if bpm is not None and (type(bpm) not in (float,int) or not 45<=bpm<=230):
        raise ValueError("片段速度应在 45 到 230 BPM 之间。")
    if value["mode"] not in ("mix","sample","vocal") or type(value["full"])!=bool:
        raise ValueError("请选择可用的处理方式。")
    if type(value["bars"])!=int or value["bars"] not in (4,8,16):
        raise ValueError("请选择 4、8 或 16 小节。")
    return source


class LocalLibrary:
    def __init__(self,output=None):
        self.index=load()
        self.token=secrets.token_urlsafe(32)
        self.base="/crate/"+self.token+"/"
        self.output=output or RENDERS/"Library"/"Previews"
        self.results={}
        self.html=page_html(self.index,base=self.base).encode("utf-8")

    def get(self,handler,path):
        if not path.startswith(self.base):
            return handler.data(404,{})
        name=path[len(self.base):]
        if not name:
            handler.begin(200,"text/html; charset=utf-8",len(self.html))
            handler.send_header("Referrer-Policy","no-referrer")
            handler.end_headers()
            if handler.command!="HEAD":
                handler.wfile.write(self.html)
            return
        match=re.fullmatch(r"listen/([a-f0-9]{8})",name)
        if match:
            try:
                path=checked_source(self.index,match[1])
            except (ValueError,OSError):
                return handler.data(404,{})
        elif name in self.results:
            path=self.results[name].resolve()
            if not path.is_relative_to(self.output.resolve()) or not path.is_file():
                return handler.data(404,{})
        else:
            return handler.data(404,{})
        return handler.serve_file(path,TYPES[path.suffix.lower()])

    def process(self,payload):
        source=validate(payload,self.index)
        style=payload["style"]
        if style=="piano":
            from .piano import command
            receipt=command(source=source,start=payload["at"],seconds=30,output_root=self.output)
        else:
            from .remix import render
            options={}
            if style in NAMED:
                from .recall import backing
                file,meta=backing(style)
                options=dict(backing=file,backing_bpm=meta["bpm"],preset=meta)
            receipt=render(STYLES[style],source=source,kind=payload["mode"],bpm=payload["bpm"],
                start=payload["at"],bars=payload["bars"],guide="auto",preview=not payload["full"],
                output_root=self.output,**options)
        wav=Path(receipt["audio"]).resolve()
        urls={}
        ident=secrets.token_urlsafe(12)
        for key,path in (("wav",wav),("mp3",wav.with_suffix(".mp3")),("credits",wav.parent/"CREDITS.txt")):
            if not path.is_relative_to(self.output.resolve()) or not path.is_file():
                raise ValueError("本次导出未完成。")
            name=f"result/{ident}/{key}"
            self.results[name]=path
            urls[key]=self.base+name
        info={k:receipt[k] for k in ("LUFS","truePeak","elapsed","notes")}
        detail=json.loads((wav.parent/"edit.json").read_text(encoding="utf8"))
        return {**info,**urls,"start":detail["start"]}

    def post(self,h,gate):
        if (h.path!=self.base+"render" or not h.valid_host()
                or h.headers.get("Origin")!="http://"+h.server.host_port
                or h.headers.get("Content-Type")!="application/json"
                or not secrets.compare_digest(h.headers.get("X-Phasecrate","").encode("utf8"),
                                              self.token.encode("ascii"))):
            return h.data(403,{"error":"请从本机选曲页发起试听。"})
        try:
            size=int(h.headers.get("Content-Length","0"))
        except ValueError:
            size=-1
        if not 0<size<=1536 or h.headers.get("Transfer-Encoding"):
            return h.data(400,{"error":"请求长度无效。"})
        if not gate.acquire(blocking=False):
            return h.data(409,{"error":"正在处理另一段录音，请稍后再试。"})
        try:
            h.connection.settimeout(15)
            payload=json.loads(h.rfile.read(size))
            result=self.process(payload)
            h.data(200,result)
        except (ConnectionError,TimeoutError):
            return
        except (UnicodeError,json.JSONDecodeError,RecursionError):
            h.data(400,{"error":"请求格式无效。"})
        except ValueError as exc:
            msg=str(exc)
            if "/" in msg or "\\" in msg or len(msg)>180:
                msg="读取失败，请检查录音、时间位置和 FFmpeg。"
            h.data(400,{"error":msg})
        except Exception:
            h.data(500,{"error":"未导出，请核对本地素材、分离模型和可用空间。"})
        finally:
            gate.release()
