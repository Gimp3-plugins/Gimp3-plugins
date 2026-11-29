"""Executed inside an isolated gimp-console instance by test.ps1."""
import json
import os
import sys
import traceback
from array import array
from pathlib import Path

import gi

gi.require_version('Gimp', '3.0')
gi.require_version('Gegl', '0.4')
from gi.repository import Gegl, Gimp, Gio  # noqa: E402

ROOT = Path(os.environ['ZETMAR_MASKI_TEST_ROOT'])
sys.path.insert(0, str(ROOT / 'plug-ins' / 'zetmar-maski'))
import zm_gimp  # noqa: E402
from zm_core import PARASITE, Settings  # noqa: E402
from zm_gimp import Cancelled, apply, edit_target, preview, preview_mask, read_metadata, reedit  # noqa: E402

Gegl.init(None)
results = []


def check(name, fn):
    try:
        fn()
        results.append({'test': name, 'pass': True})
        print('PASS:', name)
    except Exception:  # noqa: BLE001
        error = traceback.format_exc()
        results.append({'test': name, 'pass': False, 'error': error})
        print('FAIL:', name, error)


def fixture(precision=Gimp.Precision.FLOAT_LINEAR, offset=(0, 0), size=(16, 8)):
    w, h = size
    image = Gimp.Image.new_with_precision(16, 8, Gimp.ImageBaseType.RGB, precision)
    layer = Gimp.Layer.new(image, 'Test gradient', w, h, Gimp.ImageType.RGBA_IMAGE, 100., Gimp.LayerMode.NORMAL)
    image.insert_layer(layer, None, 0)
    layer.set_offsets(*offset)
    rgba = array('f', (c for y in range(h) for x in range(w) for c in (x / (w - 1), x / (w - 1), x / (w - 1), 1.)))
    buf = layer.get_buffer()
    buf.set(Gegl.Rectangle.new(0, 0, w, h), "R'G'B'A float", rgba.tobytes())
    buf.flush()
    return image, layer


def read(drawable):
    a = array('f')
    rect = Gegl.Rectangle.new(0, 0, drawable.get_width(), drawable.get_height())
    a.frombytes(bytes(drawable.get_buffer().get(rect, 1., 'Y float', Gegl.AbyssPolicy.NONE)))
    return list(a)


def pixels(layer):
    rect = Gegl.Rectangle.new(0, 0, layer.get_width(), layer.get_height())
    return bytes(layer.get_buffer().get(rect, 1., "R'G'B'A float", Gegl.AbyssPolicy.NONE))


def registered():
    for name in ('python-fu-zetmar-maski', 'python-fu-zetmar-maski-edit'):
        assert Gimp.get_pdb().lookup_procedure(name) is not None, name


def outputs(output, precision):
    image, layer = fixture(precision)
    try:
        source = pixels(layer)
        apply(image, layer, Settings(feather=0), output)
        if output == 'new-layer':
            assert len(image.get_layers()) == 2
            dest = image.get_layers()[0].get_mask()
        elif output == 'layer-mask':
            dest = layer.get_mask()
        elif output == 'channel':
            dest = image.get_channels()[0]
            assert not dest.get_visible()
        else:
            dest = image.get_selection()
            assert not image.get_channels()
        values = read(dest)
        assert max(values[:8]) < .01, values[:16]
        assert min(values[8:16]) > .99, values[:16]
        assert pixels(layer) == source
        assert image.get_precision() == precision
        if output != 'selection':
            assert read_metadata(dest)[1]['output'] == output
    finally:
        image.delete()


def offset_selection():
    image, layer = fixture(offset=(4, 2))
    try:
        image.select_rectangle(Gimp.ChannelOps.REPLACE, 12, 2, 2, 3)
        apply(image, layer, Settings(low=0), 'channel')
        values = read(image.get_channels()[0])
        assert values[2 * 16 + 12] > .99
        assert values[2 * 16 + 11] < .01
        assert values[5 * 16 + 12] < .01
    finally:
        image.delete()


