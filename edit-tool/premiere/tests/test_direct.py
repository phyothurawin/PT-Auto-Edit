import json, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import direct  # noqa: E402

T = direct.TPS


def w(text, s, e):
    return {"text": text, "s": s, "e": e}


def test_pauses_longer_than_gap_are_cut_with_padding():
    words = [w("a", 1.0, 1.4), w("b", 1.5, 1.9), w("c", 3.0, 3.5)]
    segs = direct.segments(words)
    assert segs == [{"in": 0.9, "out": 2.02}, {"in": 2.9, "out": 3.62}]


def test_timeline_maps_source_times_and_snaps_gaps_forward():
    tl = direct.Timeline([{"in": 0.9, "out": 2.02}, {"in": 2.9, "out": 3.62}])
    assert abs(tl.length - (1.12 + 0.72)) < 1e-9
    assert abs(tl.at(1.0) - 0.1) < 1e-9
    assert abs(tl.at(2.5) - 1.12) < 1e-9          # inside the cut gap -> start of next segment
    assert abs(tl.at(3.0) - (1.12 + 0.1)) < 1e-9


def test_director_end_to_end(tmp_path):
    words = {"words": [{"text": t, "start": int(s * T), "end": int(e * T)} for t, s, e in
                       [("Trust", 0.5, 0.9), ("is", 1.0, 1.2), ("rare.", 1.3, 1.8), ("First,", 3.0, 3.4), ("act.", 3.5, 3.9)]]}
    (tmp_path / "w.json").write_text(json.dumps(words))
    creative = {"name": "t", "source": "x.mov", "hook": {"until_word": "rare", "texts": {"T": "TRUST"}},
                "cards": [{"word": "First", "texts": {"Text 1": "FIRST"}, "dur": 0.5}], "punch": [{"word": "act"}]}
    (tmp_path / "c.json").write_text(json.dumps(creative))
    out = tmp_path / "o"
    subprocess.run([sys.executable, str(HERE.parent / "direct.py"), str(tmp_path / "w.json"), str(tmp_path / "c.json"), str(out)], check=True)
    plan = json.loads((out / "plan.json").read_text())
    kinds = [z["kind"] for z in plan["zooms"]]
    assert kinds[0] == "intro" and "section" in kinds
    assert [t["kind"] for t in plan["titles"]] == ["hook", "card"]
    srt = (out / "captions.srt").read_text()
    assert "TRUST" not in srt          # hidden under the hook title
    assert "FIRST" not in srt          # hidden under the card
