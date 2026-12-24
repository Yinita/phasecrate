"""Prepare site masters and cues from locally archived Sound renders."""
import shutil

import numpy as np
import soundfile as sf

from . import SITE, CACHE, RENDERS, RATE
from .dsp import dump, edge_fade, filter_audio, master, quality, save_pair, waveform

TRACKS = {
    "prism": dict(family="big", version="A", title="Prism", name="折光", genre="Big Room", bpm=128, color="#759dff",
                  link="盲选", attribution="黄霄雲", cue=15, description="玻璃拨弦、铜管主音与两次主舞台 Drop",
                  markers=[("Intro", 0), ("Build", 8), ("Drop 1", 16), ("Break", 32),
                           ("Build 2", 40), ("Drop 2", 48), ("Outro", 64)]),
    "foundry": dict(family="raw", version="A", title="Foundry", name="熔炉", genre="Raw Hard Techno", bpm=156, color="#ff5834",
                   link="大展鸿图", attribution="", cue=12.3077, description="失真底鼓、金属切分与仓库警报声",
                   markers=[("Intro", 0), ("Build", 8), ("Drop 1", 16), ("Break", 32),
                            ("Build 2", 40), ("Drop 2", 48), ("Outro", 72)]),
    "halo": dict(family="big", version="B",title="Halo",name="光晕",genre="Big Room",bpm=130,
                 color="#80d7ff",link="盲选",attribution="黄霄雲",cue=14.7692,
                 description="钢琴与弦乐留白、旋律主导的主舞台 Drop",
                 markers=[("Intro",0),("Verse",8),("Build",16),("Drop 1",24),("Break",40),
                          ("Build 2",48),("Drop 2",56),("Outro",72)]),
    "kiln": dict(family="raw",version="B",title="Kiln",name="炽窑",genre="Raw Hard Techno",bpm=160,
                 color="#ff9b36",link="大展鸿图",attribution="",cue=12,
                 description="木击与铜锣、重失真底鼓和密集的后半段",
                 markers=[("Intro",0),("Build",8),("Drop 1",16),("Break",40),
                          ("Build 2",48),("Drop 2",56),("Outro",80)])
}


def prepare(key, x):
    # Shape the spectrum conservatively for each recording.
    if key=="halo":
        x = filter_audio(x, "highpass=f=25,bass=g=2.1:f=86:w=0.82,"
                           "equalizer=f=3200:t=q:w=1.15:g=-0.8,treble=g=0.45:f=10100")
        return master(edge_fade(x,.0003,.095),-10.0,-1.30)
    if key=="kiln":
        x = filter_audio(x,"highpass=f=26,equalizer=f=300:t=q:w=1.05:g=-1.0,"
                           "equalizer=f=1250:t=q:w=.85:g=0.9,treble=g=1.0:f=8500")
        return master(edge_fade(x,.0003,.11),-10.05,-1.30)
    if key == "prism":
        x = filter_audio(x, "highpass=f=26,bass=g=1.75:f=78:w=0.75,"
                            "equalizer=f=2900:t=q:w=1.2:g=-1.25,treble=g=0.75:f=9800,"
                            "acompressor=threshold=0.16:ratio=1.8:attack=23:release=140:knee=4:link=maximum")
        return master(edge_fade(x, .0003, .20), -9.85, -1.30)
    x = filter_audio(x, "highpass=f=24,equalizer=f=260:t=q:w=0.8:g=-1.1,"
                        "equalizer=f=920:t=q:w=0.85:g=1.35,treble=g=0.8:f=9700")
    x = .72*x + .28*np.tanh(2.4*x)/1.42
    return master(edge_fade(x, .0003, .09), -10.15, -1.3)


def main():
    target = SITE / "audio"
    target.mkdir(parents=True, exist_ok=True)
    publish = RENDERS / "instrumentals"
    tracks = []
    for key, info in TRACKS.items():
        x, sr = sf.read(CACHE / "sound" / (key+".wav"), dtype="float32")
        assert sr == RATE
        y = prepare(key, x)
        assert len(y) == len(x)
        stats = quality(y)
        print(key, stats, flush=True)
        assert stats["clipFrames"] == 0 and stats["truePeakDB"] <= -1.1
        path = publish / (key+".wav")
        mp3 = save_pair(path, y, info["title"]+" · "+info["genre"]+" (Original Instrumental)")
        shutil.copyfile(mp3, target / mp3.name)
        # Lossless audio is the master used by the offline renderer and browser editor.
        sf.write(target / (key+".flac"), y, sr, subtype="PCM_24")
        markers = [{"label": n, "sec": round(b*240/info["bpm"], 4)} for n, b in info["markers"]]
        track = dict(info, id=key, url=f"audio/{key}.mp3", master=f"audio/{key}.flac",
                     art=f"art/{key}.webp", wave=waveform(y, 960), stats=stats, markers=markers)
        tracks.append(track)
        dump(publish / (key+".json"), {k:v for k,v in track.items() if k!="wave"})
    dump(SITE/"tracks.json", tracks, True)


if __name__ == "__main__":
    main()
