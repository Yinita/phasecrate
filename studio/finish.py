"""Master a complete pre-existing audio file and report what actually came out."""
from datetime import datetime
import math
from pathlib import Path
import uuid

import numpy as np

from . import RATE, RENDERS
from .analyze import tempo, key_estimate
from .brief import parse
from .dsp import db, dump, edge_fade, filter_audio, gain, loudness, master, quality, read, save_pair
from .remix import clean_name


def finish(file,idea="",target=-10.5,clean=False,output_root=RENDERS):
    path=Path(file)
    if not math.isfinite(target) or not -20<=target<=-8:
        raise ValueError("目标响度请设为 −20 到 −8 LUFS。")
    x=read(path,seconds=601)
    if not RATE*2<=len(x)<=RATE*600:
        raise ValueError("本命令处理 2 秒到 10 分钟的录音，未截断，也未覆盖输入。")
    plan=parse(idea)
    info=tempo(x,plan["bpm"])
    original=loudness(x)
    if not math.isfinite(original) or original < -55: raise ValueError("音频过于安静，未做处理。")
    notes=[]
    if info["confidence"]<.35:
        notes.append("速度置信度较低，请听检。")
    elif idea and not plan["defaultStyle"] and abs(info["bpm"]-plan["bpm"])>1.5:
        notes.append("实测速度与风格预设不同，保留了录音原速。")
    key=key_estimate(x)
    if clean or not idea:
        mode="clean"
    elif plan["genre"]=="Big Room":
        mode="big"
        x=filter_audio(x,"highpass=f=25,bass=g=1.05:f=83:w=.82,equalizer=f=3000:t=q:w=1.05:g=-.65,treble=g=.4:f=10200")
    else:
        mode="raw" if plan["raw"] else "techno"
        x=filter_audio(x,"highpass=f=25,equalizer=f=265:t=q:w=1:g=-.9,treble=g=.6:f=9000")
        if plan["raw"]:
            x=x*np.float32(gain(np.clip(-12-original,-12,15)))
            x=.8*x+.2*np.tanh(2.4*x)/1.50
    y=master(edge_fade(x,.0003,.018),target=target,peak=-1.3)
    stats=quality(y)
    if stats["clipFrames"] or stats["truePeakDB"]>-1:raise ValueError("输出峰值校验失败，未保存。")
    if stats["longestSilence"]>3:notes.append("存在较长的留白，请核听。")
    if stats["monoLossDB"]<-4:notes.append("单声道下电平下降较多，请检查相位。")
    if abs(stats["lufs"]-target)>1:notes.append("峰值限制优先，输出未达到目标响度。")
    stamp=datetime.now().strftime("%Y%m%d-%H%M%S")+"-"+uuid.uuid4().hex[:5]
    folder=Path(output_root)/(clean_name(path.stem)+"-master-"+stamp)
    wav=folder/"master.wav"
    mp3=save_pair(wav,y,path.stem,"Local master")
    actual=read(mp3)
    if np.max(np.abs(actual))>=1:
        notes.append("有损编码产生额外峰值，建议使用 WAV。")
    meta={"sourceFile":path.name,"processing":mode,"idea":idea,"lufsBefore":round(original,2),
          "key":key,"analysis":info,"quality":stats,"requestedLUFS":target,
          "mp3PeakDB":round(float(db(np.max(np.abs(actual)))),2),"notes":notes}
    dump(folder/"master.json",meta)
    return {"status":"ok","audio":str(wav),"bpm":info["bpm"],"confidence":info["confidence"],
            "LUFS":stats["lufs"],"truePeak":stats["truePeakDB"],"notes":notes}
