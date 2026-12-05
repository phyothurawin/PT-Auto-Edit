import unittest
from unittest.mock import patch

import motions


class TranscriptMotionTest(unittest.TestCase):
    def test_kept_words_follow_edits_and_playback_order(self):
        doc = {"len": 2, "pieces": [
            {"rt0": 0, "rt1": 2, "type": "motion", "anim": "pop"},
            {"rt0": 1, "rt1": 2, "type": "motion", "anim": "pop", "kf": [{"t": .5}]}]}
        library = {"templates": {"test": {"name": "Title", "doc": doc}}, "motions": {"pop": {"kind": "text"}}}
        words = [["first", 0., .5], ["skip", .5, 1.], ["last", 1., 1.5]]
        placement = {"id": "m", "template": "test", "name": "Title", "source": [0., 1.5]}
        project = {"decisions": {"a": {"motions": [placement]}}, "caption_edits": {"2": "corrected"}}
        with patch.object(motions, "catalog", return_value=library):
            item, = motions.resolve(project, "a", [(1., 1.5), (0., .5)], words)
            self.assertEqual(item["ranges"], [[1., 1.5], [0., .5]])
            self.assertEqual([l["text"] for l in item["layers"]], ["corrected", "first"])
            self.assertEqual([(l["t0"], l["t1"]) for l in item["layers"]], [(0., 1.), (.5, 1.)])
            self.assertEqual(item["layers"][1]["kf"][0]["t"], .25)
            self.assertEqual(motions.resolve(project, "a", [(2, 3)], words)[0]["layers"], [])
            self.assertIn("error", motions.resolve(project, "a", [(0, 1)], None)[0])
        self.assertNotIn("text", doc["pieces"][0])

    def test_graphics_keep_their_design_and_get_narration(self):
        doc = {"len": 1, "pieces": [{"anim": "shape", "rt0": 0, "rt1": 1, "shape": "rect"}]}
        shape, text = motions.bind(doc, ["Hello", "there"], 2., 3., {"shape": {"kind": "graphic"}})
        self.assertEqual(shape["shape"], "rect")
        self.assertEqual((text["text"], text["t0"], text["t1"]), ("Hello there", 2., 3.))
