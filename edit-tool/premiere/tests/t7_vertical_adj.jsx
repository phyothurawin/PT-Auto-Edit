// Import his "Loop Command - Low Edit" sequence to get a vertical (1080x1920) adjustment layer item.
var p = app.project;
var before = {};
function adjs(bin, path, out) {
  for (var i = 0; i < bin.children.numItems; i++) {
    var c = bin.children[i];
    if (c.type === ProjectItemType.BIN) adjs(c, path + "/" + c.name, out);
    else if (c.isAdjustmentLayer && c.isAdjustmentLayer()) {
      var fi = null; try { fi = c.getFootageInterpretation(); } catch (e) {}
      out.push({ path: path + "/" + c.name, nodeId: c.nodeId, w: fi ? fi.frameRate : null });
    }
  }
  return out;
}
var b = adjs(p.rootItem, "", []);
var ok = p.importSequences("D:/MY WORK/Tools/edit-tool/premiere/kit_src/loop_command.prproj", ["2007c3a3-92d9-4c6c-a1d0-e6c644266842"]);
return { imported: ok, before: b, after: adjs(p.rootItem, "", []) };
