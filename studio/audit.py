"""Read back every sample, archive member and backing. Fail closed before public release."""
from __future__ import annotations
import hashlib
import json
from collections import Counter
import wave
import zipfile

import numpy as np
from . import RATE, SITE, RENDERS
from .analyze import tempo
from .crate import entry_zip_name
from .dsp import read, quality, dump


def validate_kit():
    items=json.loads((SITE/"samples.json").read_text(encoding="utf-8"))
    files={row["file"] for row in items}
    assert len(files)==len(items)==len({row["id"] for row in items})
    assert files=={f"kit/{f.name}" for f in (SITE/"kit").glob("*.wav")}
    flags=[]
    lengths=[]
    for row in items:
        path=SITE/row["file"]
        assert path.resolve().parent==(SITE/"kit").resolve()
        assert path.stat().st_size==row["bytes"]
        with wave.open(str(path),"rb") as f:
            assert f.getframerate()==RATE and f.getnchannels()==2 and f.getsampwidth()==2
            assert f.getnframes()==row["frames"]
            raw=f.readframes(f.getnframes())
            assert row["id"].endswith(hashlib.sha256(raw).hexdigest()[:10])
            data=np.frombuffer(raw, "<i2").reshape(-1,2)
            a=np.abs(data).max(axis=1)
            assert 23000 < a.max()<29999, (row["id"],a.max())
            assert not a[0] and not a[-1]
            if row["bpm"]:
                assert len(data)==round(row["bars"]*240*RATE/row["bpm"])
            else:
                onset=np.flatnonzero(a > a.max()*.03)
                if len(onset) and (onset[0]>.15*RATE and row["edit"]=="Source" and row["category"] in ("Kick","Snare","Hat","Clap")):
                    flags.append([row["name"],row["id"],round(float(onset[0])/RATE,3)])
            lengths.append(len(data))
    return dict(files=len(files),frames=sum(lengths),bytes=sum(x["bytes"] for x in items),
                edits=dict(Counter(x["edit"] for x in items)),categories=dict(Counter(x["category"] for x in items)),
                review=flags)


def audit():
    kit=validate_kit()
    zfile=RENDERS/"Phasecrate-Kit-01.zip"
    if zfile.exists():
        with zipfile.ZipFile(zfile) as z:
            assert not z.testzip()
            assert sum(1 for fn in z.namelist() if fn.endswith(".wav"))==kit["files"]
            assert json.loads(z.read("Phasecrate/samples.json"))==json.loads((SITE/"samples.json").read_text(encoding="utf8"))
            for item in json.loads(z.read("Phasecrate/samples.json")):
                assert z.read(entry_zip_name(item))==(SITE/item["file"]).read_bytes(), item["id"]
        with zfile.open("rb") as file:
            kit["zipSHA256"]=hashlib.file_digest(file,"sha256").hexdigest()
    print(kit, flush=True)
    report={"kit":kit,"backings":{}}
    for row in json.loads((SITE/"tracks.json").read_text(encoding="utf-8")):
        path=SITE/row["master"]
        x=read(path)
        meta=quality(x)
        other=read(SITE/row["url"])
        assert abs(len(other)-len(x))<RATE*.06
        assert meta["truePeakDB"]<=-1.0 and meta["clipFrames"]==0
        assert np.max(np.abs(other))<=1
        assert abs(tempo(x,row["bpm"])["bpm"]-row["bpm"])<.25
        report["backings"][row["id"]]=meta | {"mp3Seconds":len(other)/RATE,"mp3Peak":round(float(np.abs(other).max()),4)}
        print(row["id"],report["backings"][row["id"]],flush=True)
    dump(RENDERS/"qa.json",report)


if __name__=="__main__":
    audit()
