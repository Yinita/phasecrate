"""Tempo, phase and tonal analysis of user supplied recordings. No model requests."""
from __future__ import annotations

import math
import numpy as np
from scipy import signal, ndimage
from . import RATE
from .dsp import rms_blocks, db


def onset_curve(x, sr=RATE, hz=200):
    """Combine changes in three frequency bands rather than favoring syllable rate."""
    mono = x.mean(axis=1).astype("f")
    half = signal.resample_poly(mono, 1, 4)
    sr = sr//4
    hop = sr//hz
    env = []
    for band in [145, (150,2800), 3100]:
        kind = "bandpass" if isinstance(band, tuple) else "highpass" if band==3100 else "lowpass"
        y = signal.sosfilt(signal.butter(2, band, fs=sr, btype=kind, output="sos"), half)
        rms = np.sqrt(rms_blocks(y, hop))
        diff = np.maximum(0, rms - np.roll(rms, 3))
        diff[:3] = 0
        diff /= max(1e-4, np.percentile(diff, 99))
        env.append(np.clip(diff,0,4))
    return ndimage.gaussian_filter1d(.52*env[0]+.3*env[1]+.18*env[2], .95)


def tempo(x, preferred=128, manual=None, sr=RATE):
    """Return beat phase relative to the *analyzed slice*. Half/double aliases are tested."""
    if len(x) < sr*.45 or np.max(np.abs(x)) < 1e-5:
        raise ValueError("音频过短或音量太低。请选择包含清晰节拍的片段。")
    if manual is not None and not (45<=manual<=230):
        raise ValueError("手动 BPM 范围为 45 到 230。")
    fps = 200
    y = onset_curve(x[:sr*180], sr, fps)
    centered = y - np.mean(y)
    corr = signal.correlate(centered, centered, method="fft", mode="full")[len(y)-1:]
    corr /= max(1e-9,corr[0])
    candidates = np.arange(67.,195.,.05)
    period = 60*fps/candidates
    scores = np.zeros_like(period)
    # Multiple lags reject brittle estimates from a single kick, pickup or snare.
    for lag,w in [(1,1), (2,.8), (3,.4), (4,.8), (8,.52),(16,.4),(32,.22)]:
        scores += w*np.interp(period*lag, np.arange(len(corr)), corr, right=0)
    scores *= 1 - .25*np.abs(np.log2(candidates/preferred))
    best = np.argmax(scores)
    detected = float(candidates[best])
    if abs(detected-round(detected)) < .12:
        detected=round(detected)
    bpm = float(manual or detected)
    if not manual:
        alts = [v for v in [bpm*.5,bpm,2*bpm] if 60<=v<=205]
        bpm = min(alts,key=lambda v:abs(math.log(v/preferred)))
    step = fps*60/bpm
    indexes = np.rint(np.arange(len(y)) % step / step*200).astype(int)%200
    v = np.bincount(indexes, weights=y, minlength=200)
    phase = (np.argmax(ndimage.gaussian_filter1d(v, 3.2, mode="wrap"))/200*step/fps-.008)%(step/fps)
    if phase>step/fps-.022:
        phase=0.
    confidence = np.clip(scores[best]/2.6,0,1) * min(1,len(y)/(fps*12))
    return dict(bpm=round(bpm,2), phase=round(float(phase),4),
                confidence=round(float(confidence),3), measured=round(detected,2))


