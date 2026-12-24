"""Recall a local session, audition an edit or rebalance the existing aligned stems."""
from __future__ import annotations

from datetime import datetime
import hashlib
import json
import math
from pathlib import Path
import re
import time
import uuid

from . import RENDERS, RATE
from .recordings import normal


def sessions(root=None):
    base = root or RENDERS
    for name in ("Style-Studies", "Club-Edits"):
        directory = (base / name).resolve()
        for path in sorted(directory.glob("Stems/*/mix.json")):
            if not path.resolve().is_relative_to(directory):
                continue
            data = json.loads(path.read_text(encoding="utf8"))
            if data.get("id") != path.parent.name or not data.get("stems"):
                continue
            yield directory, data


def matches(idea, root=None):
    terms = re.sub(r"(?:钢琴纯音乐|纯钢琴|钢琴独奏|独奏钢琴)", " 钢琴 ", idea)
    words = [normal(s) for s in re.split(r"[\s《》·，,]+", terms) if normal(s)]
    result = []
    for directory, d in sessions(root):
        aliases = {"vesper":"钢琴 夜曲 古典", "maple":"钢琴 拉格泰姆", "linen":"钢琴 独奏",
                   "velvet":"钢琴 爵士", "parlor":"人声 拉格泰姆", "iris":"古典 室内乐 弦乐",
                   "swell":"drumandbass 鼓打贝斯", "rain":"ukg 车库", "alloy":"fantasm 工业",
                   "flare":"sara landry", "halo":"电音 b版", "prism":"电音 a版",
                   "kiln":"电音 b版", "foundry":"电音 a版 工业"}
        text = normal(" ".join(str(d.get(k) or "") for k in ("title","artist","bed","genre","bpm","id"))
                      + aliases.get(d["bed"].lower(),""))
        if "Piano" in d["stems"]:
            text += "钢琴纯音乐纯钢琴钢琴独奏"
        elif "Voice" in d["stems"]:
            text += "人声"
        if all(w in text for w in words):
            result.append((directory,d))
    return result


def summary(d):
    return dict(title=d["title"], mix=d["bed"], genre=d["genre"], stems=list(d["stems"]))


def one(idea, root=None):
    results = matches(idea,root)
    if not results:
        raise ValueError("本机没有匹配的分轨工程。用 dj.py recall 查看可用版本。")
    if len(results)>1:
        raise ValueError("请用版本名选择 " + "、".join(d["bed"] for _,d in results))
    return results[0]


def inside(folder, filename):
    path = (folder / filename).resolve()
    if not path.is_relative_to(folder.resolve()) or not path.is_file():
        raise ValueError("缺少工程文件，请恢复原来的分轨目录。")
    return path


def source_stem(folder, d, label):
    path = inside(folder, d["stems"][label])
    checksum = d.get("stemSHA",{}).get(label)
    if checksum:
        with path.open("rb") as f:
            if hashlib.file_digest(f,"sha256").hexdigest()!=checksum:
                raise ValueError("分轨校验不通过，请检查 " + label)
    return path


def suggested_template(idea):
    """Only Sound instrumental stems are suggested for automatic use."""
    from .brief import acoustic_style
    style=normal(re.sub("《[^》]*》","",idea))
    if any(x in style for x in ("techno","bigroom","hardstyle","trance")):
        return None
    if any(x in style for x in ("liquiddnb","dnb","drumandbass","drumbass","鼓打贝斯")):
        key="swell"
    elif any(x in style for x in ("ukg","ukgarage","英式车库")):
        key="rain"
    elif acoustic_style(idea)=="Ragtime":
        key="parlor"
    else:
        return None
    return key


def available_templates(root=None):
    return {m["bed"].lower():m for _,m in sessions(root)
            if m.get("bpm") and m["bed"] in m["stems"] and "Voice" in m["stems"]}


def auto_template(idea, root=None):
    key=suggested_template(idea)
    return key if key and key in available_templates(root) else None


def entrance(preset, bars, target):
    """Pre-roll the chosen passage up to the session's main cue."""
    marks=preset.get("marks")
    downbeat=marks[1][1] if marks else next(m["seconds"] for m in preset["markers"] if m["name"]=="Drop 1")
    return max(0,downbeat-min(8,bars)*240/preset["bpm"])*preset["bpm"]/target


