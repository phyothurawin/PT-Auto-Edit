var t = AE.findSequence("AutoEdit Template 9x16");
app.project.openSequence(t.sequenceID);
app.enableQE();
var q = qe.project.getActiveSequence();
function m(o){ var r=[]; try { var ms=o.reflect.methods; for (var i=0;i<ms.length;i++) r.push(ms[i].name); } catch(e){ r.push("err "+e);} return r; }
function pr(o){ var r=[]; try { var ps=o.reflect.properties; for (var i=0;i<ps.length;i++) r.push(ps[i].name); } catch(e){} return r; }
return { qeSeqMethods: m(q), qeSeqProps: pr(q), seqProps: pr(t) };