def off_canvas():
    image, layer = fixture(offset=(40, 40))
    try:
        try:
            apply(image, layer, Settings(low=0), 'channel')
        except ValueError:
            pass
        else:
            raise AssertionError('Off-canvas layer was accepted')
        assert not image.get_channels()
    finally:
        image.delete()


def existing_mask():
    image, layer = fixture()
    try:
        old = layer.create_mask(Gimp.AddMaskType.WHITE)
        layer.add_mask(old)
        buf = old.get_buffer()
        buf.set(Gegl.Rectangle.new(0, 0, 16, 8), 'Y float', array('f', [.5] * 128).tobytes())
        buf.flush()
        try:
            apply(image, layer, Settings(), 'layer-mask')
        except ValueError:
            pass
        else:
            raise AssertionError('Existing mask was not protected')
        apply(image, layer, Settings(low=0), 'new-layer')
        assert abs(read(image.get_layers()[0].get_mask())[0] - .5) < .01
        assert abs(read(layer.get_mask())[0] - .5) < .01
    finally:
        image.delete()


def run_pdb(name, image, drawable, **props):
    proc = Gimp.get_pdb().lookup_procedure(name)
    config = proc.create_config()
    config.set_property('run-mode', Gimp.RunMode.NONINTERACTIVE)
    config.set_property('image', image)
    config.set_core_object_array('drawables', [drawable])
    for key, value in props.items():
        config.set_property(key, value)
    result = proc.run(config)
    return result.index(0), [result.index(i) for i in range(result.length())]


def pdb_run():
    image, layer = fixture()
    try:
        status, values = run_pdb('python-fu-zetmar-maski', image, layer, output='channel', tone='lights', degree=2)
        assert status == Gimp.PDBStatusType.SUCCESS, values
        assert len(image.get_channels()) == 1
        status, values = run_pdb('python-fu-zetmar-maski', image, layer, low=.9, high=.1)
        assert status == Gimp.PDBStatusType.EXECUTION_ERROR, values
    finally:
        image.delete()


def preview_matches():
    image, layer = fixture()
    try:
        for settings in (Settings(), Settings(tone='midtones', degree=2, contrast=.4, blur=1.5),
                         Settings(low=0, color_enabled=True, color_space='hue', red=.9, green=.2, blue=.2)):
            rgba, sel, w, h, scale = preview(image, layer)
            assert (w, h, scale) == (16, 8, 1.)
            a = array('f', bytes(preview_mask(settings, rgba, sel, w, h, scale)))
            apply(image, layer, settings, 'channel')
            full = read(image.get_channels()[0])
            assert max(abs(x - y) for x, y in zip(a, full)) < .005, settings
    finally:
        image.delete()


def blur_spreads():
    image, layer = fixture()
    try:
        apply(image, layer, Settings(feather=0, blur=3), 'channel')
        values = read(image.get_channels()[0])
        assert .05 < values[6] < .95, values[:16]
        assert values[0] < .05 and values[15] > .95, values[:16]
    finally:
        image.delete()


def visible_source():
    image, layer = fixture()
    try:
        # A white top layer at 50% opacity lightens the visible image.
        top = Gimp.Layer.new(image, 'Top', 16, 8, Gimp.ImageType.RGBA_IMAGE, 50., Gimp.LayerMode.NORMAL)
        image.insert_layer(top, None, 0)
        buf = top.get_buffer()
        buf.set(Gegl.Rectangle.new(0, 0, 16, 8), "R'G'B'A float", array('f', [1., 1., 1., 1.] * 128).tobytes())
        buf.flush()
        apply(image, layer, Settings(low=.45, high=1, feather=0), 'channel', 'layer')
        apply(image, layer, Settings(low=.45, high=1, feather=0, source='visible'), 'channel', 'visible')
        by_name = {c.get_name(): read(c) for c in image.get_channels()}
        assert sum(by_name['visible']) > sum(by_name['layer']), by_name
        assert len(image.get_layers()) == 2
    finally:
        image.delete()


