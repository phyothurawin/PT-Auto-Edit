var seq = AE.findSequence("AutoEdit Test 02");
app.project.openSequence(seq.sequenceID);
app.enableQE();
var qs = qe.project.getActiveSequence();
var out = { qsName: qs.name, v2: [] , es: []};
var tr = qs.getVideoTrackAt(1);
for (var i = 0; i < tr.numItems; i++) {
  var it = tr.getItemAt(i);
  var keys = [];
  for (var k in it) { try { if (typeof it[k] !== "function") keys.push(k + "=" + String(it[k]).slice(0, 40)); } catch (e) {} }
  var st = it.start; var sk = [];
  if (st) for (var k2 in st) { try { sk.push(k2 + "=" + String(st[k2]).slice(0,30)); } catch (e) {} }
  out.v2.push({ i: i, props: keys.slice(0, 25), start: sk });
}
var c = seq.videoTracks[1].clips;
for (var j = 0; j < c.numItems; j++) out.es.push(c[j].name + " " + c[j].start.seconds + " comps:" + c[j].components.numItems);
return out;
