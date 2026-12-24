"""Regression tests for opt-in local workflows. Fixtures use the original kit only."""
import json
import shutil
from pathlib import Path

from mutagen import File
import numpy as np
import pytest
import soundfile as sf

import dj
from studio import SITE, RATE, recordings as lib, recall, piano
from studio.brief import sound_brief, acoustic_style
from studio.dsp import read
from studio.overlap import make_room


def fixture():
    entries=json.loads((SITE/"samples.json").read_text(encoding="utf8"))
    return SITE/next(x["file"] for x in entries if x["name"]=="Close Your Eyes" and x["edit"]=="Source")


def test_index_refresh_and_safety(tmp_path,monkeypatch):
    monkeypatch.setattr(lib,"INDEX",tmp_path/"private"/"library.json")
    root=tmp_path/"library"
    root.mkdir()
    vocal=root/"TEST - 黄霄雲盲選.wav"
    shutil.copyfile(fixture(),vocal)
    shutil.copyfile(fixture(),root/"skip.part.wav")
    (root/"unrelated.txt").write_text("test")
    first=lib.refresh(root)
    assert first["analyzed"]==first["indexed"]==1
    old=lib.load()
    again=lib.refresh(root)
    assert again["cached"]==1 and again["analyzed"]==0 and old==lib.load()
    result=lib.search(old,"黄霄云 盲选")
    assert result["count"]==1
    code=result["hits"][0]["id"]
    assert lib.pick(code)==lib.pick("黃霄雲盲選")==vocal
    assert lib.pick("没有",optional=True) is None
    shutil.copyfile(vocal,root/"ALT - 黄霄雲盲選.wav")
    assert lib.refresh(root)["indexed"]==2
    with pytest.raises(ValueError,match="多个"):
        lib.pick("黄霄云盲选")
    vocal.write_bytes(b"corrupt")
    with pytest.raises(ValueError,match="变化"):
        lib.checked_source(old,code)
    assert lib.refresh(root)["skipped"]==1
    old["items"][code]["path"]="../other.wav"
    shutil.copyfile(fixture(),tmp_path/"other.wav")
    with pytest.raises(ValueError,match="目录"):
        lib.checked_source(old,code)
    assert lib.refresh(root)["cached"]==1


def test_search_must_match_key_and_tempo_at_the_same_time():
    d=dict(path="Folder/Test.wav",seconds=212,windows=[
        dict(t=20,bpm=160,tc=.8,key="C#m",kc=.8),dict(t=60,bpm=136,tc=.8,key="A",kc=.9)])
    index={"items":{"abc12345":d}}
    assert not lib.search(index,bpm=136,key="C#m")["count"]
    assert lib.search(index,bpm=159,key="D♭m")["hits"][0]["at"]==20
    assert lib.search(index,bpm=137,key="A")["hits"][0]["at"]==60
    with pytest.raises(ValueError):
        lib.search(index,bpm=310)
    with pytest.raises(ValueError):
        lib.search(index,tolerance=-1)


def test_private_page_and_missing_sessions(tmp_path,monkeypatch):
    monkeypatch.setattr(recall,"RENDERS",tmp_path)
    monkeypatch.setattr(lib,"INDEX",tmp_path/"db.json")
    library=tmp_path/"source"
    library.mkdir()
    shutil.copyfile(fixture(),library/"Test - this # one.wav")
    lib.refresh(library)
    page=Path(lib.local_page(lib.load(),tmp_path/"renders"/"Library"/"index.html"))
    content=page.read_text(encoding="utf8")
    assert "this%20%23%20one.wav" in content and "connect-src 'none'" in content
    assert "/*library*/" not in content and "new Set([])" in content
    assert "../../docs/edits/index.html" in content
    assert recall.auto_template("UK Garage") is None
    assert not dj.proposal("《未知》爵士纯钢琴")["backing"]
    with pytest.raises(ValueError,match="伴奏"):
        dj.run(vars(dj.command_parser().parse_args(["mix","《未知》钢琴独奏"])))


def add_session(tmp_path, name, title, style, bpm, stems):
    root=tmp_path/"Style-Studies"
    code="Test-"+name
    folder=root/"Stems"/code
    folder.mkdir(parents=True)
    data=dict(id=code,title=title,bed=name,genre=style,bpm=bpm,
              stems={s:f"Stems/{code}/{s}.wav" for s in stems},
              marks=[["In",8],["Drop",24]],duration=12,stemOffsetDB=-6)
    (folder/"mix.json").write_text(json.dumps(data,ensure_ascii=False),encoding="utf8")
    return root,data


