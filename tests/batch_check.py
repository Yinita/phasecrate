"""Exercise real file matching and the four-output batch in a temporary project.

TEST files contain two public spoken snippets from this kit. No song audio is used.
"""
from pathlib import Path
import json
import os
import shutil
import subprocess
import sys
import tempfile

import soundfile as sf
from listening_check import check
from studio import ROOT, SITE, RATE


def point_to(src,dst):
    try: os.link(src,dst)
    except OSError:shutil.copyfile(src,dst)


def run():
    with tempfile.TemporaryDirectory(prefix="phasecrate-batch-") as folder:
        root=Path(folder)
        for name in ("inbox","docs/audio","docs/kit","studio"):
            (root/name).mkdir(exist_ok=True,parents=True)
        for item in (ROOT/"studio").glob("*.py"): shutil.copyfile(item,root/"studio"/item.name)
        for item in ["dj.py","docs/tracks.json","docs/samples.json"]: shutil.copyfile(ROOT/item,root/item)
        for item in (SITE/"audio").glob("*.flac"):
            point_to(item,root/"docs/audio"/item.name)
        rows=json.loads((SITE/"samples.json").read_text(encoding="utf8"))
        for hint,clip in [("盲選","Close Your Eyes"),("大展鸿图","Into The Dark")]:
            entry=next(r for r in rows if r["category"]=="Vox" and r["name"]==clip)
            source=SITE/entry["file"]
            point_to(source,root/"docs"/entry["file"])
            # TEST-only labels exercise recognition in isolation, never in a user's inbox.
            shutil.copyfile(source,root/"inbox"/("TEST-"+hint+"-口白测试-干声.wav"))
        def command(*args):
            result=subprocess.run([sys.executable,"dj.py",*args],cwd=root,capture_output=True,
                                  encoding="utf8",errors="replace",timeout=160)
            if result.returncode: raise RuntimeError(result.stdout+result.stderr)
            return json.loads(result.stdout)
        data=command("batch","--preview")
        assert len(data)==4
        assert [r["track"] for r in data]==["Prism","Halo","Foundry","Kiln"]
        for item in data:
            wav=Path(item["audio"])
            assert wav.is_relative_to(root/"renders") and wav.is_file()
            assert sf.info(wav).samplerate==RATE and sf.info(wav).subtype=="PCM_24"
            assert item["sections"]==1
            assert item["truePeak"]<=-1
            meta=json.loads((wav.parent/"edit.json").read_text(encoding="utf8"))
            assert meta["sourceFile"].startswith("TEST-")
            assert meta["kind"]=="vocal"
            for file in ("source.wav","placed.wav","backing.wav","preview.mp3"):
                assert (wav.parent/file).is_file()
        check(Path(data[0]["review"]))
        direct=command("mix","Raw 160 BPM","--sample","Into The Dark","--preview")
        assert direct["track"]=="Kiln"
        assert Path(direct["audio"]).is_file()
        print("batch OK",[(i["track"],i["elapsed"],i["LUFS"]) for i in data],"direct",direct["elapsed"])


if __name__=="__main__":run()
