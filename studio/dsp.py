"""File-in/file-out audio editing primitives. No synthesizers, scores or sequencers."""
from __future__ import annotations

from pathlib import Path
import json
import math
import shutil
import subprocess

import numpy as np
import pyloudnorm as pyln
from scipy import ndimage, signal
import soundfile as sf

from . import RATE, AUDIO_EXT


def db(x):
    return 20.0 * np.log10(np.maximum(1e-10, np.abs(x)))


def gain(d):
    return np.power(10.0, np.asarray(d) / 20.0)


def call(cmd, *, data=None):
    proc = subprocess.run(cmd, input=data, capture_output=True, check=False)
    if proc.returncode:
        raise ValueError(proc.stderr.decode("utf8", "replace").strip()[-600:] or "Audio command failed")
    return proc.stdout


def ffmpeg(*args, data=None):
    binary = shutil.which("ffmpeg")
    if not binary:
        raise RuntimeError("请先安装 FFmpeg 并把它添加到 PATH。")
    return call([binary, "-v", "error", "-nostdin", *map(str, args)], data=data)


def read(path, rate=RATE, start=0.0, seconds=None):
    """Decode a local, existing file. No protocol URLs are accepted."""
    path = Path(path).resolve(strict=True)
    if not path.is_file() or path.suffix.lower() not in AUDIO_EXT:
        raise ValueError("请选择受支持的音频文件。")
    args = ["-protocol_whitelist", "file,pipe"]
    if path.suffix.lower() == ".webm":
        # Seeking to timestamp zero can skip the first Opus packet in WebM.
        # Count decoded samples instead so an excerpt matches the full import.
        first = round(start * rate)
        trim = f"atrim=start_sample={first}"
        if seconds is not None:
            trim += f":end_sample={first + round(seconds * rate)}"
        args.extend(["-i", path, "-af", f"aresample={rate},{trim},asetpts=N/SR/TB"])
    else:
        args.extend(["-ss", str(start), "-i", path])
        if seconds is not None:
            args.extend(["-t", str(seconds)])
    raw = ffmpeg(*args, "-map", "0:a:0", "-ar", rate, "-ac", 2, "-f", "f32le", "pipe:1")
    x = np.frombuffer(raw, dtype="<f4").reshape(-1, 2).copy()
    if not len(x) or not np.isfinite(x).all():
        raise ValueError("没有可用音频，请检查起点或文件编码。")
    return x



def filter_audio(x, chain, sr=RATE):
    raw = ffmpeg("-f", "f32le", "-ar", sr, "-ac", 2, "-i", "pipe:0",
                 "-af", chain, "-ar", sr, "-ac", 2, "-f", "f32le", "pipe:1",
                 data=np.ascontiguousarray(x, dtype="<f4").tobytes())
    return np.frombuffer(raw, "<f4").reshape(-1, 2).copy()


