"""Image operations added in 1.1: straighten, colours, blur, background, watermark."""
import math
from pathlib import Path
import gi
gi.require_version('Gimp', '3.0')
gi.require_version('Gegl', '0.4')
from gi.repository import Gimp, Gio, Gegl

from gp_text import UserMessage, t

POSITIONS = ('tl', 'tc', 'tr', 'cl', 'cc', 'cr', 'bl', 'bc', 'br')
PRESETS = {  # key: (crop ratio or None, longer side, format, quality)
    'instagram': ((4, 5), 1350, 'jpg', 90),
    'square': ((1, 1), 1080, 'jpg', 90),
    'story': ((9, 16), 1920, 'jpg', 90),
    'facebook': (None, 2048, 'jpg', 85),
    'email': (None, 1280, 'jpg', 75),
    'web': (None, 1920, 'webp', 82),
}


def inscribed_size(width, height, degrees):
    """Largest upright rectangle inside a width x height rectangle rotated by `degrees`."""
    angle = math.radians(degrees)
    sin, cos = abs(math.sin(angle)), abs(math.cos(angle))
    long_side, short_side = max(width, height), min(width, height)
    if short_side <= 2 * sin * cos * long_side or abs(sin - cos) < 1e-10:
        half = 0.5 * short_side
        new_width, new_height = (half / sin, half / cos) if width >= height else (half / cos, half / sin)
    else:
        scale = cos * cos - sin * sin
        new_width, new_height = (width * cos - height * sin) / scale, (height * cos - width * sin) / scale
    return max(1, int(new_width + 1e-6)), max(1, int(new_height + 1e-6))


def require_color(layer):
    if layer.is_indexed() or layer.is_gray():
        raise UserMessage(t('needs_color'))


def straighten(image, degrees, crop=True):
    """Rotate the whole picture clockwise by any angle; optionally cut off the empty corners."""
    width, height = image.get_width(), image.get_height()
    Gimp.Selection.none(image)  # otherwise only the selected pixels would turn
    Gimp.context_push()
    try:
        Gimp.context_set_transform_resize(Gimp.TransformResize.ADJUST)
        for layer in image.get_layers():
            layer.transform_rotate(math.radians(degrees), False, width / 2, height / 2)
    finally:
        Gimp.context_pop()
    if crop:
        new_width, new_height = inscribed_size(width, height, degrees)
        image.crop(new_width, new_height, (width - new_width) // 2, (height - new_height) // 2)
    else:
        image.resize_to_layers()


def selection_bounds(image):
    bounds = Gimp.Selection.bounds(image)
    if not bounds.non_empty:
        raise UserMessage(t('no_selection'))
    return bounds


def crop_to_selection(image):
    b = selection_bounds(image)
    image.crop(b.x2 - b.x1, b.y2 - b.y1, b.x1, b.y1)


def apply_filter(layer, operation, name, values):
    effect = Gimp.DrawableFilter.new(layer, operation, name)
    config = effect.get_config()
    for key, value in values.items():
        config.set_property(key, value)
    effect.update()
    layer.merge_filter(effect)


def adjust_colors(layer, saturation=0, warmth=0):
    """saturation and warmth are -100..100; positive warmth gives warmer colours."""
    require_color(layer)
    if saturation:
        layer.hue_saturation(Gimp.HueRange.ALL, 0.0, 0.0, float(saturation), 0.0)
    if warmth:
        apply_filter(layer, 'gegl:color-temperature', t('warmth'),
                     {'original-temperature': 6500.0, 'intended-temperature': 6500.0 + warmth * 30.0})


def blur(layer, radius):
    if layer.is_indexed():
        raise UserMessage(t('needs_rgb'))
    apply_filter(layer, 'gegl:gaussian-blur', t('blur'), {'std-dev-x': float(radius), 'std-dev-y': float(radius)})


def remove_background(image, layer, keep_selection, feather=1):
    """Make the selected area (or everything but it) transparent; the selection itself stays."""
    selection_bounds(image)
    saved = Gimp.Selection.save(image)
    try:
        layer.add_alpha()
        if keep_selection:
            Gimp.Selection.invert(image)
        if feather:
            Gimp.Selection.feather(image, float(feather))
        layer.edit_clear()
    finally:
        image.select_item(Gimp.ChannelOps.REPLACE, saved)
        image.remove_channel(saved)
        image.set_selected_layers([layer])


def add_watermark(image, options):
    """Add a text or logo layer. options: text or logo, position, size (% of width), opacity, color."""
    text = (options.get('text') or '').strip()
    logo = options.get('logo') or ''
    if not text and not logo:
        raise UserMessage(t('watermark_empty'))
    if logo and not Path(logo).is_file():
        raise UserMessage(t('open_failed', logo))
    if image.get_base_type() == Gimp.ImageBaseType.INDEXED:
        raise UserMessage(t('needs_rgb'))
    width, height = image.get_width(), image.get_height()
    target = max(1, round(width * options.get('size', 25) / 100))
    if logo:
        layer = Gimp.file_load_layer(Gimp.RunMode.NONINTERACTIVE, image, Gio.File.new_for_path(logo))
        image.insert_layer(layer, None, 0)
        layer.scale(target, max(1, round(layer.get_height() * target / layer.get_width())), False)
    else:
        layer = Gimp.TextLayer.new(image, text, Gimp.context_get_font(), 100.0, Gimp.Unit.pixel())
        image.insert_layer(layer, None, 0)
        layer.set_font_size(max(1.0, 100.0 * target / layer.get_width()), Gimp.Unit.pixel())
        layer.set_color(Gegl.Color.new(options.get('color') or 'white'))
    margin = round(min(width, height) * 0.02)
    position = options.get('position') if options.get('position') in POSITIONS else 'br'
    free_x, free_y = width - layer.get_width(), height - layer.get_height()
    x = {'l': margin, 'c': free_x // 2, 'r': free_x - margin}[position[1]]
    y = {'t': margin, 'c': free_y // 2, 'b': free_y - margin}[position[0]]
    layer.set_offsets(x, y)
    layer.set_opacity(float(options.get('opacity', 60)))
    return layer
