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

    def test_capacity_overrides_and_timeline_trim_across_cuts(self):
        pieces = [{"type":"motion","anim":"scene","rt0":0,"rt1":3,
                   "words":["slot number one","two","three","four"]}]
        doc = {"len":3, "pieces":pieces}
        defs = {"scene":{"kind":"scene"}}
        words = [(str(i),i*.25,(i+1)*.25) for i in range(12)]
        sections = [(0,1.25),(2,3)]
        self.assertEqual(motions.playhead_phrase(words,sections,0,doc,defs),(0,3))
        old = {"id":"a","template":"t","name":"Test","source":[0,3]}
        catalog = {"templates":{"t":{"doc":doc,"name":"Test"}},"motions":defs}
        p = {"decisions":{}}
        with patch.object(motions,"catalog",return_value=catalog):
            def resolve(entry):
                return motions.resolve(p,"clip",sections,words,[entry])[0]
            item = resolve(old)
            self.assertEqual(item["span"],[0,1])
            self.assertEqual(item["layers"][0]["words"],["0","1","2","3"])
            self.assertEqual(item["boundIds"],[0,1,2,3])
            edited = {**old,"timing":[.75,1.75],"wordIds":[0,1,2,3],"overrides":{"0.1":"Custom title","0.3":""}}
            moved = resolve(edited)
            self.assertEqual(moved["ranges"],[[.75,1.25],[2,2.5]])
            self.assertEqual(moved["layers"][0]["words"],["0","Custom title","2",""])
            self.assertEqual(moved["caption_windows"],[[.75,1.75,[0,1,2]]])
            self.assertEqual(moved["fields"][1],{"key":"0.1","text":"Custom title","auto":"1"})
            # Trimming earlier footage moves the same source anchor earlier on the timeline.
            anchored = {**edited, "atSource":.75}
            trimmed, = motions.resolve(p,"clip",[(.25,1.25),(2,3)],words,[anchored])
            self.assertEqual(trimmed["span"],[.5,1.5])
            hidden, = motions.resolve(p,"clip",[(2,3)],words,[anchored])
            self.assertEqual(hidden["layers"],[])
            p["caption_edits"] = {"0":"One two three"}
            self.assertEqual(resolve(old)["layers"][0]["words"],["One","two","three","1"])
            self.assertEqual(resolve(old)["span"],[0,.5])
        self.assertEqual(doc["pieces"][0]["words"][0],"slot number one")

    def test_plain_authored_capacity_excludes_shapes_and_media(self):
        base = {"rt0":0, "rt1":1}
        pieces = [{**base,"text":"Change these four words"}, {**base,"shape":"rect"},
                  {**base,"media":{"kind":"image"}}, {**base,"text":"hidden","off":True}]
        self.assertEqual(motions.word_limit({"pieces":pieces}),4)
        self.assertEqual(motions.word_limit({"pieces":[{**base,"text":"Three words here"}]}),3)
        self.assertEqual(motions.word_limit({"pieces":[base]}),4)


def test_saved_sound_keeps_its_clock_and_creates_no_text_slots():
    sound = {"type":"sound", "sound":{"duration":4}, "in":1, "rt0":1, "rt1":3,
             "vol":.5, "fadeIn":.25, "fadeOut":.75}
    doc = {"len":3, "pieces":[{"type":"motion","anim":"","text":"one","rt0":0,"rt1":1},sound]}
    lib = {"motions":{}, "templates":{"creation/test":{"name":"Test","doc":doc}}}
    p = {"decisions":{"topic":{"motions":[{"name":"Test","template":"creation/test","source":[1,1.2]}]}}}
    with patch.object(motions, "catalog", return_value=lib):
        item, = motions.resolve(p, "topic", [[0,1.5],[4,7]], [["Hello",1,1.2]])
    assert item["span"] == [1,4]
    assert len(item["fields"]) == 1
    layer = item["layers"][1]
    assert (layer["t0"], layer["t1"], layer["in"]) == (2,4,1)
    assert (layer["vol"],layer["fadeIn"],layer["fadeOut"]) == (.5,.25,.75)