def edge_fade(x, start=0.0006, end=0.025, sr=RATE):
    """Short equal-power edge tapers for clicks, preserving all internal gaps."""
    y = x.copy()
    for a, secs in [(y, start), (y[::-1], end)]:
        n = min(len(x) // 2, round(sr * secs))
        if n:
            a[:n] *= np.sin(np.linspace(0, math.pi / 2, n, dtype=np.float32))[:, None] ** 2
    return y


def rms_blocks(x, size):
    n = len(x) // size
    if not n:
        return np.array([np.sqrt(np.mean(np.square(x)))])
    return np.sqrt(np.mean(np.square(x[:n * size]).reshape(n, -1), axis=1))


def waveform(x, bins=128):
    """Bounded visualization computed from the actual signal."""
    mx = np.max(np.abs(x), axis=1) if x.ndim == 2 else np.abs(x)
    n = int(math.ceil(len(x) / bins))
    frame = np.pad(mx, (0, n * bins - len(mx))).reshape(bins, n)
    peak = frame.max(axis=1)
    energy = np.sqrt((frame * frame).mean(axis=1))
    v = (0.44 * peak + 0.56 * energy) ** 0.72
    return np.rint(v * (100 / max(1e-8, v.max()))).astype(int).tolist()


def loudness(x, sr=RATE):
    if len(x) < sr * .4:
        return float(db(np.sqrt(np.mean(x*x))))
    return float(pyln.Meter(sr).integrated_loudness(x))


def peak_series(x):
    """Oversample in overlapping blocks to keep memory bounded."""
    peaks = np.empty(len(x), np.float32)
    for i in range(0, len(x), RATE * 4):
        part = x[max(i - 32, 0): i + RATE * 4 + 32]
        os = signal.resample_poly(part, 4, 1, axis=0)
        keep = os[(32*4 if i else 0):][:4 * RATE * 4]
        peaks[i:i+len(keep)//4] = np.max(np.abs(keep).reshape(-1,8), axis=1)
    return peaks


def true_peak(x):
    return float(db(np.max(peak_series(x))))


def quality(x, sr=RATE):
    if x.ndim != 2 or x.shape[1] != 2 or not np.isfinite(x).all():
        raise ValueError("音频中包含非法数值或声道不正确。")
    r = rms_blocks(x, int(sr * .05))
    pad = np.diff(np.r_[False, r < gain(-57), False].astype(int))
    sil = (np.flatnonzero(pad == -1) - np.flatnonzero(pad == 1)) * .05
    lufs = loudness(x, sr)
    if not np.isfinite(lufs):
        raise ValueError("无法导出空白音频。")
    return dict(seconds=round(len(x)/sr, 4), sampleRate=sr, lufs=round(lufs, 2),
                peakDB=round(float(db(np.abs(x).max())), 2),
                truePeakDB=round(true_peak(x), 2),
                clipFrames=int(np.count_nonzero(np.max(np.abs(x), axis=1) >= .99999)),
                longestSilence=round(float(np.max(sil, initial=0)), 3),
                monoLossDB=round(float(db(np.linalg.norm(x.mean(axis=1)) * math.sqrt(2) / max(1e-9, np.linalg.norm(x)))), 2))


def master(x, target=-11, peak=-1.25):
    """Transparent linked, lookahead peak control. Never fill quiet gaps."""
    l = loudness(x)
    if not np.isfinite(l) or l < -65:
        raise ValueError("素材近乎静音，无法制成混音。")
    x = x.astype(np.float32) * np.float32(gain(np.clip(target - l, -18, 18)))
    ceiling = float(gain(peak - .08))
    # A 7 ms look-ahead, 4 ms initial hold, and 35 ms release window.
    env = ndimage.maximum_filter1d(peak_series(x), size=529, origin=-72)
    reduction = np.minimum(1, ceiling / np.maximum(env, 1e-8))
    hold = ndimage.minimum_filter1d(reduction, 1681, origin=790)
    smooth = ndimage.uniform_filter1d(hold, 337)
    y = x * smooth[:, None]
    y *= np.float32(gain(min(0, peak - true_peak(y))))
    return y


def save_pair(path, x, title, artist="Phasecrate"):
    path = Path(path)
    path.parent.mkdir(exist_ok=True, parents=True)
    sf.write(path, x, RATE, subtype="PCM_24")
    mp3 = path.with_suffix(".mp3")
    ffmpeg("-y", "-i", path, "-map_metadata", "-1", "-codec:a", "libmp3lame",
           "-q:a", 2, "-metadata", "artist="+artist, "-metadata", "title="+title, mp3)
    decoded = read(mp3)
    if abs(len(decoded)-len(x)) > RATE * .06 or np.abs(decoded).max() < .001:
        raise RuntimeError("MP3 时长或解码校验失败。")
    return mp3


def dump(path, data, compact=False):
    Path(path).write_text(json.dumps(data, ensure_ascii=False, allow_nan=False,
                          separators=(",", ":") if compact else None,
                          indent=None if compact else 2) + "\n", encoding="utf-8")
