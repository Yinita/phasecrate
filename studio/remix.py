"""Offline DJ editing of supplied recordings against complete, existing instrumentals."""
from __future__ import annotations

import hashlib
import json
import math
import re
import time
import uuid
from datetime import datetime
from pathlib import Path

import numpy as np
from scipy import ndimage
import soundfile as sf

from . import RATE, SITE, RENDERS, CACHE
from .analyze import choose_excerpt, key_estimate, tempo
from .brief import find_source, parse
from .dsp import db, dump, edge_fade, filter_audio, gain, loudness, master, quality, read, rms_blocks, save_pair
from .vocals import separate


def clean_name(s):
    s=re.sub(r'[\\/:*?"<>|\x00-\x1f]',"-",s).strip(" .-")[:72]
    return s or "edit"


def retime(x, speed, semitones=0, vocal=True):
    if abs(speed-1)<.00001 and abs(semitones)<.001:
        return x
    if not .45<=speed<=2.15 or not -12<=semitones<=12:
        raise ValueError("变速或移调超出支持范围。")
    ratio=2**(semitones/12)
    formant="preserved" if vocal else "shifted"
    try:
        y=filter_audio(x,f"rubberband=tempo={speed}:pitch={ratio}:formant={formant}:pitchq=quality:channels=together")
    except ValueError as e:
        if semitones:
            raise ValueError("独立移调需要包含 rubberband 的 FFmpeg。") from e
        # atempo is available even in FFmpeg builds without librubberband.
        y=filter_audio(x,f"atempo={math.sqrt(speed)},atempo={math.sqrt(speed)}")
    n=round(len(x)/speed)
    if abs(len(y)-n)>RATE*.25:
        raise ValueError("变速后的时长不正确，已停止本次导出。")
    return y[:n]


def nearest_tempo(src,target):
    return min((src*.5,src,src*2),key=lambda b:abs(math.log2(b/target)))