def apply_template(plan, meta):
    from .brief import requested_tempo
    bpm=requested_tempo(plan["idea"]) or meta["bpm"]
    plan.update(genre=meta["genre"],defaultStyle=False,template=meta["bed"],bpm=bpm,
                cue=round(entrance(meta,plan["bars"],bpm),5),
                raw=False,position="Template",backing=meta["bed"],version=None,
                echo=.095 if meta["bpm"]>=150 else .14)
    return plan


def backing(idea, root=None):
    folder,d=one(idea,root)
    if not d["bpm"] or d["bed"] not in d["stems"] or "Voice" not in d["stems"]:
        raise ValueError("该工程没有固定速度的独立伴奏，请用 recall 调整现有分轨。")
    return source_stem(folder,d,d["bed"]),d


def gains(d, adjustments):
    labels={normal(k):k for k in d["stems"]}
    labels.update({"人声":"Voice","钢琴":"Piano","回声":"Returns","原伴奏":"Source","伴奏":d["bed"]})
    parsed={}
    for item in adjustments:
        key,sep,val=item.partition("=")
        label=labels.get(normal(key))
        if not sep or label not in d["stems"]:
            raise ValueError("请用 --gain 轨名=分贝，可选 "+"、".join(d["stems"]))
        value=float(val)
        if not math.isfinite(value) or not -30<=value<=9:
            raise ValueError("分轨增益范围为 −30 到 +9 dB。")
        parsed[label]=value
    return parsed


def copy_credits(src, dst, title):
    from mutagen import File
    from mutagen.id3 import TIT2
    orig=File(src)
    new=File(dst)
    if not orig.tags:
        return
    if new.tags is None:
        new.add_tags()
    for field in ("TOPE","TPE1","TPE4","TALB","TCON","TBPM","TCOP","TXXX","COMM","TCOM","TEXT","WOAS","APIC"):
        for frame in orig.tags.getall(field):
            new.tags.add(frame)
    new.tags.add(TIT2(encoding=1,text=title))
    new.save(v2_version=3)


def file_credits(source):
    """Use source tags as unverified leads, without copying full comments, filenames or URLs."""
    from mutagen import File, MutagenError
    labels=[("作品",("TIT2","©nam","title")),("艺人",("TPE1","©ART","artist")),
            ("作曲",("TCOM","composer")),("词曲",("©wrt",)),("作词",("TEXT","lyricist")),
            ("版权",("TCOP","cprt","copyright"))]
    tags={}
    try:
        media=File(source)
        if media is not None and media.tags:
            tags=media.tags
    except (OSError,MutagenError):
        pass
    parts=[]
    for name,fields in labels:
        for key in fields:
            val=tags.get(key)
            if not val:
                continue
            if isinstance(val,(list,tuple)):
                val=" / ".join(map(str,val))
            val=" ".join(str(val).split())[:420]
            if val and not re.search(r"(?i)(?:[a-z]+://|[a-z]:[\\/])",val):
                parts.append(name+"　"+val)
                break
    if parts:
        return ["原文件标签（未经核实）　"+"　／　".join(parts),"取样版本、表演及录音署名待核实。"]
    return ["所选录音　"+source.stem+"。词曲、演唱及录音署名待核实。"]


def copy_backing_credits(preset, source, wav, encoded, title):
    """Carry only the actual backing and input credits, not the previous singer's tags."""
    from mutagen import File
    from mutagen.id3 import COMM, TCOP, TIT2
    from . import ROOT

    credit_file=ROOT/"private"/"recording-credits.json"
    rows=[]
    if credit_file.is_file():
        index=json.loads(credit_file.read_text(encoding="utf8"))
        for info in index.get(source.name,[]):
            if source.stat().st_size!=info["bytes"]:
                continue
            with source.open("rb") as f:
                if hashlib.file_digest(f,"sha256").hexdigest()==info["sha256"]:
                    rows=info["rows"]
                    break
    if not rows and source.resolve().is_relative_to((ROOT/"docs"/"kit").resolve()):
        rows=["原始素材　Phasecrate Kit 01 / "+source.stem+"（OpenAI Sound 生成）"]
    if not rows:
        rows=file_credits(source)
    bed=preset.get("bedCredit","伴奏源自本机工程 "+preset["bed"]+"，录音权属待核实。")
    credit="非官方本机试听。原词曲、表演及录音权益归各自权利人。"
    msg="\n".join(rows+[bed,credit])
    (wav.parent/"CREDITS.txt").write_text(msg+"\n",encoding="utf-8-sig")
    for path in (wav,encoded):
        t=File(path)
        if t.tags is None:
            t.add_tags()
        t.tags.add(TIT2(encoding=1,text=title))
        t.tags.add(TCOP(encoding=1,text=credit))
        t.tags.add(COMM(encoding=1,lang="zho",desc="",text=msg))
        t.save(v2_version=3)


