from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

import dj
from studio import RATE, SITE
from studio.analyze import choose_excerpt, key_estimate, tempo
from studio.brief import parse, sound_brief, find_source
from studio.dsp import edge_fade, quality, read, gain
from studio.remix import render, retime, mix_existing, nearest_tempo
from studio import vocals
from studio.audit import validate_kit


def clip(name="Close Your Eyes"):
    row=next(r for r in json.loads((SITE/"samples.json").read_text(encoding="utf8")) if r["name"]==name)
    return SITE/row["file"]


@pytest.mark.parametrize("idea,source,id_,bpm,raw",[
    ("黄霄雲的盲选 style big room","盲选","prism",128,False),
    ("《盲選》bigroom 130 bpm","盲选","halo",130,False),
    ("大展鸿图的Hard Techno 并 raw 一点","大展鸿图","foundry",156,True),
    ("揽佬的因果 hard techno","因果","foundry",156,False),
    ("《夏夜》空灵主舞台","夏夜","prism",128,False),
    ("《新歌》仓库感 BPM 160","新歌","kiln",160,False)])
def test_plan(idea,source,id_,bpm,raw):
    plan=parse(idea)
    assert (plan["sourceHint"],plan["backing"],plan["bpm"],plan["raw"])==(source,id_,bpm,raw)


def test_brief_is_generic():
    params=sound_brief("揽佬的《因果》做工业 hard techno 155 bpm")
    assert params["seconds"]<=180
    assert "155 BPM" in params["caption"]["description"]
    assert "揽佬" not in str(params) and "因果" not in str(params)


def test_file_matching(tmp_path):
    (tmp_path/"random.wav").touch()
    assert not find_source(parse("盲选"),tmp_path)
    assert find_source(parse("big room"),tmp_path).name=="random.wav"
    name="盲選 - vocal.aiff"
    (tmp_path/name).touch()
    assert find_source(parse("盲选 bigroom"),tmp_path).name==name
    (tmp_path/"盲选.mp3").touch()
    with pytest.raises(ValueError): find_source(parse("盲选"),tmp_path)


def test_search_and_catalog():
    info=validate_kit()
    assert sum(info["edits"].values())==info["files"]==1140
    assert set(info["categories"])=={"Kick","Perc","Hat","Metal","Clap","Bass","Synth",
                                      "Glitch","Vox","Drum Loop","Mix Loop","FX","Snare"}
    assert dj.search("底鼓 失真",limit=1)["count"]==26
    assert dj.search("人声")["count"]==18
    assert dj.search("128 loop",limit=2)["count"]>10


@pytest.mark.parametrize("album,speed", [("prism",128),("foundry",156),("halo",130),("kiln",160)])
def test_detection(album,speed):
    x=read(SITE/f"audio/{album}.flac",seconds=42)
    info=tempo(x,140)
    assert info["bpm"]==pytest.approx(speed,abs=.1)
    assert info["confidence"]>.5
    assert 0<=info["phase"]<60/speed
    assert 0<=choose_excerpt(x,12,info)<=30
    assert key_estimate(x)["confidence"]<=1


def test_manual_bpm():
    with pytest.raises(ValueError):
        tempo(read(clip()),128,1)
    assert nearest_tempo(78,156)==156
    assert nearest_tempo(130,128)==130
    assert nearest_tempo(192,100)==96


def test_retime():
    v=read(clip())
    assert len(retime(v,1.05))==pytest.approx(len(v)/1.05,abs=RATE*.07)
    assert np.array_equal(retime(v,1),v)
    with pytest.raises(ValueError): retime(v,8)


def test_silent_source_is_not_filled():
    x=read(SITE/"audio/prism.flac",seconds=5)
    silence=np.zeros_like(x)
    with pytest.raises(ValueError):tempo(silence)
    with pytest.raises(ValueError):quality(silence)
    with pytest.raises(ValueError):mix_existing(x,silence,1)
    voice=read(clip())
    voice[len(voice)//4:len(voice)//2]=0
    y,bed,layer=mix_existing(x,voice,1,wet=0)
    assert np.abs(layer[:RATE]).max()==0
    assert np.abs(layer[RATE+len(voice):]).max()==0
    assert np.abs(layer[RATE+len(voice)//3:RATE+len(voice)//2]).max()<.0002
    assert np.allclose(y,edge_fade(bed+layer,.0003,.076),atol=.00001)
    assert (np.linalg.norm(bed)<=np.linalg.norm(x))


def test_separate_round_trip(tmp_path,monkeypatch):
    if not vocals.verified(vocals.WEIGHTS):pytest.skip("Run setup first")
    monkeypatch.setattr(vocals,"CACHE",tmp_path)
    dry=read(clip())
    source=read(SITE/"audio/foundry.flac",start=25,seconds=4)
    x,_,ref=mix_existing(source,dry,.6,wet=0)
    y=vocals.separate(x)
    def correlation(signal):
        return np.sum(signal*ref)/np.sqrt(np.sum(signal**2)*np.sum(ref**2))
    assert correlation(y)>correlation(x)+.15
    assert np.array_equal(y,vocals.separate(x))
    assert len(list(tmp_path.rglob("*.wav")))==1


def test_wav_mp3_local_mix(tmp_path):
    receipt=render("raw hard techno",source=clip(),kind="vocal",start=0,preview=True,stems=True,output_root=tmp_path)
    wav=Path(receipt["audio"])
    assert wav.is_relative_to(tmp_path)
    meta=json.loads((wav.parent/"edit.json").read_text(encoding="utf8"))
    assert meta["quality"]["truePeakDB"]<=-1
    assert meta["quality"]["clipFrames"]==0
    assert sf.info(wav).subtype=="PCM_24"
    for item in ["backing","placed","source"]:
        assert (wav.parent/(item+".wav")).is_file()
    assert abs(len(read(wav.with_suffix(".mp3")))-sf.info(wav).frames)<2400
    assert -13<receipt["LUFS"]<-9


def test_invalid_audio(tmp_path):
    f=tmp_path/"missing.wav"
    with pytest.raises(FileNotFoundError):read(f)
    f.write_bytes(b"not wave data")
    with pytest.raises(ValueError):read(f)
    with pytest.raises(ValueError):parse("230 BPM")
    with pytest.raises(ValueError):render("big room",source=f,start=-1)
    with pytest.raises(ValueError):render("big room",source=f,bars=0)
