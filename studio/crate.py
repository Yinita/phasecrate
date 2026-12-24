"""Build the redistributable kit exclusively from a fixed allowlist of Sound assets.

Raw, private sessions and user imports cannot be included by directory scanning.
"""
from collections import Counter, defaultdict
from pathlib import Path
import hashlib
import json
import zipfile

import numpy as np
import soundfile as sf

from . import SITE, CACHE, RENDERS, RATE
from .dsp import dump, gain, edge_fade, waveform
from .slices import characteristics, edition, is_similar, regions, signature, trim

# Names and positions were auditioned on these specific source reels.
# The first column is the Sound section start, with small allowances for pickup transients.
TABLE = {
    "club": (3.6, "FX:Beam|Glitch:Scratch|Glitch:Vinyl|FX:Suction|FX:Cannon|FX:Flight|Glitch:Static|FX:Dub|Glitch:Buzz|FX:Flyby|FX:Whip|FX:Tear|FX:Brake|FX:Ignition|FX:Drain"),
    "skin": (3.4, "Perc:Dojo|Hat:Rattle|Snare:Stick|Perc:Djembe|Perc:Open Palm|Perc:Timbale|Perc:Cane|Perc:Skin|Snare:Snap|Clap:Hall|Perc:Bucket|Perc:Thunder|Perc:Giant|Perc:Bend|Snare:Click"),
    "calls": (2.4, "Vox:Hold Your Breath|Vox:Close Your Eyes|Vox:Kill The Lights|Vox:Feel That|Vox:Bring It Back|Vox:Pressure|Vox:Deeper|Vox:Cut It|Vox:Closer|Vox:Can You Hear It|Vox:No Signal|Vox:Into The Dark|Vox:Lock In|Vox:All The Way Up|Vox:Let Go|Vox:Move|Vox:Hey|Vox:Again"),
    "porcelain": (3.9, "Perc:Porcelain|Perc:Temple|Perc:Bamboo|Perc:Hide|Perc:Big Drum|Hat:Choke|Metal:Glass|Metal:Little Bell|FX:Water|Clap:Fan|Perc:Sticks|Synth:Strings|Metal:Gong|Perc:Whisk|Metal:Temple Bell"),
    "analog": (3.5, "Kick:Dust|Kick:Broken|Perc:Tune|Kick:Splash|Kick:Solid|Perc:Floor Tom|Perc:Skin|Perc:Laser Tom|Kick:Tank|Perc:Mallet|Kick:Crunch|Kick:Elastic|Kick:Crush|Kick:Knuckle|Kick:Gravel|Kick:Sub"),
    "drive": (3.9, "Kick:Serpent|Kick:Disturb|Kick:Granite|Kick:Obsidian|Kick:Carbon|Kick:Exhaust|Synth:Bark|Synth:Alarm|Synth:Pressure|Synth:Spit|Synth:Scream|Bass:Impact|Bass:Fog|Bass:Shift|Kick:Serpent"),
    "air": (3.3, "Hat:Tambourine|Hat:Splash|Hat:White|Hat:Ping|Hat:Lo Fi|Hat:Wide|Hat:Mute|Hat:Ring|Hat:Maracas|Hat:Maracas|Hat:Seed|Hat:Spark|Hat:Brushes|Hat:Brushes|Hat:Suck|Hat:Tiny"),
    "focus": (4.5, "Synth:Ivory|Synth:Felt|Synth:Prism|Synth:Marimba|Synth:Breath|Synth:Fire|Synth:Arc|Synth:Call|Synth:Electric|Synth:Chime|Synth:Ripple|Synth:Beam|Synth:Pad|Synth:Thunder|Synth:Whistle"),
    "kick": (0, [(0,"Kick:Anchor"),(10.9,"Kick:Sub Zero"),(22.9,"Kick:Impact"), (34.9,"Kick:Voltage")]),
    "clap": (10, "Clap:Snap|Clap:Vault|Snare:Sheet|Snare:Block|Snare:Block"),
    "punch": (3.1, "Kick:Relay|Kick:Shred|Kick:Crusher|Kick:Hard Edge|Kick:Knock|Kick:Rubber|Snare:Cut|Kick:Machine|Glitch:Crackle|Kick:Deep Room|Metal:Coin|Kick:Taiko|Kick:Relay"),
    "snare": (3.3, "Snare:Parade|Perc:Trap|Perc:Trap|FX:Hiss|Snare:Tunnel|Clap:Vise|Clap:Vise|Snare:Static|Snare:Static|Clap:Garage|Clap:Garage|Clap:Button|Clap:Button|Clap:Wave|FX:Spin"),
    "hand": (3.2, "Perc:Wood|Perc:Conga|Perc:Bongo|Perc:Cowbell|Hat:Jingle|Hat:Sand|Clap:Fingers|Clap:Fingers|Clap:Palm|Perc:Clay|Perc:Agogo|Perc:Cajon|Hat:Brush|Hat:Wicker"),
    "iron": (3.6, "Metal:Bolts|Metal:Gate|Metal:Spring|Metal:Weight|FX:Steam|Metal:Barrel|Metal:Ratchet|Metal:Grind|Metal:Piston|Metal:Brake|Metal:Switch|Metal:Shards|Metal:Trash|Metal:Rivets"),
    "cymbal": (0, [(0,"Hat:Pulse"), (9,"Hat:Sandstorm"),(16.6,"Hat:Open"),(24,"Hat:Ride"),(31,"Hat:Crash")]),
    "glitch": (3.5, "Glitch:Bits|Glitch:Chip|Glitch:Tape|Glitch:Arc|Glitch:Scatter|Glitch:Rise|Glitch:Data|Glitch:Spark|Glitch:Error|Glitch:Mute|Glitch:Crystal|Glitch:Form|Glitch:Servo|Glitch:Offline"),
    "bass": (4, "Bass:Under|Bass:Liquid|Bass:Wire|Bass:Reese|Bass:Plunk|Bass:Growl|Bass:Grain|Bass:Fret|Bass:Low End|Bass:Bounce|Bass:Mute|Bass:Glide|Bass:Formant|Bass:Sub Fall"),
    "rave": (4, "Synth:Ice|Synth:Brass|Synth:Sunrise|Synth:Warehouse|Synth:Hoover|Synth:Squeak|Synth:Pluck|Synth:Slap|Synth:Horn|Synth:Acid|Synth:Air|Synth:Gong|Synth:Scream|Synth:Bell"),
    "motion": (4.6, "FX:Silver|FX:Uplift|FX:Jet|FX:Dive|FX:Sub Drop|FX:Pressure|FX:Blast|FX:Laser|FX:Brake|FX:Shot|FX:Vacuum|FX:Wind"),
    "chrome": (4.3, "FX:Feedback|FX:Demolition|Metal:Strike|FX:Engine|FX:Reverse Motor|FX:Siren|Metal:Hammer|FX:Gravity|FX:Smash|FX:Siren|FX:Tear|FX:Debris|FX:Zap|FX:Alarm"),
}
# Choose edits for the sonic function of the source, never count aliases as new samples.
EDITS = {"Vox": (), "Kick": ("Drive","Down","Tight"), "Snare": ("Drive","Down"),
         "Clap": ("Down","Reverse"), "Hat": ("Down","Tight"),
         "Perc": ("Down",), "Glitch": ("Reverse",), "Metal": ("Down","Drive"),
         "Synth": ("Reverse","Tight"), "Bass": ("Drive","Tight"), "FX": ("Reverse",)}
