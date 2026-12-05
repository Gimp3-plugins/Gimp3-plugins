"""Preferences, image operations and batch processing (no windows here)."""
import json
import math
from pathlib import Path
import gi
gi.require_version('Gimp', '3.0')
gi.require_version('GimpUi', '3.0')
gi.require_version('Gtk', '3.0')
gi.require_version('Gegl', '0.4')
from gi.repository import Gimp, GLib, Gio, Gegl

from gp_features import PRESETS, add_watermark
from gp_text import UserMessage, _, t, languages

PREFS = Path(Gimp.directory()) / 'gimp-prosty-language.json'
LEGACY_PREFS = Path(GLib.get_user_config_dir()) / 'gimp-prosty-language.json'
MAX_SIDE = 30000

EXPORT_FORMATS = {  # key: (label, PDB procedure, accepted suffixes)
    'png': ('PNG', 'file-png-export', ('png',)),
    'jpg': ('JPG', 'file-jpeg-export', ('jpg', 'jpeg')),
    'webp': ('WebP', 'file-webp-export', ('webp',)),
}
OUT_SUBDIR = 'GIMP Prosty'
RATIOS = ((1, 1), (4, 5), (3, 2), (16, 9))
SCALE_PRESETS = (('long', 1920), ('long', 1280), ('long', 1080), ('percent', 50))
IMAGE_SUFFIXES = ('.jpg', '.jpeg', '.png', '.webp', '.gif', '.bmp', '.tif', '.tiff', '.heic', '.heif', '.avif',
                  '.xcf', '.psd', '.ico', '.svg')
INVALID_NAME_CHARS = '<>:"/\\|?*[]'


def scaled_size(mode, value, width, height):
    """New (width, height) keeping proportions; mode is long, width, height or percent."""
    if mode == 'width':
        return max(1, int(value)), max(1, round(height * value / width))
    if mode == 'height':
        return max(1, round(width * value / height)), max(1, int(value))
    factor = value / max(width, height) if mode == 'long' else value / 100
    return max(1, round(width * factor)), max(1, round(height * factor))


def aspect_crop(width, height, a, b):
    """Largest centred (width, height, x, y) crop with proportions a:b."""
    if width * b > height * a:
        new_width, new_height = max(1, round(height * a / b)), height
    else:
        new_width, new_height = width, max(1, round(width * b / a))
    return new_width, new_height, (width - new_width) // 2, (height - new_height) // 2


def format_for(filename):
    suffix = Path(filename).suffix.lower().lstrip('.')
    return next((key for key, (_label, _proc, suffixes) in EXPORT_FORMATS.items() if suffix in suffixes), None)


def with_extension(name, extension):
    known = {s for (_label, _proc, suffixes) in EXPORT_FORMATS.values() for s in suffixes} | {'xcf'}
    stem, dot, suffix = name.rpartition('.')
    base = stem if dot and suffix.lower() in known else name
    return f'{base}.{extension}'


def unique_path(path):
    """`path`, or `name (2).ext` etc. when it exists, so nothing is ever overwritten."""
    path = Path(path)
    counter = 2
    candidate = path
    while candidate.exists():
        candidate = path.with_name(f'{path.stem} ({counter}){path.suffix}')
        counter += 1
    return candidate


def source_file(image):
    """The file the image came from or was last written to (None for a new image)."""
    for getter in ('get_exported_file', 'get_xcf_file', 'get_imported_file', 'get_file'):
        gfile = getattr(image, getter)()
        if gfile is not None and gfile.get_path():
            return Path(gfile.get_path())
    return None


def default_stem(image):
    source = source_file(image)
    name = source.stem if source else Path(image.get_name()).stem
    name = ''.join('_' if c in INVALID_NAME_CHARS else c for c in name).strip(' ._')
    return name or 'image'


def export_image(image, path, fmt, quality=90, duplicate=True, strip=False):
    """Export through GIMP's own exporter. A duplicate is used so the project is never flattened."""
    target = image.duplicate() if duplicate else image
    try:
        proc = Gimp.get_pdb().lookup_procedure(EXPORT_FORMATS[fmt][1])
        config = proc.create_config()
        config.set_property('run-mode', Gimp.RunMode.NONINTERACTIVE)
        config.set_property('image', target)
        config.set_property('file', Gio.File.new_for_path(str(path)))
        if fmt == 'jpg':
            config.set_property('quality', quality / 100)
        elif fmt == 'webp':
            config.set_property('quality', float(quality))
        if strip:  # location, camera and author data
            for name in ('include-exif', 'include-iptc', 'include-xmp', 'include-thumbnail', 'include-comment'):
                if config.find_property(name):
                    config.set_property(name, False)
        result = proc.run(config)
        if result.index(0) != Gimp.PDBStatusType.SUCCESS:
            raise UserMessage(t('failed', _('Export Image') + ' ' + str(path)))
    finally:
        if duplicate:
            target.delete()


