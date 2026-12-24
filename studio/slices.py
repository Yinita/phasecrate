"""Detect isolated hits and rank perceptually similar takes for a local crate."""
from __future__ import annotations

import numpy as np
from scipy import ndimage, signal

from . import RATE
from .dsp import gain, db, edge_fade


def regions(x, gap_ms=30, minimum_ms=27):
    """Stream-like noise gate with lookback and a separate threshold for tails."""
    scale = RATE // 1000
    envelope = np.abs(x[:len(x)//scale*scale]).reshape(-1, 2*scale).max(axis=1)
    mx = np.max(envelope, initial=0.0)
    if mx < 1e-5:
        return
    floor = max(1e-5, min(mx*.005, np.percentile(envelope, 8)*2))
    active = envelope > max(mx*.015, floor*3)
    pts = np.flatnonzero(active)
    if not len(pts):
        return
    splits = np.flatnonzero(np.diff(pts) >= gap_ms)+1
    starts = pts[np.r_[0, splits]]
    stops = pts[np.r_[splits-1, len(pts)-1]]
    limit = 0
    for i, (a0,b0) in enumerate(zip(starts, stops)):
        p = envelope[a0:b0+1].max()
        if p < max(.026*mx, floor*5):
            continue
        cut = starts[i+1] - 7 if i+1<len(starts) else len(envelope)-1
        # Refine the leading edge. Quiet attacks before crescendos survive the first gate.
        a,b = int(a0),int(b0)
        thresh = max(p*.004, floor)
        before = np.where(envelope[max(limit, a-600):a] < thresh)[0]
        if len(before):
            a = max(limit, a-600) + before[-1] + 1
        tail = envelope[b:cut] >= thresh
        quiet = np.flatnonzero(ndimage.uniform_filter1d(tail.astype("f"), 22, mode="constant") < .01)
        if len(quiet):
            tail = tail[:quiet[0]]
        indices = np.flatnonzero(tail)
        if len(indices):
            b += int(indices[-1])
        a, b = max(limit, a-2), min(cut, b+9)
        if b-a >= minimum_ms:
            yield int(a*scale), int(b*scale)
        limit = int(b)


def trim(x):
    peak = float(np.max(np.abs(x)))
    if peak < .00001:
        return None
    above = np.flatnonzero(np.max(np.abs(x),axis=1) > peak * .003)
    s,e = max(0, above[0]-54), min(len(x), above[-1]+252)
    x = x[s:e]
    if len(x) < RATE*.018:
        return None
    x = edge_fade(x, .00042, min(.014, .045*len(x)/RATE))
    return x * np.float32(gain(-1.75)/max(np.max(np.abs(x)), 1e-8))


def signature(x):
    """Band-energy distribution, temporal envelope and stereo-safe body descriptor."""
    # Average channel powers, not phase-cancelled mono.
    n = len(x)
    fft = min(4096, 2**int(np.log2(max(256,n))))
    freq, power = signal.welch(x, fs=RATE, nperseg=fft, axis=0, detrend=False)
    power = np.mean(power, axis=1)
    bands = np.histogram(freq, bins=np.r_[0,np.geomspace(38,24000,44)], weights=power)[0]
    spec = np.sqrt(bands / (np.sum(bands)+1e-12))
    rms = np.sqrt(np.mean(x[:n//40*40].reshape(40,-1)**2,axis=1))
    env = rms / max(1e-8,np.linalg.norm(rms))
    return spec.astype("f"), env.astype("f"), n


def is_similar(a,b, strict=False):
    time = abs(np.log(a[2]/b[2]))
    if time > (.13 if strict else .34):
        return False
    ds = 1 - float(a[0] @ b[0])
    de = 1 - float(a[1] @ b[1])
    return (ds + de*.32 + time*.052) < (.009 if strict else .052)


def characteristics(x):
    n = min(8192, len(x))
    freq, p = signal.welch(x, fs=RATE, nperseg=n, axis=0)
    p = np.mean(p, axis=-1)
    centroid = (p*freq).sum()/max(1e-12, p.sum())
    crest = float(db(np.abs(x).max()/max(np.sqrt(np.mean(x*x)),1e-8)))
    return {"centroid":round(centroid), "crest":round(crest,1),
            "tone":"低沉" if centroid<280 else "厚实" if centroid<1450 else "明亮" if centroid<5200 else "通透"}


def edition(x, mode):
    """Destructive production edits on copies of individual assets, no sequencing."""
    if mode == "Drive":
        # Parallel overdrive, with a DC blocker after saturation.
        z = .25*x + .75*np.tanh(x*5)
        z = signal.sosfilt(signal.butter(2, 26, fs=RATE, btype="highpass",output="sos"), z, axis=0)
    elif mode == "Tight":
        # Short exponential gate, only useful on long samples.
        t = np.arange(len(x))/RATE
        z = x * np.exp(-np.maximum(0,t-.026)*17)[:,None]
    elif mode == "Reverse":
        z = x[::-1]
    elif mode == "Down":
        z = signal.resample_poly(x, 4, 3, axis=0)
    elif mode == "Air":
        z = signal.sosfilt(signal.butter(3, 3200, btype="highpass",fs=RATE,output="sos"), x,axis=0)
        if np.abs(z).max()<.04:
            return None
    else:
        raise ValueError("Unknown edit")
    return trim(z.astype(np.float32))
