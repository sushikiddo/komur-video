import json
from pathlib import Path
import unittest

from app import core
import cat_motion
import visuals


class MotionTest(unittest.TestCase):
    def test_selection_survives_writer_and_repair(self):
        cfg = json.loads((Path(__file__).parents[1] / 'examples/annem-nerede.json').read_text(encoding='utf8'))
        cfg.pop('visual_bible')
        ordinary = core.prepare_story(cfg, {}, 'Albüm')
        self.assertNotIn('cat_motion', ordinary)
        marked = core.prepare_story(cfg, {}, '[Hareketli Kömür] Albüm')
        self.assertTrue(marked['cat_motion'])
        self.assertTrue(visuals.is_hybrid(marked))
        self.assertEqual(core.prepare_story(marked, {}, '[Hareketli Kömür] Albüm'), marked)
        self.assertNotIn('cat_motion', cfg)

    def test_entrance_uses_its_own_svg_and_first_shot_time(self):
        markup, js = cat_motion.entrance(dict(start=0.4, speech=3))
        for part in ['actor-head', 'actor-wrist', 'actor-arm']:
            self.assertIn('id="'+part+'"', markup)
            self.assertIn('#'+part, js)
        self.assertIn('url(#actor-fur)', markup)
        self.assertIn('data-duration="3.0"', markup)
        self.assertEqual(cat_motion.entrance(dict(start=0, speech=.45)), ('',''))
