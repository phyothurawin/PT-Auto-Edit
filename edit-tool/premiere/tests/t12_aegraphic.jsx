// Can .aegraphic files (his templates' cached media) be imported and placed like clips?
var bin = AE.findItem("AutoEdit Test");
var files = ["D:/Documents/Adobe/Premiere Pro/Project Files/Motion Graphics Template Media/cfd5ee13-ffad-4c75-8330-bc054600ca7e/EP Animated Title Template 1.aegraphic",
             "D:/Documents/Adobe/Premiere Pro/Project Files/Motion Graphics Template Media/f9e25f06-8142-4845-a0a3-646b0790a1f1/Creator Mode Scenario 8 (Vertical).aegraphic"];
var res = {};
for (var i = 0; i < files.length; i++) {
  var f = files[i].replace(/\//g, "\\");
  var ok = app.project.importFiles([f], true, bin, false);
  var name = files[i].split("/").pop().replace(".aegraphic", "");
  var it = AE.findItem(name);
  res[name] = { imported: ok, found: !!it, type: it ? it.type : null };
  if (it) {
    var seq = AE.findSequence("AutoEdit Test 01");
    app.project.openSequence(seq.sequenceID);
    try { seq.videoTracks[2].overwriteClip(it, AE.time(15 + i * 5)); var c = AE.clipAt(seq.videoTracks[2], 15 + i * 5);
      var comp = c ? c.getMGTComponent() : null; var ps = [];
      if (comp) for (var k = 0; k < comp.properties.numItems; k++) ps.push(comp.properties[k].displayName);
      res[name].placed = !!c; res[name].params = ps; res[name].dur = c ? (c.end.seconds - c.start.seconds) : null;
    } catch (e) { res[name].placed = "err " + e; }
  }
}
return res;
