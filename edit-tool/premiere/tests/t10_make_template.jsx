// Make "AutoEdit Template 9x16": a copy of his Roy_Mind Copy 01 with only the full-length grade + edge-blur layers.
var src = AE.findSequence("Roy_Mind_Went_Blank_Reel Copy 01");
if (AE.findSequence("AutoEdit Template 9x16")) return "template exists";
src.clone();
var t = null;
for (var i = 0; i < app.project.sequences.numSequences; i++) {
  var s = app.project.sequences[i];
  if (s.name !== src.name && s.name.indexOf(src.name) === 0) t = s;
}
if (!t) return "clone not found";
t.name = "AutoEdit Template 9x16";
var removed = 0, kept = [];
function sweep(tracks, kind) {
  for (var v = 0; v < tracks.numTracks; v++) {
    var tr = tracks[v];
    for (var c = tr.clips.numItems - 1; c >= 0; c--) {
      var it = tr.clips[c];
      var full = it.start.seconds < 0.05 && it.end.seconds > 40;
      var isAdj = false; try { isAdj = it.projectItem && it.projectItem.isAdjustmentLayer(); } catch (e) {}
      if (kind === "V" && isAdj && full) { kept.push("V" + (v + 1) + " " + it.name); continue; }
      it.remove(false, false); removed++;
    }
  }
}
sweep(t.videoTracks, "V"); sweep(t.audioTracks, "A");
var frames = AE.exportFrames(t, [12.0], "C:/Users/TUFA15~1/AppData/Local/Temp/claude/f71a32748b9147d9/6be3f156-91e0-4319-8fd8-1270560a60fb/scratchpad/frames", "t10_");
return { name: t.name, removed: removed, kept: kept };
