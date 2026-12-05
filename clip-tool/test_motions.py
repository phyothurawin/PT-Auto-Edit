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

    def test_media_keeps_its_source_while_only_text_receives_narration(self):
        video = {"anim":"", "rt0":0, "rt1":4, "media":{"kind":"video", "asset":"clip.webm"}, "mediaOffset":1}
        caption = {"anim":"", "rt0":0, "rt1":4, "text":"Edit me"}
        layer, title = motions.bind({"len":4, "pieces":[video, caption]}, ["Hello"], 2, 4, {}, [7])
        self.assertEqual((layer["templateRate"], layer["mediaOffset"]), (2, 1))
        self.assertNotIn("captionIds", layer)
        self.assertEqual((title["text"], title["captionIds"]), ("Hello", [7]))

    def test_parent_timing_scales_with_the_selected_phrase(self):
        parent = {"type": "motion", "pieceId": "box", "shape": "rect", "rt0": 0, "rt1": 4,
                  "anim": "shape", "kf": [{"t": 2, "dx": .2}]}
        child = {"type": "motion", "stickTo": "box", "stickBind": [1, 0, 0, 1, 0, 0],
                 "rt0": 1, "rt1": 4, "anim": "title"}
        definitions = {"shape": {"kind": "graphic"}, "title": {"kind": "text"}}
        _, title = motions.bind({"len": 4, "pieces": [parent, child]}, ["Go"], 10, 12, definitions)
        link, = title["stickChain"]
        self.assertEqual((title["t0"], link["offset"], link["duration"]), (10.5, .5, 2))
        self.assertEqual(link["parent"]["kf"][0]["t"], 1)
        self.assertEqual(parent["kf"][0]["t"], 2)
