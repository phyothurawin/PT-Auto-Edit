// Import his Roy_Mind_Went_Blank_Reel Copy 01 (full-length Lumetri + edge-blur adjustment layers) and look at frames.
var p = app.project;
if (!AE.findSequence("Roy_Mind_Went_Blank_Reel Copy 01"))
  p.importSequences("D:/MY WORK/Tools/edit-tool/premiere/kit_src/roy_nov_week2.prproj", ["a4fc3b55-c904-4b34-8fb1-76925a15643b"]);
var s = AE.findSequence("Roy_Mind_Went_Blank_Reel Copy 01");
var info = [];
for (var v = 0; v < s.videoTracks.numTracks; v++) {
  var tr = s.videoTracks[v];
  for (var c = 0; c < tr.clips.numItems; c++) {
    var it = tr.clips[c], fx = [];
    for (var k = 0; k < it.components.numItems; k++) fx.push(it.components[k].displayName);
    info.push("V" + (v + 1) + " " + it.name + " " + it.start.seconds.toFixed(2) + "-" + it.end.seconds.toFixed(2) + " [" + fx.join(", ") + "]");
  }
}
var frames = AE.exportFrames(s, [12.0, 25.0], "C:/Users/TUFA15~1/AppData/Local/Temp/claude/f71a32748b9147d9/6be3f156-91e0-4319-8fd8-1270560a60fb/scratchpad/frames", "t9_");
return { size: s.frameSizeHorizontal + "x" + s.frameSizeVertical, layers: info };
