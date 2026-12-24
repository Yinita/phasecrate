"""Offline DJ editing of supplied recordings against complete, existing instrumentals."""
from __future__ import annotations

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

from . import RATE, SITE, RENDERS
from .analyze import key_estimate, tempo
from .brief import find_source, parse
from .dsp import db, dump, edge_fade, filter_audio, gain, loudness, master, quality, read, rms_blocks, save_pair
from .placements import source_passages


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


def mix_existing(bed, voice, position, *, raw=False, level=0, wet=.15, bpm=128, vocal=True, duck=3.8, layers_only=False):
    """Place a single continuous user excerpt, with linked ducking and tempo delay."""
    if position<0 or position>=len(bed)/RATE: raise ValueError("入点在伴奏范围之外。")
    start=round(position*RATE)
    n=min(len(bed)-start,len(voice))
    if n<.015*RATE:
        raise ValueError("入点后可用的素材太短。")
    src=voice[:n]
    if np.max(np.abs(src))<1e-5: raise ValueError("选定片段没有可用的声音。")
    chain="highpass=f=94,lowpass=f=17400" if vocal else "highpass=f=26,lowpass=f=18400"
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
    src=edge_fade(src,.012 if vocal else .0003,min(.17 if vocal else .008,n/RATE*.06))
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
    mix=None if layers_only else edge_fade(adj+overlay,.0003,.076)
    return mix, adj, overlay


def no_input(plan):
    expected=plan["sourceHint"] or "音频"
    return {"status":"needs_source","source":expected,"genre":plan["genre"],"bpm":plan["bpm"],
            "action":f"请把可使用的《{expected}》人声或整曲放进 inbox，或传 --source 指向本地音频。"}


