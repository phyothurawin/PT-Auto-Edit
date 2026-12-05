// Template from E1 ("1. The Deal That Fell Apart..."): keep only the full-length look adjustment layer(s).
var p = app.project;
var NAME = "1. The Deal That Fell Apart After We Already Made Commitments";
var src = null;
for (var i = 0; i < p.sequences.numSequences; i++) if (p.sequences[i].name === NAME) src = p.sequences[i];
if (!src) {
  p.importSequences("D:/MY WORK/Tools/edit-tool/premiere/kit_src/roy_week4.prproj", ["8590ea1e-29e6-402b-8d78-247dc6dba31f"]);
  for (var j = 0; j < p.sequences.numSequences; j++) if (p.sequences[j].name === NAME) src = p.sequences[j];
}
if (!src) return "import failed";
var before = {}; for (var k = 0; k < p.sequences.numSequences; k++) before[p.sequences[k].sequenceID] = 1;
src.clone();
var t = null;
for (var m = 0; m < p.sequences.numSequences; m++) if (!before[p.sequences[m].sequenceID]) t = p.sequences[m];
t.name = "AutoEdit Look E1";
var kept = [], removed = 0;
for (var v = 0; v < t.videoTracks.numTracks; v++) {
  var tr = t.videoTracks[v];
  for (var c = tr.clips.numItems - 1; c >= 0; c--) {
    var it = tr.clips[c];
    var isAdj = false; try { isAdj = it.projectItem && it.projectItem.isAdjustmentLayer(); } catch (e) {}
    if (isAdj && it.start.seconds < 0.05 && it.end.seconds > 30) {
      var fx = []; for (var q = 0; q < it.components.numItems; q++) fx.push(it.components[q].displayName);
      kept.push("V" + (v + 1) + " [" + fx.join(", ") + "]"); continue;
    }
    it.remove(false, false); removed++;
  }
}
for (var a = 0; a < t.audioTracks.numTracks; a++) for (var d = t.audioTracks[a].clips.numItems - 1; d >= 0; d--) { t.audioTracks[a].clips[d].remove(false, false); removed++; }
AE.exportFrames(t, [5.0, 20.0], "C:/Users/TUFA15~1/AppData/Local/Temp/claude/f71a32748b9147d9/6be3f156-91e0-4319-8fd8-1270560a60fb/scratchpad/frames", "t11_");
return { name: t.name, kept: kept, removed: removed, size: t.frameSizeHorizontal + "x" + t.frameSizeVertical };