def read_prefs(path=None):
    try:
        data = json.loads((path or PREFS).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save_prefs(**changes):
    """Update some preferences and keep the others."""
    data = read_prefs()
    data.update(changes)
    try:
        PREFS.write_text(json.dumps(data), encoding='utf-8')
    except OSError:
        pass


def load_language_preference():
    for path in (PREFS, LEGACY_PREFS):  # LEGACY_PREFS: location used by the first version
        code = read_prefs(path).get('language')
        if isinstance(code, str):
            return code if code == 'auto' or code in languages() else 'auto'
    return 'auto'


def autostart_enabled():
    return read_prefs().get('autostart', True) is not False


def batch_files(folder):
    try:
        return sorted((p for p in Path(folder).iterdir() if p.is_file() and p.suffix.lower() in IMAGE_SUFFIXES),
                      key=lambda p: p.name.lower())
    except OSError as exc:
        raise UserMessage(t('folder_unreadable', folder, exc.strerror or exc))


def load_image(path):
    """Open a file the way GIMP's own Open does: photos stored sideways (EXIF) are turned upright."""
    image = Gimp.file_load(Gimp.RunMode.NONINTERACTIVE, Gio.File.new_for_path(str(path)))
    if image:
        image.policy_rotate(False)
    return image


def output_name(pattern, stem, index, total):
    """File name (without extension) for the `index`-th file; {name} is the original, {n} a number."""
    number = str(index + 1).zfill(max(3, len(str(total))))
    name = (pattern or '{name}').replace('{n}', number).replace('{name}', '\0')
    name = ''.join('_' if c in INVALID_NAME_CHARS else c for c in name).replace('\0', stem)
    return name.strip(' .') or stem


def process_file(path, out_dir, fmt, quality, long_side, name=None, strip=False, watermark=None):
    """Load, optionally shrink and sign, and export one file. The original file is never modified."""
    image = load_image(path)
    try:
        width, height = image.get_width(), image.get_height()
        if long_side and max(width, height) > long_side:
            image.scale(*scaled_size('long', long_side, width, height))
        if watermark:
            add_watermark(image, watermark)
        target = unique_path(Path(out_dir) / f'{name or Path(path).stem}.{fmt}')
        export_image(image, target, fmt, quality, duplicate=False, strip=strip)
        return target
    finally:
        image.delete()


def export_preset(image, key, path, strip=True):
    """Crop, shrink (never enlarge) and export a copy of `image` for a given use."""
    ratio, long_side, fmt, quality = PRESETS[key]
    copy = image.duplicate()
    try:
        if ratio:
            copy.crop(*aspect_crop(copy.get_width(), copy.get_height(), *ratio))
        width, height = copy.get_width(), copy.get_height()
        if max(width, height) > long_side:
            copy.scale(*scaled_size('long', long_side, width, height))
        export_image(copy, path, fmt, quality, duplicate=False, strip=strip)
    finally:
        copy.delete()


def batch_process(files, out_dir, fmt, quality, long_side, on_progress=None, cancelled=lambda: False,
                  pattern='', strip=False, watermark=None):
    """Process `files`; returns (number done, list of 'name: problem')."""
    try:
        Path(out_dir).mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise UserMessage(t('folder_unwritable', out_dir, exc.strerror or exc))
    done, errors = 0, []
    for index, path in enumerate(files):
        if cancelled():
            break
        if on_progress:
            on_progress(index, len(files), path)
        try:
            name = output_name(pattern, Path(path).stem, index, len(files))
            process_file(path, out_dir, fmt, quality, long_side, name, strip, watermark)
            done += 1
        except GLib.Error as exc:
            errors.append(f'{Path(path).name}: {exc.message}')
        except Exception as exc:
            errors.append(f'{Path(path).name}: {exc}')
    return done, errors
