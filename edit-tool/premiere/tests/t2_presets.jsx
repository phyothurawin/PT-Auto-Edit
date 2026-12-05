// Test 2: import his saved preset sequences (CamMove, transition, SFX combo) and place them on the test sequence.
var p = app.project;
var seq = AE.findSequence("AutoEdit Test 01");
if (!seq) return "run t1 first";
p.openSequence(seq.sequenceID);
var res = {};
res.imp6 = p.importSequences("D:\\Documents\\Adobe\\Premiere Pro\\Project Files\\5 Claude Settings.prproj",
    ["dfa5e051-7004-465d-8c6c-5840acd85eec", "541599bf-1615-4049-8990-6c0bbd82ceea"]);
res.imp1 = p.importSequences("D:\\Documents\\Adobe\\Premiere Pro\\Project Files\\Roy Week 4 Nov_1.prproj",
    ["40d5d1f2-ded0-4929-94b7-d77f1b175a59", "6a4b608e-30b8-49f1-8a4a-a9885ad5b7c3"]);
var names = ["CamMove - Fast Zoom Out", "CamMove - Fast Zoom In", "camera click", "Film Burn"];
res.found = {};
for (var i = 0; i < names.length; i++) res.found[names[i]] = !!AE.findItem(names[i]);
res.tracks = { v: seq.videoTracks.numTracks, a: seq.audioTracks.numTracks };
return res;
