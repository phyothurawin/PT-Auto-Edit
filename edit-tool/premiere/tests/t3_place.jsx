// Test 3: place presets, a raw SFX file and a MOGRT on the test sequence. Then save the project under a new name.
var p = app.project;
var seq = AE.findSequence("AutoEdit Test 01");
p.openSequence(seq.sequenceID);
var res = {};
function place(track, name, t) {
  var it = AE.findItem(name);
  if (!it) return "missing " + name;
  try { track.overwriteClip(it, AE.time(t)); return "ok"; } catch (e) { return "err " + e; }
}
res.zoom = place(seq.videoTracks[1], "CamMove - Fast Zoom Out", 0);
res.burn = place(seq.videoTracks[2], "Film Burn", 3);
res.click = place(seq.audioTracks[1], "camera click", 1);
// raw SFX file
var sfx = "D:\\VIDEO EDITING Items\\SFX\\1. COLLECT\\select\\mouse_left_click_1.wav";
var bin = AE.findItem("AutoEdit Test");
p.importFiles([sfx], true, bin, false);
res.sfx = place(seq.audioTracks[2], "mouse_left_click_1.wav", 2);
// MOGRT
var mg = "D:\\VIDEO EDITING Items\\Readymade Projects\\After Effect\\ultimate-animated-caption-pack-free-sample-_default-title_79b73facb11d0b93\\@ELEVENERCENT FREE VIRAL Caption Animations Sample\\@ELEVENERCENT VIRAL Caption Animations Pack\\EP Animated Title Template 12 (Blue).mogrt";
try {
  var ti = seq.importMGT(mg, AE.ticks(4), 3, 3);
  res.mogrt = ti ? ti.name : "null";
  var comp = ti ? ti.getMGTComponent() : null;
  res.mogrtParams = [];
  if (comp) for (var i = 0; i < comp.properties.numItems; i++) res.mogrtParams.push(comp.properties[i].displayName);
} catch (e) { res.mogrt = "err " + e; }
// summary of tracks
res.layout = [];
for (var v = 0; v < seq.videoTracks.numTracks; v++) {
  var tr = seq.videoTracks[v];
  for (var c = 0; c < tr.clips.numItems; c++) res.layout.push("V" + (v + 1) + " " + tr.clips[c].name + " " + tr.clips[c].start.seconds.toFixed(2) + "-" + tr.clips[c].end.seconds.toFixed(2));
}
for (var a = 0; a < seq.audioTracks.numTracks; a++) {
  var at = seq.audioTracks[a];
  for (var d = 0; d < at.clips.numItems; d++) res.layout.push("A" + (a + 1) + " " + at.clips[d].name + " " + at.clips[d].start.seconds.toFixed(2) + "-" + at.clips[d].end.seconds.toFixed(2));
}
return res;
