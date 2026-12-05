var s = AE.findSequence("Loop Command - Low Edit");
var ti = s.videoTracks[1].clips[0];
var pi = ti.projectItem;
return { name: ti.name, treePath: pi.treePath, nodeId: pi.nodeId, isAdj: pi.isAdjustmentLayer(), comps: ti.components.numItems };
