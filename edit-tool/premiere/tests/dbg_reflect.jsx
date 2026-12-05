app.enableQE();
function m(o){ var r=[]; try { var ms=o.reflect.methods; for (var i=0;i<ms.length;i++) r.push(ms[i].name); } catch(e){ r.push("err "+e); } return r; }
return { qeProject: m(qe.project), project: m(app.project), rootItem: m(app.project.rootItem), seq: m(app.project.activeSequence) };