GROOVES = {
    "steel": (156, "Piston|Cut Hat|Metal Tops|Stomp|Grind|Rush|Break Tops|Gallop|Bell|Slash|Roll|Furnace"),
    "glass": (128, "Foundation|Clap Tops|Toms|Bounce|Roll|Shaker|Broken|Offset|Build|Tribe|Ride|Peak"),
    "prism": (128, "First Light|Mirage|Lift|Rush|Signal|Answer|Helix|Strobe|Adrift|Bloom|Altitude|Pull|Echo|Chime|Pulse|Return|Bare|Landing"),
    "foundry": (156, "Floor|Flywheel|Lock|Vacuum|Press|Machine|Edge|Brake|Cry|Friction|Pile Driver|Acceleration|Howl|Torque|Fang|Wire|Bite|Redline|Chassis|Escape")
}
SKIP = {"glass":{7}, "steel":{5}, "prism":{5,7,13,15}, "foundry":{1,5,7,13,14,15,17}}
BPM_STYLES = {128:"Big Room",156:"Hard Techno"}


def read_reel(name):
    path = CACHE / "sound" / (name+".wav")
    x, sr = sf.read(path, dtype="float32")
    if sr != RATE or x.ndim != 2 or x.shape[1] != 2:
        raise ValueError("Expected a 48 kHz stereo Sound reel")
    return x