def command(idea="", adjustment=None, start=None, end=None, target=None, root=None):
    t0=time.perf_counter()
    results=matches(idea,root)
    changing=bool(adjustment) or any(v is not None for v in (start,end,target))
    if not changing and (len(results)!=1 or not idea):
        return dict(count=len(results),hits=[summary(d) for _,d in results])
    folder,d=one(idea,root)
    wav=inside(folder,d["id"]+".wav")
    mp3=inside(folder,d["id"]+".mp3")
    if not changing:
        return summary(d) | dict(status="ok",audio=str(wav),mp3=str(mp3),seconds=d["duration"])
    import numpy as np
    import soundfile as sf
    from .dsp import db, dump, edge_fade, gain, master, quality, read, save_pair
    changes=gains(d,adjustment or [])
    length=d["duration"]
    left=0. if start is None else start
    right=length if end is None else end
    if not (0<=left<right<=length and right-left>=.5):
        raise ValueError(f"请选择 0 至 {length:.2f} 秒内至少 0.5 秒的区间。")
    if target is None:
        target=d.get("target",d.get("masterDB",[-12.0])[0])
    if not -23<=target<=-8:
        raise ValueError("目标响度范围为 −23 到 −8 LUFS。")
    first,last=round(left*RATE),round(right*RATE)
    mix=np.zeros((last-first,2),dtype="float32")
    for label in d["stems"]:
        path=source_stem(folder,d,label)
        if sf.info(path).frames!=round(length*RATE):
            raise ValueError("分轨时长不同，无法对齐。")
        z,rate=sf.read(path,start=first,stop=last,dtype="float32")
        if rate!=RATE or z.shape!=mix.shape:
            raise ValueError("分轨采样率或声道不匹配。")
        mix+=z*np.float32(gain(changes.get(label,0)-d["stemOffsetDB"]))
    clipped=left>0 or right<length
    peak=d.get("masterDB",[None,-1.5])[1]
    y=master(edge_fade(mix,.04 if clipped else .001,.26 if clipped else .045),target,peak)
    qc=quality(y)
    if qc["clipFrames"] or qc["truePeakDB"]>-.95:
        raise ValueError("响度或峰值不合格，未导出。")
    dest=(root or RENDERS)/"Revisions"/(d["id"]+"-"+datetime.now().strftime("%Y%m%d-%H%M%S")+"-"+uuid.uuid4().hex[:6])
    dest.mkdir(parents=True)
    title=d["title"]+" · "+d["bed"]+" (Local Edit)"
    out=dest/"edit.wav"
    enc=save_pair(out,y,title,"Phasecrate")
    copy_credits(wav,out,title)
    copy_credits(mp3,enc,title)
    from mutagen import File
    notes=File(enc).tags.getall("COMM")
    if notes:
        (dest/"CREDITS.txt").write_text("\n".join(str(v) for v in notes)+"\n",encoding="utf-8-sig")
    decoded=read(enc)
    if len(decoded)!=len(y) or np.max(np.abs(decoded))>=1:
        raise ValueError("MP3 解码校验失败，请检查原工程。")
    dump(dest/"edit.json",dict(original=d["id"],start=left,end=right,gains=changes,target=target,
                             qa=qc,mp3PeakDB=round(float(db(np.abs(decoded).max())),3)))
    return dict(status="ok",mix=d["bed"],audio=str(out),mp3=str(enc),seconds=qc["seconds"],
                LUFS=qc["lufs"],truePeak=qc["truePeakDB"],elapsed=round(time.perf_counter()-t0,2))
