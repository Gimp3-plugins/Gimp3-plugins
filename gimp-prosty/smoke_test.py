"""Integration checks executed inside GIMP with a disposable profile: python run_batch.py smoke_test.py"""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import struct
import traceback
from gi.repository import Gimp, GLib

root = Path(os.environ.get('GIMP_PROSTY_ROOT') or Path.cwd())
spec = importlib.util.spec_from_file_location('simple_plugin', root / 'gimp-prosty/gimp-prosty.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
module.GimpUi.init('gimp-prosty-test')
output = root / 'test-output'
shutil.rmtree(output, ignore_errors=True)
output.mkdir()
results = {}
state = {}


def new_image(width=64, height=48):
    image = Gimp.Image.new(width, height, Gimp.ImageBaseType.RGB)
    layer = Gimp.Layer.new(image, 'Test', width, height, Gimp.ImageType.RGBA_IMAGE, 100, Gimp.LayerMode.NORMAL)
    image.insert_layer(layer, None, 0)
    layer.fill(Gimp.FillType.WHITE)
    return image


def check(name):
    def wrap(function):
        try:
            value = function()
            results[name] = True if value is None else value
        except Exception:
            results[name] = 'FAILED\n' + traceback.format_exc()
        return function
    return wrap


@check('registration')
def _():
    assert Gimp.get_pdb().procedure_exists('python-fu-gimp-prosty')
    proc = Gimp.get_pdb().lookup_procedure('python-fu-gimp-prosty')
    assert proc.create_config().find_property('run-mode')


@check('autostart_registration_and_console_guard')
def _():
    # GIMP starts PERSISTENT procedures without arguments automatically at every launch.
    assert Gimp.get_pdb().procedure_exists('extension-gimp-prosty')
    proc = Gimp.get_pdb().lookup_procedure('extension-gimp-prosty')
    assert proc.get_proc_type() == Gimp.PDBProcType.PERSISTENT, proc.get_proc_type()
    assert len(proc.get_arguments()) == 0, [a.name for a in proc.get_arguments()]
    # This check runs in gimp-console: the panel must never auto-open there.
    assert 'console' in module.parent_process_name().lower(), module.parent_process_name()
    assert not module.started_by_gimp_gui()
    assert module.gimp_main_window() is None
    assert module.mutex_name().startswith('Local\\GimpProstyPanel-')


@check('autostart_preference')
def _():
    module.save_prefs(language='de')
    assert module.autostart_enabled(), 'autostart is on by default'
    module.save_prefs(autostart=False)
    assert not module.autostart_enabled()
    assert module.load_language_preference() == 'de', 'saving one preference keeps the others'
    module.save_prefs(autostart=True, language='pl')
    assert module.autostart_enabled() and module.load_language_preference() == 'pl'


@check('empty_state')
def _():
    for image in Gimp.get_images():
        image.delete()
    state['panel'] = panel = module.SimplePanel()
    assert not panel.actions.get_sensitive()
    try:
        panel.require_image()
        raise AssertionError('require_image should fail without images')
    except module.UserMessage as exc:
        assert 'Brak otwartego obrazu' in str(exc), str(exc)


@check('languages')
def _():
    for code in module.languages():
        module.set_language(code)
        assert module._('Open Image')
    return len(module.languages())


@check('translations_pl_de_rtl')
def _():
    module.set_language('pl')
    assert module._('Open Image') not in ('', 'Open Image'), module._('Open Image')
    assert module.t('one_layer').startswith('Zaznacz')
    module.set_language('de')
    assert module._('Open Image') != 'Open Image'
    assert module.t('one_layer').startswith('Select')  # no German text: English fallback
    module.set_language('ar')
    assert module.Gtk.Widget.get_default_direction() == module.Gtk.TextDirection.RTL
    module.set_language('pl')
    assert module.Gtk.Widget.get_default_direction() == module.Gtk.TextDirection.LTR


@check('live_language_switch_and_prefs_in_gimp_profile')
def _():
    panel = state['panel']

    class Choice:
        def __init__(self, code):
            self.code = code

        def get_active_id(self):
            return self.code
    panel.change_language(Choice('de'))
    assert panel.language == 'de'
    assert module.PREFS.parent == Path(Gimp.directory())
    assert json.loads(module.PREFS.read_text(encoding='utf-8'))['language'] == 'de'
    panel.change_language(Choice('pl'))
    module.PREFS.write_text('{"language": "../../evil"}', encoding='utf-8')
    assert module.load_language_preference() == 'auto'
    module.PREFS.write_text('{"language": "pl"}', encoding='utf-8')


@check('auto_refresh_open_and_close')
def _():
    panel = state['panel']
    state['image'] = image = new_image()
    panel.poll()
    assert panel.image is not None and panel.image.get_id() == image.get_id()
    assert panel.actions.get_sensitive()
    other = new_image(10, 10)
    panel.poll()
    assert len(panel.images) == 2
    assert panel.image.get_id() == image.get_id(), 'selection must stay on the chosen image'
    panel.image = other
    other.delete()
    try:
        panel.require_image()
        raise AssertionError('closed image must be reported')
    except module.UserMessage as exc:
        assert 'zamknięty' in str(exc), str(exc)
    assert len(panel.images) == 1
    panel.busy = True
    extra = new_image(5, 5)
    panel.poll()
    assert len(panel.images) == 1, 'no refresh while a dialog is open'
    panel.busy = False
    extra.delete()
    panel.poll()
    assert panel.image.get_id() == image.get_id()


@check('guard_reports_errors')
def _():
    panel = state['panel']

    def boom():
        raise module.UserMessage('test-komunikat')
    panel.guard(boom)
    assert 'test-komunikat' in panel.status.get_text()
    assert not panel.busy


@check('single_instance')
def _():
    assert module.acquire_single_instance('Local\\GimpProstyTest')
    assert not module.acquire_single_instance('Local\\GimpProstyTest')
    module.release_single_instance()
    assert module.acquire_single_instance('Local\\GimpProstyTest')
    module.release_single_instance()


@check('rotate_flip_scale_contrast')
def _():
    panel, image = state['panel'], state['image']
    panel.image = image
    panel.edit(lambda img: img.rotate(Gimp.RotationType.DEGREES90))
    assert (image.get_width(), image.get_height()) == (48, 64)
    panel.edit(lambda img: img.flip(Gimp.OrientationType.HORIZONTAL))
    panel.edit(lambda img: img.scale(24, 32))
    panel.auto_contrast()
    assert (image.get_width(), image.get_height()) == (24, 32)


@check('png_jpg_webp_xcf_roundtrip_original_preserved')
def _():
    panel, image = state['panel'], state['image']
    for ext in ('png', 'jpg', 'webp', 'xcf'):
        target = output / ('test.' + ext)
        if ext == 'xcf':
            panel.choose_save = lambda image, target=target: str(target)
        else:
            panel.choose_export = lambda image, target=target, ext=ext: (str(target), ext, 85)
        panel.save(ext != 'xcf')
        assert target.stat().st_size > 0
        reloaded = Gimp.file_load(Gimp.RunMode.NONINTERACTIVE, module.Gio.File.new_for_path(str(target)))
        assert (reloaded.get_width(), reloaded.get_height()) == (24, 32)
        reloaded.delete()
        assert image.is_valid() and image.get_layers()[0].has_alpha()
    assert 'Zapisano' in panel.status.get_text()
    return {'xcf_dirty_after_save': image.is_dirty()}


@check('pure_helpers')
def _():
    m = module
    assert m.scaled_size('long', 1920, 4000, 3000) == (1920, 1440)
    assert m.scaled_size('long', 1920, 3000, 4000) == (1440, 1920)
    assert m.scaled_size('width', 100, 400, 300) == (100, 75)
    assert m.scaled_size('height', 150, 400, 300) == (200, 150)
    assert m.scaled_size('percent', 50, 401, 301) == (200, 150)
    assert m.scaled_size('width', 1, 4000, 10) == (1, 1)
    assert m.aspect_crop(64, 48, 1, 1) == (48, 48, 8, 0)
    assert m.aspect_crop(48, 64, 16, 9) == (48, 27, 0, 18)
    assert m.aspect_crop(1600, 900, 16, 9) == (1600, 900, 0, 0)
    assert m.format_for('a/b.JPEG') == 'jpg' and m.format_for('x.webp') == 'webp' and m.format_for('x.tif') is None
    assert m.with_extension('photo.jpg', 'png') == 'photo.png'
    assert m.with_extension('photo', 'webp') == 'photo.webp'
    assert m.with_extension('my.holiday', 'png') == 'my.holiday.png'
    taken = output / 'taken.png'
    taken.write_bytes(b'x')
    assert m.unique_path(taken).name == 'taken (2).png'
    assert m.unique_path(output / 'free.png').name == 'free.png'


@check('default_names_from_source_file')
def _():
    loaded = Gimp.file_load(Gimp.RunMode.NONINTERACTIVE, module.Gio.File.new_for_path(str(output / 'test.png')))
    try:
        assert module.source_file(loaded) == output / 'test.png', module.source_file(loaded)
        assert module.default_stem(loaded) == 'test'
    finally:
        loaded.delete()
    fresh = new_image(4, 4)
    try:
        assert module.source_file(fresh) is None
        assert module.default_stem(fresh)  # "[Untitled]" etc. becomes a safe file name
        assert not any(c in module.default_stem(fresh) for c in '[]')
    finally:
        fresh.delete()


@check('export_quality_changes_size')
def _():
    image = new_image(200, 200)
    try:
        layer = image.get_layers()[0]
        Gimp.context_set_default_colors()  # black foreground
        image.select_ellipse(Gimp.ChannelOps.REPLACE, 20, 20, 150, 120)
        layer.edit_fill(Gimp.FillType.FOREGROUND)
        Gimp.Selection.none(image)
        sizes = {}
        for quality in (10, 95):
            target = output / f'quality-{quality}.jpg'
            module.export_image(image, target, 'jpg', quality)
            sizes[quality] = target.stat().st_size
        assert sizes[10] < sizes[95], sizes
        return sizes
    finally:
        image.delete()


@check('crop_ratio_and_corrections')
def _():
    panel = state['panel']
    image = new_image(64, 48)
    try:
        panel.poll()
        panel.image = image
        panel.crop_to(1, 1)
        assert (image.get_width(), image.get_height()) == (48, 48)
        panel.crop_to(1, 1)
        assert 'te proporcje' in panel.status.get_text()
        panel.swap.set_active(True)
        assert panel.ratio_buttons[3][0].get_label() == '9:16'
        panel.crop_to(16, 9)
        assert (image.get_width(), image.get_height()) == (27, 48), (image.get_width(), image.get_height())
        panel.swap.set_active(False)
        panel.apply_scale(54, 96)
        assert (image.get_width(), image.get_height()) == (54, 96)
        try:
            panel.apply_scale(40000, 10)
            raise AssertionError('oversized scale must be refused')
        except module.UserMessage:
            pass
        layer = image.get_layers()[0]
        before = tuple(layer.get_pixel(5, 5).get_rgba())
        panel.apply_brightness_contrast(-50, 20)
        assert tuple(layer.get_pixel(5, 5).get_rgba()) != before, 'brightness must change pixels'
        panel.black_white()
        panel.sharpen()
        assert panel.status.get_text().startswith('Gotowe'), panel.status.get_text()
        group = Gimp.GroupLayer.new(image, 'G')
        image.insert_layer(group, None, 0)
        image.set_selected_layers([group])
        panel.guard(panel.auto_contrast)
        assert 'jedną warstwę' in panel.status.get_text(), panel.status.get_text()
        image.set_selected_layers([layer])
    finally:
        image.delete()
        panel.poll()


@check('batch_folder')
def _():
    source = output / 'batch-in'
    source.mkdir()
    for name, size in (('a', (300, 200)), ('b', (40, 80))):
        image = new_image(*size)
        module.export_image(image, source / f'{name}.png', 'png')
        image.delete()
    (source / 'notes.txt').write_text('not an image', encoding='utf-8')
    (source / 'broken.jpg').write_bytes(b'not a jpeg')
    files = module.batch_files(source)
    assert [p.name for p in files] == ['a.png', 'b.png', 'broken.jpg'], files
    seen = []
    done, errors = module.batch_process(files, source / module.OUT_SUBDIR, 'jpg', 80, 100,
                                        on_progress=lambda i, n, p: seen.append(p.name))
    assert done == 2 and len(errors) == 1 and errors[0].startswith('broken.jpg'), (done, errors)
    assert seen == ['a.png', 'b.png', 'broken.jpg']
    out = source / module.OUT_SUBDIR
    a = Gimp.file_load(Gimp.RunMode.NONINTERACTIVE, module.Gio.File.new_for_path(str(out / 'a.jpg')))
    assert (a.get_width(), a.get_height()) == (100, 67), (a.get_width(), a.get_height())
    a.delete()
    b = Gimp.file_load(Gimp.RunMode.NONINTERACTIVE, module.Gio.File.new_for_path(str(out / 'b.jpg')))
    assert (b.get_width(), b.get_height()) == (40, 80), 'small images are never enlarged'
    b.delete()
    # A second run never overwrites earlier results; cancelling stops early.
    done, errors = module.batch_process(files[:2], out, 'jpg', 80, 0)
    assert (out / 'a (2).jpg').is_file() and done == 2
    done, errors = module.batch_process(files, out, 'png', 80, 0, cancelled=lambda: True)
    assert done == 0 and not errors
    assert (source / 'a.png').is_file(), 'originals stay'
    before = len(Gimp.get_images())
    module.batch_process(files[:1], out, 'webp', 50, 0)
    assert len(Gimp.get_images()) == before, 'batch must not leak images'


def write_rotated_jpeg(path, width=40, height=20):
    """A JPEG stored lying on its side with EXIF orientation 6, as phones write portrait photos."""
    image = new_image(width, height)
    module.export_image(image, path, 'jpg', 90)
    image.delete()
    data = path.read_bytes()
    tiff = b'II*\x00' + struct.pack('<IHHHIHHI', 8, 1, 0x112, 3, 1, 6, 0, 0)
    segment = b'Exif\x00\x00' + tiff
    path.write_bytes(data[:2] + b'\xff\xe1' + struct.pack('>H', len(segment) + 2) + segment + data[2:])


def size_of(path):
    image = Gimp.file_load(Gimp.RunMode.NONINTERACTIVE, module.Gio.File.new_for_path(str(path)))
    try:
        return image.get_width(), image.get_height()
    finally:
        image.delete()


@check('exif_orientation_applied_on_open_and_batch')
def _():
    folder = output / 'exif'
    folder.mkdir()
    write_rotated_jpeg(folder / 'phone.jpg')
    image = module.load_image(folder / 'phone.jpg')
    assert (image.get_width(), image.get_height()) == (20, 40), (image.get_width(), image.get_height())
    image.delete()
    done, errors = module.batch_process([folder / 'phone.jpg'], folder / 'out', 'jpg', 90, 0)
    assert done == 1 and not errors, errors
    assert size_of(folder / 'out' / 'phone.jpg') == (20, 40), size_of(folder / 'out' / 'phone.jpg')


@check('batch_unwritable_target_is_a_message')
def _():
    blocker = output / 'blocker'
    blocker.write_text('a file where a folder should be', encoding='utf-8')
    try:
        module.batch_process([], blocker / 'sub', 'jpg', 80, 0)
        raise AssertionError('must fail')
    except module.UserMessage as exc:
        assert 'folder' in str(exc).lower(), str(exc)
    try:
        module.batch_files(output / 'does-not-exist')
        raise AssertionError('must fail')
    except module.UserMessage:
        pass


def pixel(layer, x=2, y=2):
    return tuple(layer.get_pixel(x, y).get_rgba())


def grey_image(width=60, height=40):
    image = new_image(width, height)
    Gimp.context_set_foreground(module.Gegl.Color.new('#808080'))
    image.get_layers()[0].edit_fill(Gimp.FillType.FOREGROUND)
    return image


@check('inscribed_size_and_names')
def _():
    m = module
    assert m.inscribed_size(400, 300, 0) == (400, 300)
    assert m.inscribed_size(400, 300, 90) == (300, 400)
    w, h = m.inscribed_size(400, 300, 5)
    assert 350 < w < 400 and 250 < h < 300, (w, h)
    assert m.inscribed_size(400, 300, -5) == (w, h)
    assert m.output_name('', 'foto', 0, 5) == 'foto'
    assert m.output_name('{name}-web', 'foto', 0, 5) == 'foto-web'
    assert m.output_name('wakacje-{n}', 'foto', 4, 5) == 'wakacje-005'
    assert m.output_name('a/b:{n}', 'foto', 0, 1500) == 'a_b_0001'


@check('straighten_and_crop_to_selection')
def _():
    image = new_image(400, 300)
    try:
        module.straighten(image, 5, crop=True)
        assert (image.get_width(), image.get_height()) == module.inscribed_size(400, 300, 5)
        layer = image.get_layers()[0]
        _ok, ox, oy = layer.get_offsets()
        for x, y in ((1, 1), (image.get_width() - 2, image.get_height() - 2)):
            assert pixel(layer, x - ox, y - oy)[3] > 0.9, 'no empty corners'
        size = (image.get_width(), image.get_height())
        module.straighten(image, 10, crop=False)
        assert image.get_width() > size[0] and image.get_height() > size[1]
        try:
            module.crop_to_selection(image)
            raise AssertionError('needs a selection')
        except module.UserMessage:
            pass
        image.select_rectangle(Gimp.ChannelOps.REPLACE, 10, 20, 100, 50)
        module.crop_to_selection(image)
        assert (image.get_width(), image.get_height()) == (100, 50)
    finally:
        image.delete()


@check('saturation_temperature_blur')
def _():
    image = grey_image()
    try:
        layer = image.get_layers()[0]
        module.adjust_colors(layer, saturation=0, warmth=60)
        r, g, b, a = pixel(layer)
        assert r > b + 0.02, ('warmer means more red', r, b)
        module.adjust_colors(layer, saturation=-100, warmth=0)
        r, g, b, a = pixel(layer)
        assert abs(r - b) < 0.02, ('no saturation', r, g, b)
        Gimp.context_set_default_colors()
        image.select_rectangle(Gimp.ChannelOps.REPLACE, 0, 0, 30, 40)
        layer.edit_fill(Gimp.FillType.FOREGROUND)
        Gimp.Selection.none(image)
        before = pixel(layer, 31, 20)
        module.blur(layer, 6)
        assert pixel(layer, 31, 20)[0] < before[0] - 0.05
    finally:
        image.delete()


@check('background_removal')
def _():
    for keep, expected in ((False, (False, True)), (True, (True, False))):
        image = new_image(40, 40)
        try:
            layer = image.get_layers()[0]
            try:
                module.remove_background(image, layer, keep)
                raise AssertionError('needs a selection')
            except module.UserMessage:
                pass
            image.select_rectangle(Gimp.ChannelOps.REPLACE, 0, 0, 20, 40)
            module.remove_background(image, layer, keep, feather=0)
            visible = (pixel(layer, 5, 5)[3] > 0.5, pixel(layer, 35, 5)[3] > 0.5)
            assert visible == expected, (keep, visible)
            assert Gimp.Selection.bounds(image).x2 == 20, 'selection stays'
            assert not image.get_channels()
        finally:
            image.delete()


@check('watermark_text_and_logo')
def _():
    image = grey_image(600, 400)
    try:
        layer = module.add_watermark(image, {'text': 'Test', 'position': 'br', 'size': 30, 'opacity': 80})
        _ok, x, y = layer.get_offsets()
        assert 150 <= layer.get_width() <= 210, layer.get_width()
        assert x + layer.get_width() <= 600 and x > 300 and y > 200, (x, y)
        assert round(layer.get_opacity()) == 80
        logo = new_image(100, 50)
        module.export_image(logo, output / 'logo.png', 'png')
        logo.delete()
        mark = module.add_watermark(image, {'logo': str(output / 'logo.png'), 'position': 'tl', 'size': 10})
        assert (mark.get_width(), mark.get_height()) == (60, 30), (mark.get_width(), mark.get_height())
        assert mark.get_offsets()[1] < 20
        for bad in ({}, {'logo': str(output / 'missing.png')}):
            try:
                module.add_watermark(image, bad)
                raise AssertionError(bad)
            except module.UserMessage:
                pass
    finally:
        image.delete()


@check('strip_metadata_presets_and_batch_options')
def _():
    folder = output / 'meta'
    folder.mkdir()
    write_rotated_jpeg(folder / 'phone.jpg', 3000, 2000)
    image = module.load_image(folder / 'phone.jpg')
    try:
        module.export_image(image, folder / 'keep.jpg', 'jpg', 90)
        module.export_image(image, folder / 'clean.jpg', 'jpg', 90, strip=True)
        assert b'Exif\x00' in (folder / 'keep.jpg').read_bytes()
        assert b'Exif\x00' not in (folder / 'clean.jpg').read_bytes()
        for key, size in (('instagram', (1080, 1350)), ('square', (1080, 1080)), ('email', (853, 1280))):
            target = folder / f'{key}.jpg'
            module.export_preset(image, key, target)
            assert size_of(target) == size, (key, size_of(target))
        assert (image.get_width(), image.get_height()) == (2000, 3000), 'the original image is untouched'
    finally:
        image.delete()
    before = len(Gimp.get_images())
    done, errors = module.batch_process([folder / 'phone.jpg'], folder / 'out', 'jpg', 80, 300, pattern='trip-{n}',
                                        strip=True, watermark={'text': 'Test', 'size': 30})
    assert done == 1 and not errors, errors
    assert len(Gimp.get_images()) == before
    result = folder / 'out' / 'trip-001.jpg'
    assert b'Exif\x00' not in result.read_bytes() and size_of(result) == (200, 300)


@check('tool_names')
def _():
    for name in module.gp_layout.ALL_TOOLS:
        assert module.tool_label(name) != name, name


@check('feature_dialogs_open_and_cancel')
def _():
    panel = state['panel']
    image = new_image(40, 30)
    run, seen = module.Gtk.Dialog.run, []
    module.Gtk.Dialog.run = lambda dialog: seen.append(dialog.get_title()) or module.Gtk.ResponseType.CANCEL
    try:
        panel.poll()
        panel.image = image
        image.select_rectangle(Gimp.ChannelOps.REPLACE, 0, 0, 10, 10)
        for action in (panel.straighten_dialog, panel.colors_dialog, panel.blur_dialog, panel.background_dialog,
                       panel.watermark_dialog, panel.preset_dialog, panel.choose_tools, panel.batch,
                       panel.resize, panel.brightness_contrast):
            action()
        assert len(seen) == 10, seen
    finally:
        module.Gtk.Dialog.run = run
        image.delete()
        panel.poll()


@check('interface_mode_switch')
def _():
    panel = state['panel']
    assert panel.layout is module.gp_layout
    assert module.gp_layout.current_mode(panel.profile) in ('simple', 'full')

    class FakeProfile:
        mode, pending, scheduled = 'simple', None, []

        def current_mode(self, profile):
            return self.mode

        def pending_mode(self, profile):
            return self.pending

        def schedule(self, mode, restart=False, profile=None, tools=None):
            self.scheduled.append((mode, restart))
            self.tools = tools
            self.pending = mode

        def cancel_pending(self, profile):
            self.pending = None
    fake = FakeProfile()
    panel.layout = fake  # never schedule a real change from a test
    quits = []
    panel.quit_gimp = lambda: quits.append(True)  # never close the test GIMP
    panel.update_mode()
    assert 'prosty' in panel.mode_label.get_text() and 'pełny' in panel.mode_button.get_label()
    panel.ask_switch = lambda: None  # dialog cancelled
    panel.toggle_mode()
    assert fake.scheduled == [] and not quits
    panel.ask_switch = lambda: 'later'
    panel.toggle_mode()
    assert fake.scheduled == [('full', False)] and not quits
    assert 'po zamknięciu' in panel.mode_label.get_text()
    assert 'Anuluj' in panel.mode_button.get_label()
    # A second click on the same button must not silently cancel the planned switch.
    panel.confirm = lambda text: False
    panel.toggle_mode()
    assert fake.pending == 'full', 'cancelling needs confirmation'
    panel.confirm = lambda text: True
    panel.toggle_mode()
    assert fake.pending is None and 'Anulowano' in panel.status.get_text()
    panel.ask_switch = lambda: 'now'
    panel.toggle_mode()
    assert fake.scheduled[-1] == ('full', True) and quits == [True], 'close and restart GIMP right away'
    fake.pending = None
    panel.ask_switch = lambda: 'later'
    panel.request_layout('simple', tools=['crop', 'text'])
    assert fake.scheduled[-1] == ('simple', False) and fake.tools == ['crop', 'text']
    fake.pending = None
    panel.repair_layout()
    assert fake.scheduled[-1] == ('default', False) and 'domyślny' in panel.mode_label.get_text().lower()
    fake.pending = None
    proc = Gimp.get_pdb().lookup_procedure('gimp-quit')
    assert proc is not None and proc.create_config().find_property('force')
    panel.layout = None
    panel.update_mode()
    assert not panel.mode_button.get_visible()
    assert panel.autostart.get_active() == module.autostart_enabled()
    panel.autostart.set_active(False)
    assert not module.autostart_enabled() and 'nie będzie' in panel.status.get_text()
    panel.autostart.set_active(True)
    assert module.autostart_enabled()


# cleanup and report
image = state.get('image')
if image and image.is_valid():
    image.delete()
panel = state.get('panel')
if panel:
    GLib.idle_add(lambda: panel.window.destroy())
    module.Gtk.main()
results['passed'] = all(value is not False and not str(value).startswith('FAILED') for value in results.values())
(root / 'test-results.json').write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')
