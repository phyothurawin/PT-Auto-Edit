// Try: stretch the landscape adjustment layer with its Motion so it covers the vertical frame.
var seq = AE.findSequence("AutoEdit Test 02");
app.project.openSequence(seq.sequenceID);
var a = seq.videoTracks[1].clips[0];
var mo = AE.component(a, "Motion");
AE.param(mo, "Uniform Scale").setValue(false, true);
AE.param(mo, "Scale").setValue(177.78, true);
AE.param(mo, "Scale Width").setValue(56.25, true);
return AE.exportFrames(seq, [0, 0.25, 1.0, 3.3], "C:/Users/TUFA15~1/AppData/Local/Temp/claude/f71a32748b9147d9/6be3f156-91e0-4319-8fd8-1270560a60fb/scratchpad/frames", "t8_");
