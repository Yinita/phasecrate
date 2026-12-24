"""Selective attenuation of competing sustained frequencies in two existing recordings."""
from __future__ import annotations

import numpy as np
from scipy import ndimage, signal

from . import RATE
from .dsp import db, edge_fade, gain


def _mask(voice, instrument, hz):
    # Narrow spectral peaks persisting across frames indicate pitched material.
    # Median smoothing along time leaves drum attacks out of this decision.
    held=ndimage.median_filter(instrument,size=(1,11))
    nearby=ndimage.median_filter(instrument,size=(19,1))
    harmonic=held**2/(held**2+nearby**2+1e-10)
    sustained=ndimage.median_filter(voice,size=(1,7))
    heard=np.max(sustained,axis=0,keepdims=True)
    level=np.clip((db(heard)+47)/20,0,1)
    relative=sustained/(heard+1e-7)
    peaks=ndimage.maximum_filter1d(relative,3,axis=0)

    # For each backing frequency, measure the surrounding sung partials at the
    # most exposed semitone intervals. Leave a shared unison essentially intact.
    bins=np.arange(len(hz))
    ratio=2**(1/12)
    below=np.rint(bins/ratio).astype(int)
    above=np.minimum(len(hz)-1,np.rint(bins*ratio).astype(int))
    near=np.maximum(peaks[above],peaks[below])
    clash=np.clip(near-.84*peaks,0,1)
    band=np.clip((hz-220)/180,0,1)*np.clip((4650-hz)/1200,0,1)
    strength=band[:,None]*harmonic*level*(.17+.83*clash)
    control=ndimage.gaussian_filter(strength,(1.05,2.9))
    return gain(np.float32(-6.8)*control).astype(np.float32)


def make_room(bed, voice, position):
    """Apply one phase-coherent stereo mask to the music. No edits to the singer.

    Operates on bounded slices with extra handles, so the maximum memory use
    does not scale with the duration of the full track.
    """
    start=round(position*RATE)
    size=min(len(voice),len(bed)-start)
    if start<0 or size<8192 or not np.any(voice[:size]):
        return bed
    out=bed.copy()
    n=4096
    step=768
    block=step*600
    handles=step*24
    opts=dict(fs=RATE,nperseg=n,noverlap=n-step)
    for index in range(0,size,block):
        a=max(index-handles,0)
        b=min(index+block+handles,size)
        x=bed[start+a:start+b]
        singer=voice[a:b]
        if np.max(np.abs(singer))<.001:
            continue
        hz,_,z=signal.stft(x.T,**opts)
        _,_,v=signal.stft(singer.mean(axis=1),**opts)
        k=np.searchsorted(hz,5100)
        inst=np.sqrt(np.mean(np.square(np.abs(z[:,:k])),axis=0))
        z[:,:k]*=(_mask(np.abs(v[:k]),inst,hz[:k])-1)[None,:,:]
        z[:,k:]=0
        _,correction=signal.istft(z,**opts)
        correction=edge_fade(correction.T[:b-a],.039,.135)
        count=min(block,size-index)
        out[start+index:start+index+count]+=correction[index-a:index-a+count]
    return out
