"""Dump a decompressed .prproj: sequences, tracks, clips, effects with keyframes. Read-only.
Usage: python prparse.py p6.xml [sequence-name-substring] > out.txt
"""
import sys, re, xml.etree.ElementTree as ET
from collections import defaultdict

TPS = 254016000000
root = ET.parse(sys.argv[1]).getroot()
want = sys.argv[2].lower() if len(sys.argv) > 2 else None
by_id, by_uid = {}, {}
for el in root:
    if "ObjectID" in el.attrib: by_id[el.attrib["ObjectID"]] = el
    if "ObjectUID" in el.attrib: by_uid[el.attrib["ObjectUID"]] = el


def deref(el):
    if el is None: return None
    if "ObjectRef" in el.attrib: return by_id.get(el.attrib["ObjectRef"])
    if "ObjectURef" in el.attrib: return by_uid.get(el.attrib["ObjectURef"])
    return el


def first(el, path):
    return deref(el.find(path)) if el is not None else None


def txt(el, path, default=None):
    f = el.find(path) if el is not None else None
    return f.text if f is not None and f.text is not None else default


def sec(t): return int(t) / TPS


def media_of(subclip):
    clip = first(subclip, "Clip")
    src = first(clip, "Clip/Source")
    media = first(src, "MediaSource/Media")
    path = txt(media, "FilePath") or txt(media, "ActualMediaFilePath")
    inpt = txt(clip, "Clip/InPoint")
    return path, (sec(inpt) if inpt else 0.0), clip


def params(filt):
    out = []
    for p in filt.findall("Component/Params/Param"):
        pe = deref(p)
        if pe is None: continue
        name = txt(pe, "Name", "?")
        kf = txt(pe, "Keyframes")
        cur = txt(pe, "CurrentValue")
        start = txt(pe, "StartKeyframe")
        varying = txt(pe, "IsTimeVarying") == "true"
        out.append((name, varying, kf, cur, start))
    return out


def short_val(start):
    if not start: return ""
    parts = start.split(",")
    return parts[1] if len(parts) > 1 else start


def kf_list(kf, item_start):
    res = []
    for k in kf.split(";"):
        f = k.split(",")
        if len(f) < 2 or not f[0].lstrip("-").isdigit(): continue
        res.append(f"{sec(f[0]):.3f}s={f[1]}" + (f"[{','.join(f[2:8])}]" if len(f) > 2 else ""))
    return res


def effects(item):
    chain = first(item, "ClipTrackItem/ComponentOwner/Components")
    out = []
    if chain is None: return out
    for c in chain.findall("ComponentChain/Components/Component"):
        f = deref(c)
        if f is None: continue
        mn = txt(f, "MatchName", f.tag)
        dn = txt(f, "Component/DisplayName", "")
        ps = params(f)
        out.append((mn, dn, ps, f))
    return out


seqs = [e for e in root if e.tag == "Sequence"]
for s in seqs:
    name = txt(s, "Name") or txt(s, "Node/Properties/Name") or "?"
    # sequence name lives on the project item; fall back to searching
    out_path = re.search(r'"OutPath":"([^"]*)"', ET.tostring(s, encoding="unicode")[:20000] or "")
    label = out_path.group(1) if out_path else name
    if want and want not in label.lower() and want not in name.lower(): continue
    print(f"\n######## SEQUENCE {name}  (export: {label})")
    for tg in s.findall("TrackGroups/TrackGroup"):
        g = first(tg, "Second")
        if g is None: continue
        kind = g.tag
        for i, tr in enumerate(g.findall("TrackGroup/Tracks/Track")):
            t = deref(tr)
            if t is None: continue
            items = t.findall("ClipTrack/ClipItems/TrackItems/TrackItem")
            if not items: continue
            print(f"\n== {kind} track {i+1} ({t.tag}), {len(items)} items")
            for it in items:
                ie = deref(it)
                if ie is None: continue
                st = sec(txt(ie, "ClipTrackItem/TrackItem/Start", "0"))
                en = sec(txt(ie, "ClipTrackItem/TrackItem/End", "0"))
                sub = first(ie, "ClipTrackItem/SubClip")
                sname = txt(sub, "Name", "")
                path, inpt, clip = media_of(sub) if sub is not None else (None, 0, None)
                spd = txt(ie, "ClipTrackItem/PlaybackSpeed") or ""
                print(f"  [{st:7.3f}-{en:7.3f}] {sname!r} in={inpt:.2f} {('speed='+spd) if spd else ''} <- {path}")
                for mn, dn, ps, f in effects(ie):
                    keyed = [(n, kf) for n, v, kf, c, s0 in ps if v and kf]
                    static = [(n, short_val(s0) or c) for n, v, kf, c, s0 in ps if not v and (s0 or c)]
                    line = f"      fx {mn} ({dn})"
                    if mn in ("AE.ADBE Motion", "AE.ADBE Opacity") and not keyed:
                        sv = {n: v for n, v in static}
                        if mn == "AE.ADBE Motion" and sv.get("Scale") in (None, "100.") and sv.get("Position") in (None, "0.5:0.5"):
                            continue
                        if mn == "AE.ADBE Opacity" and sv.get("Opacity") in (None, "100."):
                            continue
                    print(line)
                    for n, kf in keyed:
                        print(f"         KEY {n}: " + " | ".join(kf_list(kf, st)))
                    for n, v in static:
                        if v and len(v) < 90 and n not in ("", "?"):
                            print(f"         {n} = {v}")