def chroma(x, sr=RATE):
    """Summed interpolated spectral salience, excluding sub and drum transients."""
    y = x[:sr*135].mean(axis=1)
    y = signal.resample_poly(y,1,4)
    sr = sr//4
    n=8192
    if len(y)<n:
        return np.zeros(12)
    mags = np.zeros(n//2+1)
    w = np.hanning(n)
    for i in range(0,len(y)-n+1,n//3):
        mag = np.abs(np.fft.rfft(y[i:i+n]*w))
        tonal = np.maximum(0,mag - ndimage.uniform_filter1d(mag,21))
        mags+=np.power(tonal,1.25)
    freq = np.fft.rfftfreq(n,1/sr)
    ok = (freq>75) & (freq<2100)
    midi = 69+12*np.log2(freq[ok]/440)
    near = np.rint(midi).astype(int)
    p=np.bincount(near%12,weights=mags[ok]*(1-np.abs(midi-near)),minlength=12)
    return p/max(1e-10,p.sum())


def key_estimate(x):
    p=chroma(x)
    templates=np.array([[6.35,2.23,3.48,2.33,4.38,4.09,2.52,5.19,2.39,3.66,2.29,2.88],
                        [6.33,2.68,3.52,5.38,2.60,3.53,2.54,4.75,3.98,2.69,3.34,3.17]])
    scores=[]
    for mode,profile in enumerate(templates):
        for root in range(12):
            profile0=np.roll(profile,root)-np.mean(profile)
            r = (p - p.mean()) @ profile0/max(1e-12,np.linalg.norm(p-p.mean())*np.linalg.norm(profile0))
            scores.append((float(r), root, mode))
    scores.sort(reverse=True)
    best, root, mode = scores[0]
    name="C Db D Eb E F Gb G Ab A Bb B".split()[root] + ("m" if mode else "")
    return dict(name=name if best>.38 else "?",root=root,minor=bool(mode),
                confidence=round(float(np.clip(best*(.45+min(.55,4*(best-scores[1][0]))),0,1)),3))


def rank_excerpts(x, length, info, sr=RATE):
    """Return existing windows with active bodies and minimal cuts into a word."""
    if length*sr>=len(x):
        return [(0.,1.)]
    beat=60/info["bpm"]
    max_start=len(x)/sr-length
    step=.05
    rms=rms_blocks(x,round(step*sr))
    # Use a robust reference, including for a sparse dry recording with a quiet tail.
    peak=np.max(rms)
    if peak<1e-5: return []
    reference=max(peak*.16,np.percentile(rms,92))
    active=db(rms)-db(reference)
    score=np.clip((active+36)/34,0,1.1)
    if info["confidence"]<.24 and not info.get("manual"):
        starts=np.arange(0.,max_start+1e-5,.10)
    else:
        starts=np.arange(info["phase"],max_start+1e-5,beat)
    if not len(starts): starts=np.array([0.])
    idx=np.clip(np.rint(starts/step).astype(int),0,len(score)-1)
    end=np.clip(idx+round(length/step),0,len(score))
    cs=np.r_[0,score.cumsum(dtype="float64")]
    def avg(i,j):
        return (cs[np.clip(j,0,len(score))]-cs[np.clip(i,0,len(score))])/np.maximum(1,j-i)
    body=avg(idx,end)
    contrast=avg(idx,idx+12)-avg(idx-4,idx)
    finish=avg(end,end+4)
    # Penalize hard cuts at either edge, keeping a little pre-roll when possible.
    cuts=np.minimum(avg(idx-2,idx),avg(idx,idx+2))+np.minimum(avg(end-2,end),avg(end,end+2))
    # A brief dip between two syllables is too short. Prefer a full breath before
    # the first consonant and reserve a few frames for the natural tail.
    near=ndimage.maximum_filter1d(score,size=9,origin=4,mode="constant")
    before=near[np.maximum(0,idx-1)]*(idx>0)
    tail=avg(end-3,end)
    rest=np.clip(1-avg(idx-3,idx+5)*2,0,1)
    scores=body+.08*contrast-.035*finish-.11*cuts-.16*before-.16*tail-.13*avg(idx-12,idx)+.20*rest
    return [(round(float(starts[i]),4),float(scores[i])) for i in np.argsort(-scores) if body[i]>.035]


def choose_excerpt(x,length,info,sr=RATE):
    candidates=rank_excerpts(x,length,info,sr)
    return candidates[0][0] if candidates else 0.


def choose_two(x,lengths,info,sr=RATE):
    """Two different, chronologically ordered passages. No duplicated or filled audio."""
    first,second=lengths
    if len(x)/sr<first+second+.08:return None
    a=sorted(rank_excerpts(x,first,info,sr))
    b=sorted(rank_excerpts(x,second,info,sr))
    best=None
    index=0
    earlier=None
    for at,score in b:
        while index<len(a) and a[index][0]+first+.045<=at:
            if earlier is None or a[index][1]>earlier[1]: earlier=a[index]
            index+=1
        if earlier is None or min(earlier[1],score)<.10:continue
        value=earlier[1]+1.1*score
        if best is None or value>best[0]: best=(value,earlier[0],at)
    return best[1:] if best else None
