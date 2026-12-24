"""Isolate existing piano passages from local recordings at their original pitch and time.

The optional six-source BS-RoFormer operates on 44.1 kHz stereo chunks.
Keep the model and the float cache private. No notes are synthesized or patched in.
"""
from __future__ import annotations

from datetime import datetime
from functools import lru_cache
import hashlib
import math
import os
from pathlib import Path
import tempfile
import time
import urllib.request
import uuid

import numpy as np
from scipy import signal
import soundfile as sf

from . import RATE, CACHE, RENDERS
from .dsp import db, dump, edge_fade, loudness, master, quality, read, save_pair

WEIGHTS=CACHE/"models"/"bs_roformer_sw6.onnx"
SOURCE="https://huggingface.co/koidn/bs-roformer-sw-onnx/resolve/main/bs_roformer_sw6.onnx?download=true"
SIZE=709285114
SHA256="f8b5d6cf72a4ee6e16e007dca423e9fcab0f64bcafd0b77f55cbb2b34cd72169"
LENGTH=588800
STEP=LENGTH//2
NFFT=2048
HOP=512


def verified(path=None):
    path=path or WEIGHTS
    if not path.is_file() or path.stat().st_size!=SIZE:
        return False
    with path.open("rb") as handle:
        return hashlib.file_digest(handle,"sha256").hexdigest()==SHA256


def install():
    if verified():
        return WEIGHTS
    WEIGHTS.parent.mkdir(exist_ok=True,parents=True)
    with tempfile.NamedTemporaryFile(dir=WEIGHTS.parent,suffix=".partial",delete=False) as f:
        tmp=Path(f.name)
    try:
        with tmp.open("wb") as dest, urllib.request.urlopen(SOURCE,timeout=150) as res:
            while chunk:=res.read(1024*512):
                if dest.tell()+len(chunk)>SIZE:
                    raise ValueError("钢琴分离模型长度不符。")
                dest.write(chunk)
        if not verified(tmp):
            raise ValueError("钢琴分离模型未通过 SHA-256 校验。")
        os.replace(tmp,WEIGHTS)
    finally:
        tmp.unlink(missing_ok=True)
    return WEIGHTS


@lru_cache(maxsize=1)
def session():
    import onnxruntime as ort
    if not verified():
        raise ValueError("本机没有通过校验的钢琴分离模型。请先执行 python dj.py setup --piano。")
    opt=ort.SessionOptions()
    opt.intra_op_num_threads=min(8,os.cpu_count() or 2)
    opt.inter_op_num_threads=1
    opt.execution_mode=ort.ExecutionMode.ORT_SEQUENTIAL
    opt.add_session_config_entry("session.intra_op.allow_spinning","0")
    return ort.InferenceSession(str(WEIGHTS),sess_options=opt,providers=["CPUExecutionProvider"])


def piano_chunk(x):
    _,_,z=signal.stft(x.T,nperseg=NFFT,noverlap=NFFT-HOP,nfft=NFFT,boundary="even",padded=False)
    z*=NFFT/2
    features=np.stack([z.real,z.imag],axis=2).transpose(1,0,2,3).reshape(4100,1151)
    outputs=session().run(None,{"stft_chunk":np.ascontiguousarray(features,dtype="float32")})[0]
    mask=outputs[:,5,:].reshape(1025,2,2,1151).transpose(1,0,2,3)
    z*=mask[:,:,0,:]+1j*mask[:,:,1,:]
    z[:,0,:]=0
    _,piano=signal.istft(z/(NFFT/2),nperseg=NFFT,noverlap=NFFT-HOP,nfft=NFFT,boundary=True)
    return piano.T


