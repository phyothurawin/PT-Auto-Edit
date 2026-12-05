// Test 4: set MOGRT text, then export still frames for a visual check.
var seq = AE.findSequence("AutoEdit Test 01");
app.project.openSequence(seq.sequenceID);
var res = {};
var v3 = seq.videoTracks[2];
var mg = null;
for (var i = 0; i < v3.clips.numItems; i++) if (v3.clips[i].name.indexOf("EP Animated") === 0) mg = v3.clips[i];
var comp = mg.getMGTComponent();
var t1 = comp.properties.getParamForDisplayName("Text 1");
res.before = String(t1.getValue()).slice(0, 300);
var v = t1.getValue();
try {
  var o = eval("(" + v + ")");
  if (o && o.textEditValue !== undefined) { o.textEditValue = "LOYALTY"; t1.setValue(AE.json(o), true); res.mode = "json"; }
  else { t1.setValue("LOYALTY", true); res.mode = "plain"; }
} catch (e) { t1.setValue("LOYALTY", true); res.mode = "plain-catch " + e; }
res.after = String(t1.getValue()).slice(0, 120);
// frames
app.enableQE();
var qs = qe.project.getActiveSequence();
var outDir = "C:\\Users\\TUFA15~1\\AppData\\Local\\Temp\\claude\\f71a32748b9147d9\\6be3f156-91e0-4319-8fd8-1270560a60fb\\scratchpad\\frames\\";
new Folder(outDir).create();
var times = [0.03, 0.3, 0.9, 3.15, 4.6, 5.5];
res.frames = [];
for (var k = 0; k < times.length; k++) {
  var tc = AE.time(times[k]).getFormatted(seq.getSettings().videoFrameRate, seq.getSettings().videoDisplayFormat);
  var f = outDir + "t4_" + k + ".png";
  try { qs.exportFramePNG(tc, f); res.frames.push(tc + " -> " + f); } catch (e) { res.frames.push("err " + e); }
}
return res;
