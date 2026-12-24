"""Pick passages from the actual recording. All audio remains local."""
from dataclasses import dataclass

import numpy as np

from . import RATE
from .analyze import choose_two, rank_excerpts
from .dsp import db, read
from .vocals import separate


@dataclass
class Passage:
    audio: np.ndarray
    start: float
    cue: float

    def receipt(self, offset):
        return {"start":round(float(self.start),4),"originalCue":round(float(self.cue),4),
                "cue":round(float(self.cue-offset),4),"seconds":round(len(self.audio)/RATE,4)}


def _volume_ratio(stem,source):
    return float(db(np.linalg.norm(stem)/max(1e-8,np.linalg.norm(source))))


def _single(path,material,info,kind,seconds,start,cue,high,notes,progress):
    auto=start is None
    options=rank_excerpts(material,seconds,info) if auto else [(start,1.)]
    if not options: raise ValueError("没有找到足够清晰的片段，请检查文件或指定 --start。")
    # When the loudest passage is instrumental, try at most two disjoint alternatives.
    attempts=[]
    best=None
    for at,_ in options:
        if any(abs(at-s)<seconds*.72 for s in attempts): continue
        attempts.append(at)
        pad=1.0 if kind=="mix" else 0
        begin=max(0,at-pad)
        n=round(seconds*RATE)
        offset=round((at-begin)*RATE)
        samples=read(path,start=begin,seconds=seconds+(at-begin)+pad)
        chosen=samples[offset:offset+n]
        if len(chosen)<.015*RATE:
            raise ValueError("可用素材少于 15 毫秒，请检查起点。")
        if kind!="mix":
            return [Passage(chosen,at,cue)]
        isolated=separate(samples,high=high,progress=progress)[offset:offset+n]
        ratio=_volume_ratio(isolated,chosen)
        if best is None or ratio>best[0]: best=(ratio,isolated,at)
        if ratio>=-22 or len(attempts)>=3: break
    if best is None or best[0]<-34:
        raise ValueError("该段未检测到清晰人声。请调整 --start 或用 --kind sample 保留原声。")
    if best[0]<-22: notes.append("这一段的人声较弱，请核听分离效果。")
    if len(attempts)>1: notes.append("已比较其他片段的电平，采用分离后人声更清晰的一段。")
    return [Passage(best[1],best[2],cue)]


def source_passages(path,material,info,kind,speed,start,cue,seconds,high,progress,
                    *,track,target,bars,multi,notes):
    """Use the original order and preserve internal rests even in two-passage mode."""
    first_bars=min(8,bars)
    second_bars=min(16,bars)
    lengths=(first_bars*240/target*speed,second_bars*240/target*speed)
    if multi and len(material)/RATE>=sum(lengths)+.08:
        # Cache the same dry stem for both arrangements and later tempo changes.
        dry=separate(material,high=high,progress=progress) if kind=="mix" else material
        if kind=="mix" and _volume_ratio(dry,material)<-34:
            raise ValueError("自动分析的音频没有清晰人声。请用 --start 指定一处人声入点。")
        starts=choose_two(dry,lengths,info)
        if starts is not None:
            markers={m["label"]:m["sec"]*track["bpm"]/target for m in track["markers"]}
            slots=[markers["Drop 1"]-first_bars*240/target,markers["Drop 2"]-second_bars*240/target]
            parts=[]
            for at,slot,length in zip(starts,slots,lengths):
                a=round(at*RATE)
                b=a+round(length*RATE)
                if kind=="mix" and _volume_ratio(dry[a:b],material[a:b])<-30: break
                parts.append(Passage(dry[a:b].copy(),at,max(0,slot)))
            if len(parts)==2:return parts
        notes.append("清晰段落不足两处，改为单段混入。")
        if kind=="mix":
            candidates=rank_excerpts(dry,seconds*speed,info)
            if candidates:
                at=candidates[0][0]
                a=round(at*RATE)
                b=a+round(seconds*speed*RATE)
                if _volume_ratio(dry[a:b],material[a:b])>=-30:
                    return [Passage(dry[a:b].copy(),at,cue)]
    return _single(path,material,info,kind,seconds*speed,start,cue,high,notes,progress)
