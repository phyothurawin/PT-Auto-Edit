var out = [];
for (var i = 0; i < app.project.sequences.numSequences; i++) { var s = app.project.sequences[i]; out.push(s.name + " " + s.frameSizeHorizontal + "x" + s.frameSizeVertical); }
var f = new File("D:\Documents\Adobe\Premiere Pro\Project Files\005\u2014Loop Command_1.prproj");
return { seqs: out, fileExists: f.exists };