def mix_existing(bed, voice, position, *, raw=False, level=0, wet=.15, bpm=128, vocal=True, duck=3.8):
    """Place a single continuous user excerpt, with linked ducking and tempo delay."""
    if position<0 or position>=len(bed)/RATE: raise ValueError("入点在伴奏范围之外。")
    start=round(position*RATE)
    n=min(len(bed)-start,len(voice))
    if n<.18*RATE:
        raise ValueError("入点后可用的素材太短。")
    src=voice[:n]
    if np.max(np.abs(src))<1e-5: raise ValueError("选定片段没有可用的声音。")
    chain="highpass=f=94,lowpass=f=17400" if vocal else "highpass=f=170,lowpass=f=14300"
    if vocal: chain+=",equalizer=f=3100:t=q:w=1.0:g=1.7"
    src=filter_audio(src,chain)
    def adjust(x,target):
        measured=loudness(x)
        if not np.isfinite(measured) or measured<-62:
            raise ValueError("片段近乎静音，请调整起点或改用人声分轨。")
        return x*np.float32(gain(np.clip(target-measured,-27,30)))
    src=adjust(src,-18)
    src=filter_audio(src,"acompressor=threshold=0.083:ratio=2.8:attack=8:release=105:knee=3:link=maximum")
    if raw:
        src=.68*src+.32*np.tanh(src*4)/2.1
    src=adjust(src,(-14.4 if vocal else -17.0)+level)
    src=edge_fade(src,.012,min(.17,n/RATE*.06))
    # Fast attack with slow recovery in a control envelope, not the waveform.
    adj=bed.copy()
    env=rms_blocks(src, RATE//200)
    control=np.clip((db(env)+42)/22,0,1)
    control=ndimage.maximum_filter1d(control,size=39,origin=14)
    control=ndimage.gaussian_filter1d(control, sigma=4)
    steps=np.arange(len(control))*(RATE//200)+start
    left=max(0,start-round(.04*RATE))
    right=min(len(bed), start+n+round(.19*RATE))
    amp=np.interp(np.arange(left,right), np.r_[steps[0]-RATE*.04,steps,steps[-1]+RATE*.19],
                  np.r_[0,control,0])
    adj[left:right]*=gain(-duck*amp)[:,None].astype("f")
    overlay=np.zeros_like(adj)
    overlay[start:start+n]=src
    if wet>0:
        delay=round(60/bpm*.75*RATE)
        for k,g in [(1,wet),(2,.4*wet),(3,.18*wet)]:
            j=start+k*delay
            count=min(n,len(bed)-j)
            if count<=0: break
            tap=src[:count,::-1] if k%2 else src[:count]
            overlay[j:j+count]+=np.float32(g)*tap
    mix=edge_fade(adj+overlay,.0003,.076)
    return mix, adj, overlay


def no_input(plan):
    expected=plan["sourceHint"] or "音频"
    return {"status":"needs_source","source":expected,"genre":plan["genre"],"bpm":plan["bpm"],
            "action":f"请把可使用的《{expected}》人声或整曲放进 inbox，或传 --source 指向本地音频。未输出冒名混音。"}


def render(idea, *, source=None, kind="auto", bpm=None, start=None, cue=None, bars=16,
           shift=0, level=0, preview=False, high=False, stems=False, guide=None,
           backing=None, backing_bpm=None, progress=None, output_root=RENDERS):
    """Returns a compact receipt. Full analysis and decisions stay in the private result folder."""
    t0=time.perf_counter()
    plan=parse(idea)
    path=Path(source).expanduser() if source else find_source(plan)
    if not path: return no_input(plan)
    if kind not in ("auto","mix","vocal","sample"): raise ValueError("无效音源类型。")
    if kind=="auto":
        kind="vocal" if re.search("人声|人聲|干声|清唱|vocals?|acapella|acappella|a cappella",path.stem,re.I) else "mix"
    if not 1<=bars<=96 or not -18<=level<=9 or not -12<=shift<=12:
        raise ValueError("长度、移调或增益超出支持范围。")
    if start is not None and (not np.isfinite(start) or start<0):
        raise ValueError("素材起点应大于等于 0。")
    notes=[]
    if plan["defaultStyle"]: notes.append("未指定支持的风格，默认 Big Room。")
    track=next(t for t in json.loads((SITE/"tracks.json").read_text(encoding="utf8")) if t["id"]==plan["backing"])
    target=plan["bpm"]
    if backing:
        backing=Path(backing)
        music=read(backing,seconds=600)
        backing_info=tempo(music,target,backing_bpm)
        native=backing_info["bpm"]
        auto_cue=backing_info["phase"]+min(8,int(len(music)/RATE/(240/native)*.22))*240/native
        if backing_info["confidence"]<.28 and not backing_bpm:
            notes.append("自选伴奏节拍置信度低，请用 --bed-bpm 校正。")
    else:
        music=read(SITE/track["master"])
        native=track["bpm"]
        auto_cue=track["cue"]
    if target!=native: music=retime(music,target/native,vocal=False)
    if cue is None: cue=auto_cue*native/target
    if not np.isfinite(cue) or not 0<=cue<len(music)/RATE-.18:
        raise ValueError("混入点不在伴奏内。")
    seconds=min(bars*240/target,len(music)/RATE-cue)
    # Decode an analysis window without loading long recordings in full.
    material=read(path,seconds=max(135,seconds*1.5+10))
    base_info=tempo(material,target,bpm)
    tempo0=nearest_tempo(base_info["bpm"],target)
    speed=target/tempo0
    if (kind!="mix" and not bpm and (base_info["confidence"]<.4 or len(material)<RATE*8)):
        speed=1.
        notes.append("短句或干声缺少可靠节拍，已保留原速。可手动指定 --bpm。")
    elif not bpm and base_info["confidence"]<.24:
        speed=1.
        notes.append("未发现稳定节拍，保留原速。可用 --bpm 设置。")
    if abs(speed-1)>.25:
        notes.append("变速幅度超过 25%，请检查拍速或使用半倍速。")
    if start is None:
        start=choose_excerpt(material,seconds*speed,base_info)
    # Keep the precise chosen musical interval, with padding only for the separator's analysis.
    need=seconds*speed
    pad=1.0 if kind=="mix" else 0
    begin=max(0,start-pad)
    src=read(path,start=begin,seconds=need+(start-begin)+pad)
    offset=round((start-begin)*RATE)
    if offset+RATE*.17>=len(src): raise ValueError("素材起点超出音频范围。")
    if kind=="mix":
        isolated=separate(src,high=high,progress=progress)
        ratio=float(db(np.linalg.norm(isolated)/max(1e-8,np.linalg.norm(src))))
        if ratio<-34:
            raise ValueError("该段未检测到清晰人声。请调整 --start 或用 --kind sample 保留原声。")
        if ratio<-22:
            notes.append("这一段的人声较弱，请核听分离效果。")
        src=isolated
    src=src[offset:offset+round(need*RATE)]
    if len(src)<.18*RATE: raise ValueError("选中的音频片段太短。")
    source_key=key_estimate(src)
    bed_key=key_estimate(music[round(cue*RATE):round((cue+seconds)*RATE)])
    if guide=="auto" and kind!="sample" and not shift:
        if min(source_key["confidence"],bed_key["confidence"])>.53:
            # Compare tonic pitch in relative major space, and avoid large shifts.
            a=source_key["root"]+3*source_key["minor"]
            b=bed_key["root"]+3*bed_key["minor"]
            diff=(b-a+6)%12-6
            if abs(diff)<=3: shift=diff
            else: notes.append("两条录音的估计调性相距较远，未自动移调。")
        else: notes.append("调性置信度不足，未自动移调。")
    src=retime(src,speed,shift,kind!="sample")
    original_cue=cue
    if preview:
        # Trim a contiguous window with the transition and a little runway.
        end=min(len(music)/RATE,max(cue+len(src)/RATE+5, cue+8*240/target+4))
        left=max(0,cue-2*240/target)
        music=music[round(left*RATE):round(end*RATE)]
        cue-=left
    if plan["raw"]:
        music=.72*music+.28*np.tanh(2.55*music)/1.48
    mixed,accomp,placed=mix_existing(music,src,cue,raw=plan["raw"],level=level,
                                    bpm=target,vocal=kind!="sample",wet=.115 if plan["raw"] else .165)
    y=master(mixed,target=-10.6,peak=-1.35)
    stats=quality(y)
    if stats["clipFrames"] or stats["truePeakDB"]>-.95: raise ValueError("峰值校验失败，未保存。")
    if stats["longestSilence"]>3: notes.append("检测到长留白，请核听。")
    stamp=datetime.now().strftime("%Y%m%d-%H%M%S")+"-"+uuid.uuid4().hex[:5]
    name=clean_name(path.stem)+"-"+(clean_name(backing.stem) if backing else track["title"])
    folder=Path(output_root)/(name+"-"+stamp)
    folder.mkdir(parents=True)
    wav=folder/("preview.wav" if preview else "mix.wav")
    save_pair(wav,y,name,"Local edit")
    if stems:
        for n,w in [("source",src),("placed",placed),("backing",accomp)]:
            sf.write(folder/(n+".wav"),w,RATE,subtype="FLOAT")
    details={"idea":idea,"version":1,"plan":plan,"sourceFile":path.name,
             "backingFile":backing.name if backing else track["master"],
             "kind":kind,"start":round(float(start),4),"originalCue":round(float(original_cue),4),
             "cue":round(float(cue),4),"bars":bars,"speed":round(speed,6),"semitones":shift,
             "level":level,"analysis":base_info,"sourceKey":source_key,"backingKey":bed_key,
             "quality":stats,"preview":preview,"notes":notes,
             "elapsed":round(time.perf_counter()-t0,2),"high":high}
    dump(folder/"edit.json",details)
    return {"status":"ok","audio":str(wav),"targetBPM":target,"LUFS":stats["lufs"],
            "truePeak":stats["truePeakDB"],"elapsed":details["elapsed"],"notes":notes}
