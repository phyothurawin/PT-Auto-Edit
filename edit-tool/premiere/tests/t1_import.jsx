// Test 1: import a raw clip into a new bin and make a new sequence from it. Adds only; changes nothing existing.
var clipPath = "D:\\MY WORK\\EMERGE Roy Kek\\04_Production\\November\\Week 2\\Done\\IMG_2082.MOV";
var p = app.project;
var bin = AE.findItem("AutoEdit Test") || p.rootItem.createBin("AutoEdit Test");
var ok = p.importFiles([clipPath], true, bin, false);
var item = null;
for (var i = 0; i < bin.children.numItems; i++) if (bin.children[i].name === "IMG_2082.MOV") item = bin.children[i];
if (!item) return { imported: ok, error: "clip not found after import" };
var seq = p.createNewSequenceFromClips("AutoEdit Test 01", [item], bin);
return {
  imported: ok, item: item.name,
  sequence: seq ? seq.name : null,
  size: seq ? (seq.frameSizeHorizontal + "x" + seq.frameSizeVertical) : null,
  v1clips: seq ? seq.videoTracks[0].clips.numItems : 0,
  end: seq ? seq.end : null
};
