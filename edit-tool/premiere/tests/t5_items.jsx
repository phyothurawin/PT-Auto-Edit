// List project items (name, type, media path) to find the imported adjustment layer and color matte.
var out = [];
function walk(bin, prefix) {
  for (var i = 0; i < bin.children.numItems; i++) {
    var c = bin.children[i];
    var path = ""; try { path = c.getMediaPath(); } catch (e) {}
    out.push(prefix + c.name + " [type " + c.type + "] " + path + (c.isAdjustmentLayer && c.isAdjustmentLayer() ? " ADJUSTMENT" : ""));
    if (c.type === ProjectItemType.BIN) walk(c, prefix + "  ");
  }
}
walk(app.project.rootItem, "");
return out;
