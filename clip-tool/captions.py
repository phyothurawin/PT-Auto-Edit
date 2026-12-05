"""Clip captions drawn from immutable source-word times and editable display text."""
import hashlib
import re
from pathlib import Path
from shutil import copyfile
from PIL import ImageFont

DEFAULT = dict(enabled=False, group=4, font="Arial", x=50, y=74, scale=100,
               blend="normal", caps=False)
BUILTINS = ("Arial", "Georgia", "Verdana", "Courier New")


def style(p, c):
    return {**DEFAULT, **(p.get("caption_default") or {}),
            **p["decisions"].get(c, {}).get("caption", {})}


def imported(directory):
    return {p.stem:p for p in directory.glob("*") if p.suffix.lower() in (".ttf",".otf")}


def family(path):
    return ImageFont.truetype(str(path), 18).getname()[0].replace(",", " ")


def import_font(source, directory):
    source = Path(source)
    if source.suffix.lower() not in (".ttf", ".otf"): raise ValueError("Choose a TTF or OTF font.")
    family(source)
    directory.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha256(source.read_bytes()).hexdigest()
    target = directory / (key + source.suffix.lower())
    if not target.exists(): copyfile(source, target)
    return key


def validate(s, directory):
    if s.get("font") not in (*BUILTINS, *imported(directory)): raise ValueError("Choose an available font.")
    if s.get("group") not in (1,4) or s.get("blend") not in ("normal","difference"):
        raise ValueError("Invalid caption mode.")
    for key,lo,hi in (("x",0,100),("y",0,100),("scale",25,250)):
        if not lo <= float(s[key]) <= hi: raise ValueError("Caption position or scale outside range.")
    return {k:s[k] for k in DEFAULT}


def groups(words, ranges, settings, edits, windows=()):
    """Return source and playback times. Chunk within each retained segment and speech run."""
    result = []
    elapsed = 0
    from bisect import bisect_left
    hidden = {}
    for a,b,ids in windows:
        for i in ids: hidden.setdefault(i,[]).append((a,b))
    mids = [(s+e)/2 for _,s,e in words]
    for start,end in ranges:
        run = []
        def flush():
            while run:
                count = 1 if settings["group"]==1 else (3 if len(run) in (5,6,9) else 4)
                chunk = run[:count]
                del run[:count]
                left,right = max(start,chunk[0][1]),min(end,chunk[-1][2])
                if right <= left: continue
                text = " ".join(w for w,_,_ in chunk)
                result.append([left,right,elapsed+left-start,elapsed+right-start,
                               text.upper() if settings["caps"] else text])
        for i in range(bisect_left(mids,start),bisect_left(mids,end)):
            word,s,e = words[i]
            if run and s-run[-1][2]>.5: flush()
            text = edits.get(str(i),word)
            if i not in hidden:
                run.append((text,s,e))
                continue
            flush()
            left, right = max(start,s), min(end,e)
            for a,b in sorted(hidden[i]):
                a,b = a - elapsed + start, b - elapsed + start
                if b <= left or a >= right: continue
                if a-left > .001: run.append((text,left,a)); flush()
                left = max(left,b)
            if right-left > .001: run.append((text,left,right)); flush()
        flush()
        elapsed += end-start
    return result


def stamp(t):
    n = round(100*t)
    return f"{n//360000}:{n//6000%60:02}:{n//100%60:02}.{n%100:02}"


def render_filter(work, rows, settings, size, font_dir):
    """Inputs use gbrp for channel-wise Difference; black preserves every background pixel."""
    width,height = size
    font = settings["font"]
    if font not in BUILTINS:
        file = imported(font_dir)[font]
        copyfile(file, work / file.name)
        font = family(file)
    fs = max(8, round(width*.065*settings["scale"]/100))
    x,y = round(width*settings["x"]/100), round(height*settings["y"]/100)
    diff = settings["blend"]=="difference"
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
ScaledBorderAndShadow: yes
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{font},{fs},&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,{0 if diff else max(1,fs*.045):g},0,5,0,0,0,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = []
    for _,_,s,e,text in rows:
        text = re.sub(r"[\r\n]+"," ",text).translate(str.maketrans({"\\":"＼","{":"｛","}":"｝"}))
        lines.append(f"Dialogue: 0,{stamp(s)},{stamp(e)},Default,,0,0,0,,{{\\pos({x},{y})}}{text}")
    (work/"captions.ass").write_text(header+"\n".join(lines)+"\n",encoding="utf-8")
    draw = "ass=filename=captions.ass:fontsdir=."
    if not diff: return f";[v]{draw}[captioned]"
    return f";[v]format=gbrp,split[base][canvas];[canvas]lutrgb=r=0:g=0:b=0,{draw},format=gbrp[ink];[base][ink]blend=all_mode=difference,format=yuv420p[captioned]"
