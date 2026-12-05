var seq = AE.findSequence("AutoEdit Test 02");
var c = seq.videoTracks[1].clips[0];
var out = [];
for (var i = 0; i < c.components.numItems; i++) {
  var k = c.components[i]; var ps = [];
  for (var j = 0; j < k.properties.numItems; j++) ps.push(k.properties[j].displayName);
  out.push({ name: k.displayName, match: k.matchName, params: ps });
}
return out;
