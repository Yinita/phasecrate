"""Private vocal isolation using Kim_Vocal_2 in ONNX Runtime.

Only a model is fetched. Input audio never goes over the network. The weights are
not distributed here. Parameters come from TRvlvr/application_data.
"""
from __future__ import annotations

import hashlib
import io
import os
from functools import lru_cache
from pathlib import Path
import tempfile
import urllib.request

import numpy as np
from scipy import signal
import soundfile as sf

from . import CACHE, RATE

SOURCE = "https://github.com/TRvlvr/model_repo/releases/download/all_public_uvr_models/Kim_Vocal_2.onnx"
DIGEST = "ce74ef3b6a6024ce44211a07be9cf8bc6d87728cc852a68ab34eb8e58cde9c8b"
WEIGHTS = CACHE / "models" / "Kim_Vocal_2.onnx"
NFFT = 7680
HOP = 1024
FRAMES = 256
SIZE = (FRAMES-1)*HOP
FREQ = 3072
PAD = 8192


def verified(path):
    if not path.is_file() or path.stat().st_size != 66759214: return False
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()==DIGEST


def install():
    if verified(WEIGHTS):
        return WEIGHTS
    WEIGHTS.parent.mkdir(parents=True, exist_ok=True)
    fd,tmp = tempfile.mkstemp(dir=WEIGHTS.parent, suffix=".partial")
    try:
        with os.fdopen(fd, "wb") as dest, urllib.request.urlopen(SOURCE, timeout=95) as response:
            total=0
            while chunk:=response.read(1024*256):
                total+=len(chunk)
                if total>66759214: raise ValueError("模型大小不符。")
                dest.write(chunk)
        if not verified(Path(tmp)): raise ValueError("模型文件校验失败。")
        os.replace(tmp, WEIGHTS)
    finally:
        Path(tmp).unlink(missing_ok=True)
    return WEIGHTS


@lru_cache(maxsize=1)
def session():
    import onnxruntime as ort
    if not verified(WEIGHTS):
        raise ValueError("本地缺少人声分离模型，先运行 python dj.py setup 安装。也可以直接导入干声。")
    options = ort.SessionOptions()
    options.intra_op_num_threads = min(6, max(1,(os.cpu_count() or 4)//2))
    options.inter_op_num_threads = 1
    options.add_session_config_entry("session.intra_op.allow_spinning","0")
    return ort.InferenceSession(str(WEIGHTS), sess_options=options, providers=["CPUExecutionProvider"])


def extract_chunk(x, denoise):
    """Complex STFT with [left-real, left-imag, right-real, right-imag] in raw FFT scale."""
    _,_,z = signal.stft(x.T, fs=44100, window="hann", nperseg=NFFT, noverlap=NFFT-HOP,
                        nfft=NFFT, boundary="even", padded=False, axis=-1)
    assert z.shape==(2,NFFT//2+1,FRAMES)
    raw = z[:,:FREQ,:]*(NFFT/2)
    a = np.stack([raw.real,raw.imag],axis=1).reshape(1,4,FREQ,FRAMES).astype("f")
    a[:,:,:3,:]=0
    net = session()
    out = net.run(None, {"input": a})[0]
    if denoise:
        out = (out - net.run(None,{"input": -a})[0])*.5
    spec = np.zeros_like(z)
    spec[:,:FREQ] = (out[0,::2]+1j*out[0,1::2]) * (1.009/(NFFT/2))
    _,w = signal.istft(spec,fs=44100,nperseg=NFFT,noverlap=NFFT-HOP,nfft=NFFT,
                      input_onesided=True,boundary=True,time_axis=-1,freq_axis=-2)
    return w.T.astype("f")


def separate(x, high=False, cache=True, progress=None):
    """Keep the original duration and silences. Use short overlaps for a preview."""
    if not np.isfinite(x).all() or x.ndim!=2 or x.shape[1]!=2: raise ValueError("无效立体声音频。")
    if len(x)<RATE*.25: raise ValueError("人声材料太短。")
    digest=hashlib.sha256(np.ascontiguousarray(x).view(np.uint8)).hexdigest()
    file=CACHE/"stems"/(digest[:24]+("-hq" if high else "-fast")+"-kv2.wav")
    if cache and file.is_file():
        try:
            audio,sr=sf.read(file,dtype="float32")
            if sr==RATE and audio.shape==x.shape and np.isfinite(audio).all():
                return audio
        except sf.LibsndfileError: pass
    session()
    src=signal.resample_poly(x,147,160,axis=0)
    step=SIZE//2 if high else SIZE-2*PAD
    left=(SIZE-step)//2
    count=max(1,int(np.ceil(len(src)/step)))
    xp=np.pad(src,((left,(count-1)*step+SIZE-left-len(src)),(0,0)))
    acc=np.zeros_like(xp)
    ws=np.zeros((len(xp),1),np.float32)
    window=np.ones((SIZE,1),"f")
    r=np.sin(np.linspace(0,np.pi/2,SIZE-step,dtype="f"))**2
    window[:len(r),0]=r
    window[-len(r):,0]=r[::-1]
    for i in range(count):
        pos=i*step
        piece=xp[pos:pos+SIZE]
        if np.max(np.abs(piece))>1e-5:
            acc[pos:pos+SIZE] += window*extract_chunk(piece,high)
        ws[pos:pos+SIZE]+=window
        if progress: progress(i+1,count)
    y=acc[left:left+len(src)] / np.maximum(ws[left:left+len(src)],1e-6)
    y=signal.resample_poly(y,160,147,axis=0)[:len(x)]
    if y.shape!=x.shape or not np.isfinite(y).all():
        raise RuntimeError("分离结果异常。")
    if cache:
        file.parent.mkdir(parents=True,exist_ok=True)
        fd,name=tempfile.mkstemp(dir=file.parent,suffix=".wav")
        os.close(fd)
        try:
            sf.write(name,y,RATE,subtype="FLOAT")
            os.replace(name,file)
        finally:
            Path(name).unlink(missing_ok=True)
    return y