def render(idea, *, source=None, kind="auto", bpm=None, start=None, cue=None, bars=None,
           shift=0, level=0, preview=False, high=False, stems=False, guide=None,
           backing=None, backing_bpm=None, progress=None, output_root=RENDERS,
           version=None, sections="auto", preset=None):
    """Returns a compact receipt. Full analysis and decisions stay in the private result folder."""
    t0=time.perf_counter()
    plan=parse(idea,version)
    if preset:
        from .recall import apply_template
        apply_template(plan,preset)
    if sections not in ("auto","one","two"): raise ValueError("请选择 one、two 或 auto。")
    specified=cue is not None or start is not None
    bars=plan["bars"] if bars is None else bars
    path=Path(source).expanduser() if source else find_source(plan)
    if not path: return no_input(plan)
    if kind not in ("auto","mix","vocal","sample"): raise ValueError("无效音源类型。")
    if kind=="auto":
        kind="vocal" if re.search("人声|人聲|干声|清唱|vocals?|acapella|acappella|a cappella",path.stem,re.I) else "mix"
    if sections=="two" and (specified or backing or kind=="sample" or bars>16):
        raise ValueError("双段模式适用于内置伴奏和人声，最长 16 小节。手动起点或片段请用 --sections one。")
    multi=(sections=="two" or (sections=="auto" and not preview and not specified and not backing
           and kind!="sample" and bars<=16 and not re.search("第二|间奏|break|drop\\s*2",idea,re.I)))
    if not 1<=bars<=96 or not -18<=level<=9 or not -12<=shift<=12:
        raise ValueError("长度、移调或增益超出支持范围。")
    if start is not None and (not np.isfinite(start) or start<0):
        raise ValueError("素材起点应大于等于 0。")
    notes=[]
    if plan["defaultStyle"]: notes.append("未指定支持的风格，默认 Big Room。")
    track=preset or next(t for t in json.loads((SITE/"tracks.json").read_text(encoding="utf8")) if t["id"]==plan["backing"])
    target=plan["bpm"]
    if backing:
        backing=Path(backing)
        music=read(backing,seconds=600)
        backing_info=tempo(music,target,backing_bpm)
        native=backing_info["bpm"]
        if preset:
            music*=np.float32(gain(-preset["stemOffsetDB"]))
        auto_cue=backing_info["phase"]+min(8,int(len(music)/RATE/(240/native)*.22))*240/native
        if preset:
            from .recall import entrance
            auto_cue=entrance(preset,bars,native)
        if backing_info["confidence"]<.28 and not backing_bpm:
            notes.append("自选伴奏节拍置信度低，请用 --bed-bpm 校正。")
    else:
        music=read(SITE/track["master"])
        native=track["bpm"]
        auto_cue=plan["cue"]
        if plan["position"].startswith("Drop"):
            drop=next(m["sec"] for m in track["markers"] if m["label"]==plan["position"])
            auto_cue=max(0.,drop-min(8,bars)*240/native)
        else:
            auto_cue=auto_cue*target/native
    if target!=native: music=retime(music,target/native,vocal=False)
    if cue is None: cue=auto_cue*native/target
    if not np.isfinite(cue) or not 0<=cue<len(music)/RATE-.015:
        raise ValueError("混入点不在伴奏内。")
    seconds=min(bars*240/target,len(music)/RATE-cue)
    # Decode an analysis window without loading long recordings in full.
    if start is None:
        material=read(path,seconds=max(150,seconds*1.5+10))
    else:
        material=read(path,start=start,seconds=max(38,seconds*1.5+4))
    if len(material)<.45*RATE:
        if np.max(np.abs(material))<1e-5 or len(material)<RATE*.015:
            raise ValueError("音频过短或接近静音。")
        if bpm is not None and not 45<=bpm<=230: raise ValueError("手动 BPM 范围为 45 到 230。")
        base_info={"bpm":bpm or target,"phase":0.,"confidence":0.,"measured":None}
    else:
        base_info=tempo(material,target,bpm)
    base_info["manual"]=bpm is not None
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
    parts=source_passages(path,material,base_info,kind,speed,start,cue,seconds,high,progress,
                           track=track,target=target,bars=bars,multi=multi,notes=notes)
    del material
    if len(parts)==1 and not specified and not backing and plan["position"].startswith("Drop"):
        drop=next(m["sec"] for m in track["markers"] if m["label"]==plan["position"])*native/target
        length=len(parts[0].audio)/RATE/speed
        parts[0].cue=max(0.,drop-min(8*240/target,length+(.13 if length<4 else 0)))
    if sections=="two" and len(parts)<2 and not any("单段" in note for note in notes):
        notes.append("可用音频时长不足，已采用单段。")
    # Estimate a single compatible shift and retain it for both phrases.
    source_key=key_estimate(np.concatenate([p.audio for p in parts]))
    bed_key=key_estimate(np.concatenate([music[round(p.cue*RATE):round(p.cue*RATE+len(p.audio)/speed)] for p in parts]))
    if guide=="auto" and kind!="sample" and not shift:
        if min(source_key["confidence"],bed_key["confidence"])>.53:
            # Compare tonic pitch in relative major space, and avoid large shifts.
            a=source_key["root"]+3*source_key["minor"]
            b=bed_key["root"]+3*bed_key["minor"]
            diff=(b-a+6)%12-6
            if abs(diff)<=3: shift=diff
            else: notes.append("两条录音的估计调性相距较远，未自动移调。")
        else: notes.append("调性置信度不足，未自动移调。")
    for part in parts:
        part.audio=retime(part.audio,speed,shift,kind!="sample")
    left=0.
    if preview:
        last=parts[-1]
        end=min(len(music)/RATE,max(last.cue+len(last.audio)/RATE+5, last.cue+8*240/target+4))
        left=max(0,parts[0].cue-2*240/target)
        music=music[round(left*RATE):round(end*RATE)]
    if plan["raw"]:
        music=.72*music+.28*np.tanh(2.55*music)/1.48
    accomp=music
    placed=np.zeros_like(music)
    for part in parts:
        if guide=="auto" and kind!="sample":
            from .overlap import make_room
            accomp=make_room(accomp,part.audio,part.cue-left)
        _,accomp,layer=mix_existing(accomp,part.audio,part.cue-left,raw=plan["raw"],level=level,
                                     bpm=target,vocal=kind!="sample",wet=plan["echo"],layers_only=True)
        placed+=layer
    mixed=edge_fade(accomp+placed,.0003,.076)
    y=master(mixed,target=preset.get("target",-10.6) if preset else -10.6,peak=-1.35)
    stats=quality(y)
    if stats["clipFrames"] or stats["truePeakDB"]>-.95: raise ValueError("峰值校验失败，未保存。")
    if stats["longestSilence"]>3: notes.append("检测到长留白，请核听。")
    del mixed,layer,music
    stamp=datetime.now().strftime("%Y%m%d-%H%M%S")+"-"+uuid.uuid4().hex[:5]
    name=clean_name(path.stem)+"-"+(clean_name(backing.stem) if backing else track["title"])
    folder=Path(output_root)/(name+"-"+stamp)
    folder.mkdir(parents=True)
    wav=folder/("preview.wav" if preview else "mix.wav")
    encoded=save_pair(wav,y,name,"Local edit")
    from .recall import copy_backing_credits
    credit=preset
    if not credit:
        credit={"bed":backing.stem,"bedCredit":"自选伴奏　"+backing.stem+"。录音权属待核实。"} if backing else {
            "bed":track["title"],"bedCredit":"伴奏　"+track["title"]+"（OpenAI Sound 生成的原创器乐）"}
    copy_backing_credits(credit,path,wav,encoded,name)
    if stems:
        for i,part in enumerate(parts):
            file="source.wav" if not i else f"source-{i+1}.wav"
            sf.write(folder/file,part.audio,RATE,subtype="FLOAT")
        for n,w in [("placed",placed),("backing",accomp)]:
            sf.write(folder/(n+".wav"),w,RATE,subtype="FLOAT")
    edits=[part.receipt(left) for part in parts]
    details={"idea":idea,"version":2,"plan":plan,"sourceFile":path.name,
             "backingFile":backing.name if backing else track["master"],
             "kind":kind,"placements":edits,"start":edits[0]["start"],"originalCue":edits[0]["originalCue"],
             "cue":edits[0]["cue"],"bars":bars,"speed":round(speed,6),"semitones":shift,
             "level":level,"vocalSpace":guide=="auto" and kind!="sample","analysis":base_info,"sourceKey":source_key,"backingKey":bed_key,
             "quality":stats,"preview":preview,"notes":notes,
             "elapsed":round(time.perf_counter()-t0,2),"high":high}
    dump(folder/"edit.json",details)
    return {"status":"ok","audio":str(wav),"track":backing.stem if backing else track["title"],
            "sections":len(edits),"targetBPM":target,"LUFS":stats["lufs"],
            "truePeak":stats["truePeakDB"],"elapsed":details["elapsed"],"notes":notes}
