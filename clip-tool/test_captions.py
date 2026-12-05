import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

import captions
import clip


class CaptionTest(unittest.TestCase):
    def test_group_edits_caps_and_reordered_segments(self):
        words = [(f"w{i}",i,i+.4) for i in range(8)]
        # Adjacent timestamps within each retained section.
        words = [(w,s/2,e/2) for w,s,e in words]
        ranges = [(2,4),(0,1.5)]
        settings = dict(captions.DEFAULT, caps=True)
        rows = captions.groups(words,ranges,settings,{"5":"corrected"})
        self.assertEqual([r[-1] for r in rows],["W4 CORRECTED W6 W7","W0 W1 W2"])
        self.assertEqual(rows[1][2],2)
        settings["group"]=1
        self.assertEqual(len(captions.groups(words,ranges,settings,{})),7)

    def test_generate_once_preserve_existing(self):
        with TemporaryDirectory() as temp:
            root=Path(temp)
            a=argparse.Namespace(folder=temp,out=str(root/"Clips"))
            source=root/"my recording.mp4"
            clip.save(a,{"source":str(source),"srt":None,"duration":4,"rotation":0})
            transcriber=Mock()
            transcriber.return_value.words.return_value=[(" First",.1,.5),(" word.",.55,1.2),(" Next.",2.1,3)]
            with patch.object(clip,"Audio"), patch.object(clip,"WhisperTranscriber",transcriber):
                clip.ensure_srt(a)
                clip.cmd_transcribe(a)
                self.assertEqual(transcriber.return_value.words.call_count,1)
                self.assertEqual(clip.parse_srt(clip.load(a)["srt"]),[(.1,1.2,"First word."),(2.1,3,"Next.")])
                self.assertEqual(len(json.loads((clip.pdir(a)/".cache/words.json").read_text())),3)
                source.with_suffix(".srt").write_text("my supplied text")
                clip.ensure_srt(a)
                self.assertEqual(source.with_suffix(".srt").read_text(),"my supplied text")