def test_session_routing_and_gains(tmp_path,monkeypatch):
    monkeypatch.setattr(recall,"RENDERS",tmp_path)
    monkeypatch.setattr(lib,"INDEX",tmp_path/"library.json")
    monkeypatch.setattr(dj,"find_source",lambda plan:None)
    root,swell=add_session(tmp_path,"Swell","夹具","Liquid DnB",168,["Swell","Voice","Returns"])
    _,parlor=add_session(tmp_path,"Parlor","月光","Ragtime Vocal",120,["Parlor","Voice"])
    add_session(tmp_path,"Maple","四季","Ragtime Piano",132,["Maple","Piano"])
    add_session(tmp_path,"Vesper","盲选","Classical Nocturne",None,["Vesper","Piano"])
    assert recall.auto_template("《夹具》Liquid DnB")=="swell"
    assert recall.auto_template("《夹具》Ragtime 人声")=="parlor"
    assert recall.auto_template("《夹具》Ragtime 钢琴独奏") is None
    assert recall.auto_template("《Ragtime》Big Room") is None
    assert recall.auto_template("Raw Techno") is None
    assert recall.entrance(parlor,8,120)==8
    assert recall.one("《四季》 Ragtime 纯钢琴")[1]["bed"]=="Maple"
    assert recall.one("《盲选》夜曲")[1]["bed"]=="Vesper"
    assert recall.command("Ragtime")["count"]==2
    plan=dj.proposal("《四季》 Ragtime")
    assert plan["recall"]==plan["backing"]=="Maple" and "template" not in plan
    assert dj.proposal("《夹具》 Liquid DnB")["template"]=="Swell"
    assert recall.gains(swell,["人声=+0.8","回声=-2","伴奏=-1"])=={"Voice":.8,"Returns":-2,"Swell":-1}
    for invalid in ("伴奏=nan","伴奏=10","钢琴=2","人声"):
        with pytest.raises(ValueError):
            recall.gains(swell,[invalid])
    with pytest.raises(ValueError,match="版本名"):
        recall.one("Ragtime")
    with pytest.raises(ValueError,match="工程文件"):
        recall.inside(root,"../source.wav")
    src=root/swell["stems"]["Swell"]
    shutil.copyfile(fixture(),src)
    assert recall.backing("Swell")[0]==src
    swell["stemSHA"]={"Swell":"bad"}
    with pytest.raises(ValueError,match="校验"):
        recall.source_stem(root,swell,"Swell")


@pytest.mark.parametrize("name,label",[
    ("《盲选》 古典 夜曲 68 BPM","Classical Nocturne"),
    ("《四季与你》 纯钢琴 Ragtime","Ragtime Piano"),
    ("《回音如果》 钢琴纯音乐","Solo Piano"),
    ("《她说》 爵士","Jazz Piano"),("《左手指月》室内乐","Chamber Classical"),
    ("月光河畔 拉格泰姆","Ragtime")])
def test_acoustic_briefs_have_no_artist_or_song_name(name,label):
    assert acoustic_style(name)==label
    brief=sound_brief("黄霄雲 "+name)
    assert brief["seconds"]==48
    assert "黄霄" not in str(brief) and "《" not in str(brief)
    assert "vocals" in brief["caption"]["description"]
    if label=="Classical Nocturne":
        assert "68 BPM" in brief["caption"]["description"]
    assert acoustic_style("钢琴 Big Room") is None


def test_overlapping_material_only():
    bed=read(SITE/"audio/prism.flac",start=32,seconds=14)
    vocal=read(SITE/"audio/halo.flac",start=45,seconds=10.21)
    saved=bed.copy()
    quiet=np.zeros_like(vocal)
    assert make_room(bed,quiet,2) is bed
    placed=make_room(bed,vocal,2)
    a,b=RATE*2,RATE*2+len(vocal)
    assert np.array_equal(bed,saved)
    assert np.array_equal(placed[:a],bed[:a]) and np.array_equal(placed[b:],bed[b:])
    assert np.isfinite(placed).all() and placed.shape==bed.shape
    assert .7<np.linalg.norm(placed[a:b])/np.linalg.norm(bed[a:b])<.99999


def test_piano_separation_preserves_silence_and_cache(tmp_path,monkeypatch):
    # Pass an unmodified recording through the separator's sample-rate and overlap stages.
    x=read(SITE/"audio/halo.flac",start=24,seconds=3.42)
    x[RATE:RATE*2]=0
    monkeypatch.setattr(piano,"piano_chunk",lambda block:block)
    first,hit=piano.cached(x,tmp_path)
    assert not hit and first.shape==x.shape and not np.any(first[RATE:RATE*2])
    assert np.linalg.norm(first-x)/np.linalg.norm(x)<.04
    monkeypatch.setattr(piano,"separate",lambda _:pytest.fail("cache miss"))
    second,hit=piano.cached(x,tmp_path)
    assert hit and np.array_equal(first,second)
    with pytest.raises(ValueError,match="长度"):
        piano.command(source=fixture(),seconds=-1)
    with pytest.raises(ValueError,match="指定"):
        piano.command(source=fixture(),recording="test")


def test_credit_copy_no_previous_singer(tmp_path):
    wav=tmp_path/"listen.wav"
    from studio.dsp import save_pair
    media=fixture()
    enc=save_pair(wav,read(media),"Test")
    preset=dict(bed="Test",bedCredit="本地伴奏",artist="Unrelated singer")
    recall.copy_backing_credits(preset,media,wav,enc,"Test")
    text=(tmp_path/"CREDITS.txt").read_text(encoding="utf-8-sig")
    assert "Phasecrate Kit" in text and "本地伴奏" in text and "Unrelated" not in text
    for path in (wav,enc):
        t=File(path)
        assert str(t.tags.getall("COMM")[0]).strip()==text.strip()
        assert t.tags.getall("TCOP")
    assert sf.info(wav).samplerate==RATE
    inherited=recall.file_credits(enc)
    assert "未经核实" in inherited[0] and "Test" in inherited[0] and "本地伴奏" not in inherited[0]