def separate(x):
    if x.ndim!=2 or x.shape[1]!=2 or not np.isfinite(x).all() or len(x)<RATE:
        raise ValueError("请选择至少一秒的立体声录音。")
    y=signal.resample_poly(x,147,160,axis=0)
    padded=np.pad(y,((STEP,LENGTH),(0,0)),mode="reflect")
    combined=np.zeros_like(padded)
    weight=np.zeros((len(padded),1),dtype=np.float32)
    ramp=LENGTH//10
    fade=np.ones((LENGTH,1),np.float32)
    fade[:ramp,0]=np.linspace(0,1,ramp,dtype=np.float32)
    fade[-ramp:,0]=fade[:ramp,0][::-1]
    for i in range(0,len(y)+STEP,STEP):
        chunk=padded[i:i+LENGTH]
        if np.any(chunk):
            combined[i:i+LENGTH]+=piano_chunk(chunk)*fade
        weight[i:i+LENGTH]+=fade
    keep=slice(STEP,STEP+len(y))
    piano=signal.resample_poly(combined[keep]/weight[keep],160,147,axis=0)[:len(x)]
    if piano.shape!=x.shape or not np.isfinite(piano).all():
        raise ValueError("钢琴分轨长度或采样值无效。")
    # Prevent filter ringing from introducing audio into recorded digital silence.
    silent=np.all(x==0,axis=1)
    edges=np.flatnonzero(np.diff(np.r_[False,silent,False].astype(np.int8)))
    for a,b in edges.reshape(-1,2):
        if b-a>=RATE*.025:
            piano[a:b]=0
    return piano


def cached(x,folder=None):
    digest=hashlib.sha256(np.ascontiguousarray(x,dtype="<f4").view(np.uint8)).hexdigest()
    directory=folder or CACHE/"stems"
    path=directory/(digest[:32]+"-sw6-piano.wav")
    if path.exists():
        try:
            stem,rate=sf.read(path,dtype="float32")
            if rate==RATE and stem.shape==x.shape and np.isfinite(stem).all():
                return stem,True
        except (OSError,RuntimeError):
            pass
    stem=separate(x)
    directory.mkdir(parents=True,exist_ok=True)
    tmp=directory/(uuid.uuid4().hex+".tmp.wav")
    try:
        sf.write(tmp,stem,RATE,subtype="FLOAT")
        os.replace(tmp,path)
    finally:
        tmp.unlink(missing_ok=True)
    return stem,False


def command(*,source=None,recording=None,start=0,seconds=30,target=-17,output_root=RENDERS):
    from .recordings import pick
    from .recall import copy_backing_credits
    from .remix import clean_name
    if not math.isfinite(start) or start<0 or not 1<=seconds<=180 or not -24<=target<=-12:
        raise ValueError("起点应非负，长度为 1 至 180 秒，钢琴目标响度为 −24 至 −12 LUFS。")
    if bool(recording)==bool(source):
        raise ValueError("用 --recording 或 --source 指定一份本地录音。")
    t0=time.perf_counter()
    path=pick(recording) if recording else Path(source)
    x=read(path,start=start,seconds=seconds)
    if len(x)<RATE or loudness(x)<-60:
        raise ValueError("片段太短或接近静音，请重新选择起点。")
    stem,hit=cached(x)
    rel=float(db(np.linalg.norm(stem)/np.linalg.norm(x)))
    if rel<-30 or loudness(stem)<-52:
        raise ValueError("这段钢琴成分很少，请尝试前奏、间奏或尾奏。")
    y=master(edge_fade(stem,.065,.42),target=target,peak=-1.6)
    qc=quality(y)
    if qc["clipFrames"] or qc["truePeakDB"]>-.95:
        raise ValueError("音频峰值检查未通过。")
    stamp=datetime.now().strftime("%Y%m%d-%H%M%S")+"-"+uuid.uuid4().hex[:6]
    dest=Path(output_root)/"Piano"/(clean_name(path.stem)+"-"+stamp)
    dest.mkdir(parents=True)
    wav=dest/"piano.wav"
    title=path.stem+" · 钢琴分轨试听"
    mp3=save_pair(wav,y,title,"Phasecrate")
    credit={"bed":"Piano","bedCredit":"仅提取所选录音已有的钢琴。分轨处理　Phasecrate / BS-RoFormer SW6。"}
    copy_backing_credits(credit,path,wav,mp3,title)
    notes=["分轨可能有其他乐器或人声残留。"]
    if rel<-20:
        notes.append("钢琴比例较低，请核听。")
    if len(x)+RATE*.05<seconds*RATE:
        notes.append("使用到原录音结尾。")
    report=dict(sourceFile=path.name,start=start,seconds=qc["seconds"],target=target,model=SHA256,
                relativeDB=round(rel,2),cached=hit,quality=qc,notes=notes)
    dump(dest/"edit.json",report)
    return dict(status="ok",audio=str(wav),mp3=str(mp3),seconds=qc["seconds"],cached=hit,
                LUFS=qc["lufs"],truePeak=qc["truePeakDB"],notes=notes,elapsed=round(time.perf_counter()-t0,2))