def reedit_mask():
    image, layer = fixture()
    try:
        apply(image, layer, Settings(feather=0), 'new-layer')
        copy = image.get_layers()[0]
        dest, source, settings, meta = edit_target(image, [copy])
        assert source.get_id() == layer.get_id() and settings == Settings(feather=0)
        reedit(image, dest, source, Settings(low=0, high=.5, feather=0))
        values = read(copy.get_mask())
        assert min(values[:7]) > .99 and max(values[9:16]) < .01, values[:16]
        assert read_metadata(copy.get_mask())[0].high == .5
        apply(image, layer, Settings(), 'channel')
        channel = image.get_channels()[0]
        status, values = run_pdb('python-fu-zetmar-maski-edit', image, channel, low=0., high=1., feather=0.)
        assert status == Gimp.PDBStatusType.SUCCESS, values
        assert min(read(channel)) > .99
        try:
            edit_target(image, [layer])
        except ValueError:
            pass
        else:
            raise AssertionError('Layer without Zetmar mask was accepted')
        layer.set_offsets(40, 40)
        try:
            reedit(image, channel, layer, Settings())
        except ValueError:
            pass
        else:
            raise AssertionError('Off-canvas source was accepted during edit')
    finally:
        image.delete()


def cancel_changes_nothing():
    image, layer = fixture()
    try:
        try:
            apply(image, layer, Settings(), 'new-layer', progress=lambda f: False)
        except Cancelled:
            pass
        else:
            raise AssertionError('Cancel was ignored')
        assert len(image.get_layers()) == 1 and layer.get_mask() is None
    finally:
        image.delete()


def rollback_on_error():
    image, layer = fixture()
    original = zm_gimp._metadata
    try:
        zm_gimp._metadata = lambda *a: (_ for _ in ()).throw(RuntimeError('boom'))
        for output in ('new-layer', 'layer-mask', 'channel'):
            try:
                apply(image, layer, Settings(), output)
            except RuntimeError:
                pass
            assert len(image.get_layers()) == 1 and not image.get_channels() and layer.get_mask() is None, output
    finally:
        zm_gimp._metadata = original
        image.delete()


def xcf_roundtrip():
    image, layer = fixture()
    loaded = None
    try:
        apply(image, layer, Settings(tone='shadows', degree=2), 'new-layer')
        file = Gio.File.new_for_path(str(ROOT / 'work' / 'test-mask.xcf'))
        assert Gimp.file_save(Gimp.RunMode.NONINTERACTIVE, image, file)
        loaded = Gimp.file_load(Gimp.RunMode.NONINTERACTIVE, file)
        mask = loaded.get_layers()[0].get_mask()
        assert mask is not None and mask.get_parasite(PARASITE) is not None
        dest, source, settings, meta = edit_target(loaded, [loaded.get_layers()[0]])
        assert settings.tone == 'shadows' and source.get_name() == 'Test gradient'
    finally:
        if loaded:
            loaded.delete()
        image.delete()


check('PDB registration', registered)
for precision in (Gimp.Precision.U8_NON_LINEAR, Gimp.Precision.U16_LINEAR, Gimp.Precision.FLOAT_LINEAR):
    for output in ('new-layer', 'layer-mask', 'channel', 'selection'):
        check(f'{output} / {precision.value_nick}', lambda o=output, p=precision: outputs(o, p))
check('Offset and selection clipping', offset_selection)
check('Off-canvas layer is refused', off_canvas)
check('Existing mask protection and combination', existing_mask)
check('Noninteractive PDB execution and validation', pdb_run)
check('Preview matches full-size mask', preview_matches)
check('Mask blur', blur_spreads)
check('Visible image source', visible_source)
check('Re-edit mask and channel', reedit_mask)
check('Cancel leaves the image unchanged', cancel_changes_nothing)
check('Rollback after an error', rollback_on_error)
check('XCF mask, metadata and re-edit after reload', xcf_roundtrip)
(ROOT / 'work' / 'integration.json').write_text(json.dumps(results, indent=2), encoding='utf-8')
print(f'{sum(r["pass"] for r in results)}/{len(results)} PASS')
