"""Aggregate editing facts from decompressed .prproj files. Read-only.
python agg.py <out_dir> p1.xml:"seq substr" p2.xml:"seq substr" ...
Writes <out_dir>/<tag>.json (raw facts) and prints a compact summary.
"""
import base64, json, re, sys, statistics as st, xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path

TPS = 254016000000
out_dir = Path(sys.argv[1])


class Proj:
    def __init__(self, f):
        self.root = ET.parse(f).getroot()
        self.by_id, self.by_uid = {}, {}
        for el in self.root:
            if "ObjectID" in el.attrib: self.by_id[el.attrib["ObjectID"]] = el
            if "ObjectUID" in el.attrib: self.by_uid[el.attrib["ObjectUID"]] = el
        self.seq_name = {}
        for el in self.root:  # names of sequences come from their project items
            if el.tag == "Sequence":
                self.seq_name[el.attrib["ObjectUID"]] = el.findtext("Name") or el.findtext("Node/Properties/Name") or "?"

    def deref(self, el):
        if el is None: return None
        if "ObjectRef" in el.attrib: return self.by_id.get(el.attrib["ObjectRef"])
        if "ObjectURef" in el.attrib: return self.by_uid.get(el.attrib["ObjectURef"])
        return el

    def first(self, el, path):
        return self.deref(el.find(path)) if el is not None else None


def sec(t): return int(t) / TPS


def text_strings(b64):
    try:
        raw = base64.b64decode(b64)
    except Exception:
        return []
    return [s.decode("utf-8", "ignore") for s in re.findall(rb"[\x20-\x7e\xc2-\xf4][\x20-\x7e\x80-\xbf]{2,}", raw)]


def kf(kfs):
    res = []
    for k in (kfs or "").split(";"):
        f = k.split(",")
        if len(f) < 2 or not f[0].lstrip("-").isdigit(): continue
        res.append({"t": sec(f[0]), "v": f[1], "ease": [float(x) for x in f[2:8] if re.match(r"^-?[\d.e+-]+$", x)]})
    return res


def item_facts(P, ie):
    sub = P.first(ie, "ClipTrackItem/SubClip")
    clip = P.first(sub, "Clip")
    src = P.first(clip, "Clip/Source")
    media = P.first(src, "MediaSource/Media")
    path = (media.findtext("FilePath") or media.findtext("ActualMediaFilePath")) if media is not None else None
    nested = None
    if src is not None and src.tag.endswith("SequenceSource"):
        sq = P.first(src, "SequenceSource/Sequence")
        if sq is not None: nested = P.seq_name.get(sq.attrib.get("ObjectUID"))
    inpt = clip.findtext("Clip/InPoint") if clip is not None else None
    fx = []
    chain = P.first(ie, "ClipTrackItem/ComponentOwner/Components")
    if chain is not None:
        for c in chain.findall("ComponentChain/Components/Component"):
            f = P.deref(c)
            if f is None: continue
            mn = f.findtext("MatchName") or f.tag
            dn = f.findtext("Component/DisplayName") or ""
            ps = {}
            for p in f.findall("Component/Params/Param"):
                pe = P.deref(p)
                if pe is None: continue
                n = pe.findtext("Name") or "?"
                if pe.findtext("IsTimeVarying") == "true" and pe.findtext("Keyframes"):
                    ps[n] = {"keys": kf(pe.findtext("Keyframes"))}
                elif pe.find("StartKeyframeValue") is not None and pe.find("StartKeyframeValue").get("Encoding") == "base64":
                    ps[n] = {"text": text_strings(pe.findtext("StartKeyframeValue") or "")}
                else:
                    s0 = pe.findtext("StartKeyframe") or pe.findtext("CurrentValue")
                    if s0 is not None:
                        v = s0.split(",")[1] if "," in s0 else s0
                        ps[n] = v
            fx.append({"match": mn, "name": dn, "params": ps})
    return {
        "name": (sub.findtext("Name") if sub is not None else None),
        "path": path, "nested": nested,
        "in": sec(inpt) if inpt else 0.0,
        "start": sec(ie.findtext("ClipTrackItem/TrackItem/Start") or 0),
        "end": sec(ie.findtext("ClipTrackItem/TrackItem/End") or 0),
        "fx": fx,
    }


def sequence_facts(P, s):
    tracks = []
    for tg in s.findall("TrackGroups/TrackGroup"):
        g = P.first(tg, "Second")
        if g is None: continue
        kind = "V" if "Video" in g.tag else "A" if "Audio" in g.tag else g.tag
        for i, tr in enumerate(g.findall("TrackGroup/Tracks/Track")):
            t = P.deref(tr)
            if t is None: continue
            items = []
            for it in t.findall("ClipTrack/ClipItems/TrackItems/TrackItem"):
                ie = P.deref(it)
                if ie is None or "Transition" in ie.tag: continue
                items.append(item_facts(P, ie))
            if items: tracks.append({"track": f"{kind}{i+1}", "items": items})
    return tracks


summary = {}
seen_tags = set()
for arg in sys.argv[2:]:
    f, _, want = arg.partition(":")
    P = Proj(f)
    for s in [e for e in P.root if e.tag == "Sequence"]:
        nm = P.seq_name[s.attrib["ObjectUID"]]
        if want.lower() not in nm.lower(): continue
        facts = sequence_facts(P, s)
        if not facts: continue
        tag = re.sub(r"[^\w]+", "_", f"{Path(f).stem}_{nm}")[:80]
        k = 2
        while (out_dir / f"{tag}.json").exists() and tag in seen_tags:
            tag = f"{tag}_{k}"; k += 1
        seen_tags.add(tag)
        (out_dir / f"{tag}.json").write_text(json.dumps({"project": f, "sequence": nm, "tracks": facts}, indent=1), encoding="utf-8")
        n_items = sum(len(t["items"]) for t in facts)
        print(f"{tag}: {len(facts)} tracks, {n_items} items, length {max(i['end'] for t in facts for i in t['items']):.1f}s")
