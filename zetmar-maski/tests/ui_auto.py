"""Automated GTK panel test inside gimp-console, on a synthetic image; no user input needed."""
import json
import os
import sys
import traceback
from array import array
from pathlib import Path

import gi

gi.require_version('Gimp', '3.0')
gi.require_version('Gegl', '0.4')
gi.require_version('Gtk', '3.0')
gi.require_foreign('cairo')
import cairo  # noqa: E402
from gi.repository import Gegl, Gimp, GLib, Gtk  # noqa: E402

ROOT = Path(os.environ['ZETMAR_MASKI_TEST_ROOT'])
sys.path.insert(0, str(ROOT / 'plug-ins' / 'zetmar-maski'))
from zm_core import Settings, luma  # noqa: E402
from zm_ui import Panel, ProgressWindow  # noqa: E402

Gegl.init(None)
results = []
callback_errors = []
sys.excepthook = lambda *exc: callback_errors.append(''.join(traceback.format_exception(*exc)))


def pump():
    while Gtk.events_pending():
        Gtk.main_iteration_do(False)


def check(name, fn):
    callback_errors.clear()
    try:
        fn()
        pump()
        assert not callback_errors, callback_errors
        results.append({'test': name, 'pass': True})
        print('PASS:', name)
    except Exception:  # noqa: BLE001
        results.append({'test': name, 'pass': False, 'error': traceback.format_exc()})
        print('FAIL:', name, traceback.format_exc())


image = Gimp.Image.new_with_precision(600, 400, Gimp.ImageBaseType.RGB, Gimp.Precision.FLOAT_LINEAR)
layer = Gimp.Layer.new(image, 'Zdjęcie testowe', 600, 400, Gimp.ImageType.RGBA_IMAGE, 100., Gimp.LayerMode.NORMAL)
image.insert_layer(layer, None, 0)
pixels = array('f')
for y in range(400):
    for x in range(600):
        v = .1 + .8 * x / 599
        rgb = (v * .55, v * .75, v) if y < 250 else (v * .7, v, v * .4)
        pixels.extend((*rgb, 1. if x > 20 else .3 * (y % 2)))
buf = layer.get_buffer()
buf.set(Gegl.Rectangle.new(0, 0, 600, 400), "R'G'B'A float", pixels.tobytes())
buf.flush()
proc = Gimp.get_pdb().lookup_procedure('python-fu-zetmar-maski')
edit_proc = Gimp.get_pdb().lookup_procedure('python-fu-zetmar-maski-edit')
os.environ['ZETMAR_MASKI_LANG'] = 'pl'
panel = Panel(image, layer, proc.create_config())
pump()


def rendered():
    panel.render()
    pixbuf = panel.picture.get_pixbuf()
    assert (pixbuf.get_width(), pixbuf.get_height()) == (panel.w, panel.h)
    assert panel.w <= 640 and '%' in panel.status.get_text(), panel.status.get_text()
    for view in (1, 2, 0):
        panel.view.set_active(view)
        panel.render()


def presets_reset():
    panel.preset.set_active_id('Cienie')
    assert panel.settings().high == .5
    panel.controls['low'].set_value(10)
    assert panel.preset.get_active() == 0, 'preset name stayed after a manual change'


def classic_mode():
    panel.controls['tone'].set_active_id('lights')
    assert not panel.controls['low'].get_sensitive() and panel.controls['degree'].get_sensitive()
    panel.controls['degree'].set_value(3)
    panel.render()
    s = panel.settings()
    assert (s.tone, s.degree) == ('lights', 3)
    panel.controls['tone'].set_active_id('range')


def tone_picker():
    panel.tone_picker.set_active(True)
    assert panel.pick == 'tone'
    x, y = panel.w // 2, panel.h // 4
    i = (y * panel.w + x) * 4
    expected = luma(*panel.px[i:i + 3])
    panel.pick_at(x, y)
    s = panel.settings()
    assert abs(s.low - max(0, expected - .1)) < .011 and abs(s.high - min(1, expected + .1)) < .011, (s, expected)
    assert panel.pick is None and not panel.tone_picker.get_active()


def color_picker():
    panel.expander.set_expanded(False)
    panel.color_picker.set_active(True)
    panel.pick_at(panel.w - 5, panel.h - 5)
    s = panel.settings()
    assert s.color_enabled and panel.expander.get_expanded()
    assert s.green > s.blue, s
    panel.controls['color_space'].set_active_id('hue')
    panel.render()
    assert 'Średnie' in panel.status.get_text()


def preset_expands_color():
    panel.set_settings(Settings())
    assert not panel.expander.get_expanded()
    panel.set_settings(Settings(color_enabled=True, blur=4.5, contrast=.5))
    assert panel.expander.get_expanded()
    s = panel.settings()
    assert (s.blur, s.contrast) == (4.5, .5), s
    panel.render()


def visible_source():
    panel.controls['source'].set_active_id('visible')
    assert 'Widoczny obraz' in panel.source_label.get_text()
    panel.render()
    panel.controls['source'].set_active_id('layer')
    assert 'Zdjęcie testowe' in panel.source_label.get_text()


def invalid_range():
    panel.controls['low'].set_value(90)
    panel.controls['high'].set_value(10)
    panel.render()
    assert 'Początek' in panel.status.get_text()
    panel.controls['high'].set_value(100)
    panel.render()


def histogram_draws():
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 300, 72)
    panel.draw_histogram(panel.hist_area, cairo.Context(surface))
    assert sum(panel.hist) > 0


def run_writes_config():
    panel.controls['tone'].set_active_id('midtones')
    panel.output.set_active_id('channel')
    panel.name.set_text('Test')
    config = panel.config
    GLib.idle_add(lambda: panel.win.response(Gtk.ResponseType.OK))
    assert panel.run()
    assert config.get_property('tone') == 'midtones' and config.get_property('output') == 'channel'
    assert config.get_property('name') == 'Test'


def edit_mode_english():
    os.environ['ZETMAR_MASKI_LANG'] = 'en'
    try:
        config = edit_proc.create_config()
        edit = Panel(image, layer, config, initial=Settings(tone='shadows', degree=4), edit=True)
        pump()
        assert edit.output.get_parent() is None and edit.settings().degree == 4
        labels = [c.get_label() for c in edit.win.get_header_bar().get_children() if isinstance(c, Gtk.Button)]
        assert 'Apply changes' in labels, labels
        GLib.idle_add(lambda: edit.win.response(Gtk.ResponseType.OK))
        assert edit.run() and config.get_property('tone') == 'shadows'
    finally:
        os.environ['ZETMAR_MASKI_LANG'] = 'pl'


def progress_window():
    window = ProgressWindow()
    assert window.update(.5)
    window.cancel()
    assert window.update(.6) is False
    window.close()


try:
    for name, fn in [('Preview renders all views', rendered), ('Preset name resets after manual change', presets_reset),
                     ('Classic mask mode', classic_mode), ('Range picker', tone_picker),
                     ('Color picker and hue mode', color_picker), ('Loaded settings expand color section', preset_expands_color),
                     ('Visible image source', visible_source), ('Invalid range is reported', invalid_range),
                     ('Histogram drawing', histogram_draws), ('Confirm writes the configuration', run_writes_config),
                     ('Edit mode in English', edit_mode_english), ('Progress window cancel', progress_window)]:
        check(name, fn)
finally:
    (ROOT / 'work' / 'ui-auto.json').write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding='utf-8')
    image.delete()
    print(f'{sum(r["pass"] for r in results)}/{len(results)} PASS')