def label(name,time):
    spacing, groups = TABLE[name]
    if spacing:
        opts = groups.split("|")
        return opts[min(len(opts)-1,int((time+.075)/spacing))].split(":")
    return [g for t,g in groups if t<=time+.04][-1].split(":")


def split_reel(name,x):
    if name=="calls":
        for i in range(18):
            yield round(i*2.4*RATE), round((i+1)*2.4*RATE)
        return
    # Cut each distinct bass drum at its measured transient grid, never through the next hit.
    if name in ("kick","analog","punch","drive"):
        if name=="kick":
            for start in [.497,1.997,3.497,10.997,13.997,16.997,19.997,22.997,25.997,28.997,30.497,31.997,
                          34.997,36.497,37.997,39.497,40.997,42.497,43.997,45.497]:
                yield round(RATE*start),min(round(RATE*(start+1.495)), len(x))
            return
        if name=="punch":
            for i in range(104):
                if (i>=64 and i<88 and i!=72) or i==103: continue
                a = max(0, i*60/155-.003)
                b = min((i+(7 if i==72 else 1))*60/155-.004, len(x)/RATE)
                yield round(a*RATE), round(b*RATE)
            return
        if name=="analog":
            for i in range(128):
                if (8<=i<16 or 40<=i<56) and i%2: continue
                if 104<=i<112 and i%2: continue
                a = max(0, i*60/137-.003)
                b = min((i+(2 if 8<=i<16 or 40<=i<56 else 1))*60/137-.004, len(x)/RATE)
                if np.max(np.abs(x[round(a*RATE):round(b*RATE)]))>.11:
                    yield round(a*RATE), round(b*RATE)
            return
        if name=="drive":
            for i in range(15):
                base=i*240/61.5
                stride= (60/61.5)/2 if i in (0,1,5,14) else 60/61.5 if i==2 else 120/61.5 if i<10 else 240/61.5
                for j in range(round(240/61.5/stride)):
                    a=max(0,base+j*stride-.004)
                    b=min(len(x)/RATE,a+stride-.003)
                    if np.max(np.abs(x[round(a*RATE):round(b*RATE)]))>.13:
                        yield round(a*RATE), round(b*RATE)
            return
    gap = 90 if name in ("chrome","motion","glitch","bass","rave","focus","club") else 24
    for a,b in regions(x, gap):
        t = a/RATE
        if (name=="chrome" and t>60) or (name=="punch" and t>40) or (name=="snare" and 3.2<t<9.87):
            continue
        # Long closely spaced sequences on the kick and rave reels have no digital gap.
        if name=="rave" and t<39 and b>40*RATE:
            yield a, 40*RATE
            yield 40*RATE, b
        elif name=="bass" and t<19 and b>21*RATE:
            yield a, 20*RATE
            yield 20*RATE, b
        else:
            yield a,b


def get_style(name,category):
    if name in {"iron","chrome","punch","drive"}:
        return "Hard Techno"
    if name in {"motion","rave","hand","focus"}:
        return "Big Room"
    return "Both"


