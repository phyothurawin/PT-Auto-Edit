import json, re, sys, statistics as st
from collections import Counter, defaultdict
from pathlib import Path

MAIN = ["p1_1_The_Deal_That_Fell_Apart_After_We_Already_Made_Commitments", "p2_Roy_Mind_Went_Blank_Reel_Copy_01",
        "p2_Roy_Week_2_Nov2_Edit", "p2_IMG_2082_Loyalty_Edit", "p3_Loop_Command_High_Edit",
        "p4_Reel_002_This_one_file_makes_Claude_Code_dramatically_easier", "p5_Terminal_is_your_control_room_High_Edit",
        "p6_5_Claude_Settings_High_Edit"]
section = sys.argv[1] if len(sys.argv) > 1 else "all"
D = {m: json.loads(Path(f"j/{m}.json").read_text(encoding="utf-8")) for m in MAIN}
base = lambda p: re.split(r"[\\/]", p)[-1] if p else None
is_sfx = lambda it: it["path"] and ("SFX" in it["path"] or "VIDEO EDITING Items" in it["path"])

if section in ("all", "sfx"):
    print("#### SFX files (count across 8 edits, median length, edits used in)")
    c, lens, used = Counter(), defaultdict(list), defaultdict(set)
    folders = Counter()
    for m, d in D.items():
        for t in d["tracks"]:
            if not t["track"].startswith("A"): continue
            for it in t["items"]:
                key = base(it["path"]) if is_sfx(it) else (f"[nested] {it['nested']}" if it["nested"] else None)
                if not key: continue
                c[key] += 1; lens[key].append(it["end"] - it["start"]); used[key].add(m[:2])
                if it["path"]: folders[str(Path(it["path"].replace("\\", "/")).parent)] += 1
    for k, n in c.most_common(60):
        print(f"{n:3}  {st.median(lens[k]):5.2f}s  {','.join(sorted(used[k]))}  {k[:90]}")
    print("folders:", folders.most_common(8))

if section in ("all", "align"):
    print("\n#### What each SFX lands on (start within 0.1 s of a video item start on a track)")
    for m, d in D.items():
        vstarts = [(it["start"], t["track"], it["nested"] or base(it["path"]) or it["name"]) for t in d["tracks"] if t["track"].startswith("V") for it in t["items"]]
        rows = []
        for t in d["tracks"]:
            if not t["track"].startswith("A"): continue
            for it in t["items"]:
                if not (is_sfx(it) or it["nested"]): continue
                s = it["start"]
                near = sorted(vstarts, key=lambda v: abs(v[0] - s))[:1]
                v = near[0] if near else None
                hit = v and abs(v[0] - s) <= 0.1
                rows.append((s, base(it["path"]) or it["nested"], f"{v[1]} {v[2][:40]} ({v[0]-s:+.2f})" if hit else "-"))
        rows.sort()
        on = sum(1 for r in rows if r[2] != "-")
        print(f"\n{m}: {on}/{len(rows)} SFX start with a visual item")
        for r in rows[:45]:
            print(f"  {r[0]:6.2f} {r[1][:45]:45} -> {r[2]}")

if section in ("all", "zoom"):
    print("\n#### Scale / position / rotation keyframes")
    for m, d in D.items():
        print(f"\n{m}")
        for t in d["tracks"]:
            for it in t["items"]:
                label = it["nested"] or base(it["path"]) or it["name"]
                for fx in it["fx"]:
                    for pn, pv in fx["params"].items():
                        if isinstance(pv, dict) and "keys" in pv and pn in ("Scale", "Scale Height", "Rotation", "Position", "Opacity", "Blurriness", "Blur Length"):
                            ks = pv["keys"]
                            off = ks[0]["t"]
                            seq = " -> ".join(f"{k['v']}@{k['t']-off:.2f}" + (f"(in{k['ease'][3]:.2f}/out{k['ease'][5]:.2f})" if len(k['ease']) >= 6 else "") for k in ks[:5])
                            print(f"  {t['track']} {it['start']:6.2f} {label[:38]:38} {fx['match'][3:][:18]:18} {pn}: {seq}")

if section in ("all", "fx"):
    print("\n#### Effects used per track kind")
    cnt = Counter()
    vals = defaultdict(Counter)
    for m, d in D.items():
        for t in d["tracks"]:
            for it in t["items"]:
                for fx in it["fx"]:
                    if fx["match"] in ("AE.ADBE Motion", "AE.ADBE Opacity") or fx["match"].startswith("Audio"): continue
                    cnt[(fx["match"], fx["name"])] += 1
                    if fx["match"] in ("AE.ADBE Lumetri", "AE.ADBE Gaussian Blur 2", "AE.ADBE Drop Shadow", "AE.ADBE AEMask2", "AE.ADBE Tint", "PR.ADBE Lens Distortion", "AE.ADBE Ramp"):
                        for pn, pv in fx["params"].items():
                            if isinstance(pv, str) and len(pv) < 40:
                                vals[fx["match"]][f"{pn}={pv}"] += 1
    for (mn, dn), n in cnt.most_common(40):
        print(f"{n:4} {mn} ({dn})")
    for mn, cv in vals.items():
        print(f"\n{mn} common static values:")
        print("   " + " | ".join(f"{k} x{n}" for k, n in cv.most_common(45)))

if section in ("all", "text"):
    print("\n#### Text layers: strings and fonts")
    fonts = Counter()
    for m, d in D.items():
        for t in d["tracks"]:
            for it in t["items"]:
                for fx in it["fx"]:
                    if fx["match"] != "AE.ADBE Text": continue
                    for pn, pv in fx["params"].items():
                        if isinstance(pv, dict) and "text" in pv:
                            ss = pv["text"]
                            f = [s for s in ss if re.search(r"(Bold|Black|Regular|Medium|Light|Semi|Italic|-[A-Z][a-z]+$|MT$|Pro)", s) and " " not in s]
                            for x in f: fonts[x] += 1
                            words = [s for s in ss if s not in f and len(s) > 2]
                            print(f"  {m[:3]} {t['track']} {it['start']:6.2f} fonts={f[:3]} text={words[:4]}")
    print("FONTS:", fonts.most_common(30))

if section in ("all", "layers"):
    print("\n#### Track layout (what kind of media sits on each track)")
    for m, d in D.items():
        print(f"\n{m}")
        for t in d["tracks"]:
            kinds = Counter()
            for it in t["items"]:
                p = it["path"] or ""
                k = ("nested:" + it["nested"][:28]) if it["nested"] else ("sfx" if is_sfx(it) else (Path(p.replace("\\", "/")).suffix.lower() or it["name"] or "?"))
                kinds[k] += 1
            print(f"  {t['track']:4} {len(t['items']):3} items: " + ", ".join(f"{k} x{n}" for k, n in kinds.most_common(6)))
