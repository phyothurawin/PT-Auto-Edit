// Test 6: new sequence; adjustment layer on V2 with Transform; bake his E1 zoom-out 193 -> 100 over 3.32 s
// (out influence 0.02, in influence 1.0). Export frames to check.
var p = app.project;
var bin = AE.findItem("AutoEdit Test");
var clip = AE.findItem("IMG_2082.MOV");
var seq = AE.findSequence("AutoEdit Test 02") || p.createNewSequenceFromClips("AutoEdit Test 02", [clip], bin);
p.openSequence(seq.sequenceID);
var adj = AE.findItem("Adjustment Layer");
if (!seq.videoTracks[1].clips.numItems) seq.videoTracks[1].overwriteClip(adj, AE.time(0));
var a = seq.videoTracks[1].clips[0];
a.end = AE.time(3.4);
var tf = AE.component(a, "Transform");
if (!tf) { var r = AE.addVideoEffect(seq, 1, 0, "Transform"); a = r.clip; tf = r.comp; }
var res = { comp: tf ? tf.displayName : null, params: [] };
for (var i = 0; i < tf.properties.numItems; i++) res.params.push(tf.properties[i].displayName);
var fps = 1 / seq.getSettings().videoFrameRate.seconds;
var uni = AE.param(tf, "Uniform Scale"); if (uni) uni.setValue(true, true);
var useComp = AE.param(tf, "Use Compositions Shutter Angle"); if (useComp) useComp.setValue(false, true);
var sh = AE.param(tf, "Shutter Angle"); if (sh) sh.setValue(180, true);
res.keys = AE.bake(a, AE.param(tf, "Scale Height"), 0, 3.32, 193, 100, 0.02, 1.0, fps);
res.fps = fps; res.adjIn = a.inPoint.seconds;
// frames
app.enableQE();
var qs = qe.project.getActiveSequence();
var outDir = "C:\\Users\\TUFA15~1\\AppData\\Local\\Temp\\claude\\f71a32748b9147d9\\6be3f156-91e0-4319-8fd8-1270560a60fb\\scratchpad\\frames\\";
var times = [0, 0.1, 0.25, 0.5, 1.0, 2.0, 3.3];
for (var k = 0; k < times.length; k++) {
  qs.exportFramePNG(AE.time(times[k]).getFormatted(seq.getSettings().videoFrameRate, seq.getSettings().videoDisplayFormat), outDir + "t6_" + k);
}
return res;