def hits():
    seen = defaultdict(list)
    by_group = Counter()
    for reel in TABLE:
        x = read_reel(reel)
        for a,b in split_reel(reel,x):
            if b<=a: continue
            kind, title = label(reel,a/RATE)
            if by_group[kind,title] >= 4:
                continue
            y = trim(x[a:b])
            if y is None: continue
            if len(y) < RATE*.024 or (kind=="Kick" and len(y)<RATE*.08): continue
            sig = signature(y)
            if kind!="Vox" and any(is_similar(s,sig) for s in seen[kind]):
                continue
            by_group[kind,title]+=1
            seen[kind].append(sig)
            tag = title if kind=="Vox" else f"{title} {by_group[kind,title]:02}"
            typ = "Voice" if kind=="Vox" else "FX" if kind=="FX" else "Phrase" if len(y)>RATE*1.05 and kind not in ("Kick","Snare") else "Hit"
            source = dict(category=kind, name=tag, style=get_style(reel,kind), pack=reel,
                          offset=round(a/RATE,4), type=typ, bpm=0, bars=0)
            yield source | dict(edit="Source"), y
            for mode in EDITS[kind]:
                if mode=="Tight" and len(y)<RATE*.23: continue
                if mode=="Reverse" and len(y)<RATE*.085: continue
                if mode=="Down" and len(y)>RATE*2.6: continue
                z = edition(y,mode)
                if z is None or is_similar(sig,signature(z),strict=True): continue
                yield source | dict(edit=mode), z


def loops():
    for reel,(bpm,titles) in GROOVES.items():
        x = read_reel(reel)
        step = 240*RATE/bpm
        for i, title in enumerate(titles.split("|")):
            if i in SKIP[reel]: continue
            bars = 2 if (i==11 and reel in {"glass","steel"}) else 4
            a = round(i*4*step)
            n = round(step*bars)
            if a+n>len(x): continue
            # Gentle zero-edge tapers, no content added. The 156 BPM loops need
            # rounding to a sample, so measure each length independently.
            y = edge_fade(x[a:a+n], .00025,.0038)
            y *= np.float32(gain(-1.75)/np.abs(y).max())
            category = "Drum Loop" if reel in {"glass","steel"} else "Mix Loop"
            yield dict(category=category, name=reel.title()+" · "+title, style=BPM_STYLES[bpm],
                       pack=reel, offset=round(a/RATE,4), type="Loop", bpm=bpm, bars=bars, edit="Source"), y


def build():
    kit = SITE/"kit"
    kit.mkdir(exist_ok=True)
    entries, fingerprints = [],set()
    def emit(stream):
        for item,x in stream:
            pcm = np.rint(x*32767).clip(-32767,32767).astype("<i2")
            dig = hashlib.sha256(pcm.tobytes()).hexdigest()
            if dig in fingerprints: continue
            fingerprints.add(dig)
            kind = item["category"].lower().replace(" ","-")
            uid = kind+"-"+dig[:10]
            path = kit/(uid+".wav")
            sf.write(path,pcm,RATE,subtype="PCM_16")
            entries.append(item | characteristics(x) | dict(id=uid, file="kit/"+path.name, wave=waveform(x,64),
                length=round(len(x)/RATE,4), frames=len(x), bytes=path.stat().st_size))
    emit(loops())
    emit(hits())
    # Interleave category and edit groups in the UI. Preserve stable IDs for favorites.
    dump(SITE/"samples.json", entries, True)
    print(Counter(e["category"] for e in entries))
    print(Counter(e["edit"] for e in entries))
    print(len(entries), "clips",round(sum(e["bytes"] for e in entries)/1048576,1),"MiB")
    return entries


def entry_zip_name(item):
    title = item["name"].replace(" · ", " ").replace(" ", "-")
    suffix = f'{item["bpm"]}bpm-{item["bars"]}bar' if item["bpm"] else item["edit"]
    name = f'{title}-{suffix}-{item["id"][-5:]}.wav'
    return f'Phasecrate/{item["category"]}/{name}'


def archive(entries):
    out = RENDERS / "Phasecrate-Kit-01.zip"
    out.parent.mkdir(exist_ok=True, parents=True)
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=3) as z:
        z.write(SITE/"samples.json", "Phasecrate/samples.json")
        for item in entries:
            z.write(SITE/item["file"], entry_zip_name(item))
        z.writestr("Phasecrate/README.txt", "Phasecrate 01\n48 kHz · stereo 16-bit PCM WAV\n"
                   "Original material from Sound. Edits are named individually. No user library audio included.\n"
                   "https://github.com/Yinita/phasecrate\n")
    print(out.name, out.stat().st_size)


if __name__=="__main__":
    archive(build())
