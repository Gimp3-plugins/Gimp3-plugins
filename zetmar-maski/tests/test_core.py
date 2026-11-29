import ast
import os
import sys
import time
import unittest
from array import array
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1] / 'plug-ins' / 'zetmar-maski'
sys.path.insert(0, str(PLUGIN))
import zm_i18n  # noqa: E402
from zm_core import (Engine, Settings, dumps, histogram, load_document, loads, luma,  # noqa: E402
                     rgba_u16, tonal, tone_value)


def mask(values, settings=None, selection=None):
    rgba = rgba_u16(v for pixel in values for v in pixel)
    sel = array('f', selection).tobytes() if selection is not None else None
    return list(array('f', Engine(settings or Settings()).mask(rgba, sel)))


class CoreTests(unittest.TestCase):
    def test_lights_and_shadows(self):
        pixels = [(0, 0, 0, 1), (.49, .49, .49, 1), (.51, .51, .51, 1), (1, 1, 1, 1)]
        self.assertEqual(mask(pixels, Settings(feather=0)), [0, 0, 1, 1])
        self.assertEqual(mask(pixels, Settings(low=0, high=.5, feather=0)), [1, 1, 0, 0])

    def test_soft_transition(self):
        self.assertAlmostEqual(tonal(.375, .5, 1, .25), .5)
        self.assertEqual(tonal(.25, .5, 1, .25), 0)
        self.assertEqual(tonal(.5, .5, 1, .25), 1)

    def test_invert_then_selection(self):
        out = mask([(0, 0, 0, 1), (1, 1, 1, 1)], Settings(invert=True), [.25, 1])
        self.assertEqual(out, [.25, 0])

    def test_empty_alpha_is_never_selected(self):
        self.assertEqual(mask([(1, 1, 1, 0)], Settings(invert=True)), [0])

    def test_alpha_is_not_squared(self):
        self.assertEqual(mask([(1, 1, 1, .5)]), [1])

    def test_color_intersection(self):
        out = mask([(1, 0, 0, 1), (0, 0, 1, 1)],
                   Settings(low=0, color_enabled=True, red=1, green=0, blue=0, tolerance=0, color_softness=.1))
        self.assertEqual(out, [1, 0])

    def test_hard_color_threshold(self):
        s = Settings(low=0, color_enabled=True, red=.5, green=.5, blue=.5, tolerance=.1, color_softness=0)
        self.assertEqual(mask([(.55, .5, .5, 1), (.9, .5, .5, 1)], s), [1, 0])

    def test_hue_ignores_brightness_and_greys(self):
        s = Settings(low=0, color_enabled=True, color_space='hue', red=.2, green=.4, blue=.9,
                     tolerance=.1, color_softness=.1)
        dark_blue, light_blue, grey, red = (.05, .1, .3, 1), (.6, .7, 1, 1), (.5, .5, .5, 1), (.9, .1, .1, 1)
        out = mask([dark_blue, light_blue, grey, red], s)
        self.assertGreater(out[0], .9)
        self.assertGreater(out[1], .9)
        self.assertLess(out[2], .01)
        self.assertLess(out[3], .01)

    def test_classic_masks(self):
        self.assertAlmostEqual(tone_value(.5, 'lights', 2, 0, 1, 0), .25)
        self.assertAlmostEqual(tone_value(.25, 'shadows', 1, 0, 1, 0), .75)
        self.assertAlmostEqual(tone_value(.5, 'midtones', 3, 0, 1, 0), 1)
        self.assertEqual(tone_value(0, 'midtones', 1, 0, 1, 0), 0)
        out = mask([(1, 1, 1, 1), (0, 0, 0, 1)], Settings(tone='shadows', degree=5))
        self.assertEqual(out, [0, 1])

    def test_contrast(self):
        out = mask([(.4, .4, .4, 1)], Settings(low=.5, feather=.2, contrast=1))
        plain = mask([(.4, .4, .4, 1)], Settings(low=.5, feather=.2))[0]
        self.assertAlmostEqual(out[0], min(1, max(0, (plain - .5) * 5 + .5)), places=5)

    def test_finish_after_blur(self):
        s = Settings(selection=True)
        engine = Engine(s)
        rgba = rgba_u16([1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1])
        raw = engine.mask(rgba, finish=False)
        out = list(array('f', engine.finish(raw, rgba, array('f', [1, 1, .5]).tobytes())))
        self.assertEqual(out, [0, 1, .5])

    def test_selection_disabled(self):
        self.assertEqual(mask([(1, 1, 1, 1)], Settings(selection=False), [0]), [1])

    def test_nonfinite_selection_and_pixels(self):
        self.assertEqual(mask([(1, 1, 1, 1)], selection=[float('nan')]), [0])
        # GEGL converts NaN to 0 when producing u16; rgba_u16 mirrors that.
        self.assertEqual(list(array('H', rgba_u16([float('nan'), 2, -1, 1]))), [0, 65535, 0, 65535])

    def test_hdr_and_negative(self):
        self.assertEqual(mask([(4, 4, 4, 1), (-1, -1, -1, 1)]), [1, 0])

    def test_luma_matches_engine(self):
        y = luma(30000, 40000, 50000)
        expected = .2126 * 30000 / 65535 + .7152 * 40000 / 65535 + .0722 * 50000 / 65535
        self.assertAlmostEqual(y, expected, places=4)

    def test_histogram(self):
        px = array('H', rgba_u16([0, 0, 0, 1, 1, 1, 1, 1, 1, 1, 1, 0]))
        hist = histogram(px)
        self.assertEqual(len(hist), 64)
        self.assertEqual((hist[0], hist[63], sum(hist)), (1, 1, 2))

    def test_invalid_settings(self):
        for kwargs in ({'low': .8, 'high': .2}, {'feather': float('nan')}, {'high': float('inf')}, {'low': -1},
                       {'invert': 1}, {'degree': 0}, {'degree': True}, {'degree': 2.0}, {'tone': 'x'},
                       {'color_space': 'lab'}, {'source': 'all'}, {'blur': 101}, {'contrast': 2}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                Settings(**kwargs)

    def test_preset_roundtrip_and_validation(self):
        settings = Settings(invert=True, color_enabled=True, low=.2, tone='lights', degree=3, blur=2.5,
                            color_space='hue', source='visible', contrast=.3)
        self.assertEqual(loads(dumps(settings)), settings)
        for text in ('{}', '{"zetmar-maski":2,"settings":{}}', ' ' * 17000, 'not json',
                     '{"zetmar-maski":1,"settings":{"lowx":0.1}}'):
            with self.subTest(text=text[:30]), self.assertRaises(ValueError):
                loads(text)

    def test_version_1_0_preset_still_loads(self):
        old = '{"zetmar-maski": 1, "settings": {"low": 0.2, "high": 0.9, "invert": true}}'
        self.assertEqual(loads(old), Settings(low=.2, high=.9, invert=True))

    def test_metadata(self):
        settings, meta = load_document(dumps(Settings(), output='channel', source_tattoo=7))
        self.assertEqual((settings, meta['output'], meta['source_tattoo']), (Settings(), 'channel', 7))

    def test_invalid_pixel_lengths(self):
        with self.assertRaises(ValueError):
            Engine(Settings()).mask(array('H', [1]).tobytes())
        with self.assertRaises(ValueError):
            mask([(1, 1, 1, 1)], selection=[1, 1])

    def test_preview_speed(self):
        n = 640 * 427
        rgba = array('H', [20000, 30000, 40000, 65535] * n).tobytes()
        engine = Engine(Settings(color_enabled=True, contrast=.2))
        start = time.perf_counter()
        engine.mask(rgba)
        self.assertLess(time.perf_counter() - start, 3.0)


class TranslationTests(unittest.TestCase):
    def test_every_ui_string_has_english(self):
        missing = []
        for path in PLUGIN.glob('*.py'):
            for node in ast.walk(ast.parse(path.read_text(encoding='utf-8'))):
                if (isinstance(node, ast.Call) and getattr(node.func, 'id', None) == '_' and node.args
                        and isinstance(node.args[0], ast.Constant) and node.args[0].value not in zm_i18n.EN):
                    missing.append((path.name, node.args[0].value))
        import zm_core
        for table in (zm_core.TONES, zm_core.COLOR_SPACES, zm_core.SOURCES, zm_core.OUTPUTS):
            missing += [('zm_core', label) for _nick, label in table if label not in zm_i18n.EN]
        missing += [('presets', name) for name in zm_core.PRESETS if name not in zm_i18n.EN]
        self.assertEqual(missing, [])

    def test_language_override(self):
        previous = os.environ.get('ZETMAR_MASKI_LANG')
        try:
            os.environ['ZETMAR_MASKI_LANG'] = 'en'
            self.assertEqual(zm_i18n._('Anuluj'), 'Cancel')
            with self.assertRaisesRegex(ValueError, 'range start'):
                Settings(low=.9, high=.1)
            os.environ['ZETMAR_MASKI_LANG'] = 'pl'
            self.assertEqual(zm_i18n._('Anuluj'), 'Anuluj')
        finally:
            if previous is None:
                os.environ.pop('ZETMAR_MASKI_LANG', None)
            else:
                os.environ['ZETMAR_MASKI_LANG'] = previous


if __name__ == '__main__':
    unittest.main()
