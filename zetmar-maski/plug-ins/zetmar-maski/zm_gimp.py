"""GIMP 3 adapter. SPDX-License-Identifier: MIT."""
from array import array
from operator import mul

import gi

gi.require_version('Gimp', '3.0')
gi.require_version('Gegl', '0.4')
from gi.repository import Gegl, Gimp  # noqa: E402

from zm_core import FORMAT, PARASITE, Engine, dumps, load_document  # noqa: E402
from zm_i18n import _  # noqa: E402

MASK = 'Y float'
CHUNK = 65536


class Cancelled(Exception):
    """The user stopped the computation; the image was not changed."""


def target(image, drawables):
    if image.get_base_type() != Gimp.ImageBaseType.RGB:
        raise ValueError(_('Zmień tryb obrazu na RGB: Obraz → Tryb → RGB.'))
    if len(drawables) != 1 or not drawables[0].is_layer() or drawables[0].is_group():
        raise ValueError(_('Zaznacz dokładnie jedną warstwę ze zdjęciem (nie grupę, maskę ani kanał).'))
    return drawables[0]


def _rect(x, y, w, h):
    return Gegl.Rectangle.new(x, y, w, h)


def _offsets(drawable):
    if drawable.is_channel() and not drawable.is_layer_mask():
        return 0, 0
    _, ox, oy = drawable.get_offsets()
    return ox, oy


def _overlap(a, b):
    """Intersection of two (x, y, w, h) rectangles, or None."""
    x0, y0 = max(a[0], b[0]), max(a[1], b[1])
    x1, y1 = min(a[0] + a[2], b[0] + b[2]), min(a[1] + a[3], b[1] + b[3])
    return (x0, y0, x1 - x0, y1 - y0) if x1 > x0 and y1 > y0 else None


def _geometry(drawable):
    return (*_offsets(drawable), drawable.get_width(), drawable.get_height())


class Source:
    """Pixels used to compute the mask: the layer itself, or a temporary copy of the visible image."""

    def __init__(self, image, layer, source='layer'):
        self.temporary = source == 'visible'
        self.drawable = Gimp.Layer.new_from_visible(image, image, 'zetmar-maski-visible') if self.temporary else layer
        self.geometry = _geometry(self.drawable)
        self.buffer = self.drawable.get_buffer()

    def close(self):
        if self.temporary:
            self.drawable.delete()
            self.temporary = False

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def selection_bytes(image, geometry, x, y, w, h, scale=1.):
    if Gimp.Selection.is_empty(image):
        return None
    ox, oy = geometry[:2]
    rect = _rect(x + round(ox * scale), y + round(oy * scale), w, h)
    return image.get_selection().get_buffer().get(rect, scale, MASK, Gegl.AbyssPolicy.NONE)


def blur_buffer(buffer, radius):
    """Gaussian blur of a mask buffer (std-dev in px), edges clamped."""
    extent = buffer.get_extent()
    out = Gegl.Buffer.new(MASK, extent.x, extent.y, extent.width, extent.height)
    graph = Gegl.Node()
    src = graph.create_child('gegl:buffer-source')
    src.set_property('buffer', buffer)
    blur = graph.create_child('gegl:gaussian-blur')
    blur.set_property('std-dev-x', float(radius))
    blur.set_property('std-dev-y', float(radius))
    blur.set_property('abyss-policy', 'clamp')
    sink = graph.create_child('gegl:write-buffer')
    sink.set_property('buffer', out)
    src.link(blur)
    blur.link(sink)
    sink.process()
    return out


def preview(image, layer, source='layer', size=640):
    """Downscaled R'G'B'A u16 pixels, selection and size for the dialog."""
    with Source(image, layer, source) as src:
        width, height = src.geometry[2:]
        scale = min(1., size / max(width, height))
        w, h = max(1, int(width * scale)), max(1, int(height * scale))
        rgba = src.buffer.get(_rect(0, 0, w, h), scale, FORMAT, Gegl.AbyssPolicy.NONE)
        return rgba, selection_bytes(image, src.geometry, 0, 0, w, h, scale), w, h, scale


def preview_mask(settings, rgba, selection, w, h, scale):
    """Mask for the preview, using the same steps as the full-size result."""
    engine = Engine(settings)
    if not settings.blur:
        return engine.mask(rgba, selection)
    buf = Gegl.Buffer.new(MASK, 0, 0, w, h)
    buf.set(_rect(0, 0, w, h), MASK, engine.mask(rgba, finish=False))
    blurred = blur_buffer(buf, settings.blur * scale).get(_rect(0, 0, w, h), 1., MASK, Gegl.AbyssPolicy.CLAMP)
    return engine.finish(blurred, rgba, selection)


def compute(image, src, settings, report=None):
    """Full-size mask in source coordinates, computed before any change to the image."""
    sx, sy, w, h = src.geometry
    engine = Engine(settings)
    scratch = Gegl.Buffer.new(MASK, 0, 0, w, h)
    rows = max(1, CHUNK // w)
    passes = 2 if settings.blur else 1
    use_selection = settings.selection

    def strips(n):
        for y in range(0, h, rows):
            rect = _rect(0, y, w, min(rows, h - y))
            yield rect
            if report:
                report((n + (y + rect.height) / h) / passes)

    for rect in strips(0):
        rgba = src.buffer.get(rect, 1., FORMAT, Gegl.AbyssPolicy.NONE)
        if settings.blur:
            scratch.set(rect, MASK, engine.mask(rgba, finish=False))
        else:
            sel = selection_bytes(image, src.geometry, 0, rect.y, w, rect.height) if use_selection else None
            scratch.set(rect, MASK, engine.mask(rgba, sel))
    if settings.blur:
        scratch.flush()
        blurred = blur_buffer(scratch, settings.blur)
        for rect in strips(1):
            rgba = src.buffer.get(rect, 1., FORMAT, Gegl.AbyssPolicy.NONE)
            sel = selection_bytes(image, src.geometry, 0, rect.y, w, rect.height) if use_selection else None
            data = blurred.get(rect, 1., MASK, Gegl.AbyssPolicy.CLAMP)
            scratch.set(rect, MASK, engine.finish(data, rgba, sel))
    scratch.flush()
    return scratch


def write(scratch, geometry, dest, multiply=None):
    """Replace dest's pixels with the mask, mapped through image coordinates.
    Pixels outside the source become 0. multiply: optional drawable multiplied in."""
    sx, sy, sw, sh = geometry
    dx, dy, dw, dh = _geometry(dest)
    buf = dest.get_buffer()
    rows = max(1, CHUNK // dw)
    for y in range(0, dh, rows):
        rh = min(rows, dh - y)
        buf.set(_rect(0, y, dw, rh), MASK, bytes(4 * dw * rh))
    area = _overlap((sx, sy, sw, sh), (dx, dy, dw, dh))
    if area:
        x0, y0, cw, ch = area
        rows = max(1, CHUNK // cw)
        mx, my = _offsets(multiply) if multiply is not None else (0, 0)
        for y in range(y0, y0 + ch, rows):
            rh = min(rows, y0 + ch - y)
            data = scratch.get(_rect(x0 - sx, y - sy, cw, rh), 1., MASK, Gegl.AbyssPolicy.NONE)
            if multiply is not None:
                other = multiply.get_buffer().get(_rect(x0 - mx, y - my, cw, rh), 1., MASK, Gegl.AbyssPolicy.NONE)
                data = array('f', map(mul, array('f', bytes(data)), array('f', bytes(other)))).tobytes()
            buf.set(_rect(x0 - dx, y - dy, cw, rh), MASK, data)
    buf.flush()
    dest.update(0, 0, dw, dh)


def _progress(progress):
    Gimp.progress_init(_('Zetmar Maski — obliczanie maski…'))

    def report(fraction):
        Gimp.progress_update(fraction * 0.9)
        if progress is not None and progress(fraction) is False:
            raise Cancelled()
    return report


def _metadata(settings, output, layer):
    return Gimp.Parasite.new(PARASITE, Gimp.PARASITE_PERSISTENT,
                             dumps(settings, output=output, source_tattoo=layer.get_tattoo()).encode())


def apply(image, layer, settings, output, name='Zetmar Maski', progress=None):
    """Create the mask as a new layer, layer mask, channel or selection.
    progress(fraction) may return False to cancel before the image is changed."""
    if output not in ('new-layer', 'layer-mask', 'channel', 'selection'):
        raise ValueError(_('Nieznany rodzaj wyniku.'))
    if output == 'layer-mask' and layer.get_mask() is not None:
        raise ValueError(_('Warstwa ma już maskę. Wybierz nową warstwę lub kanał; istniejąca maska nie zostanie zastąpiona.'))
    report = _progress(progress)
    try:
        with Source(image, layer, settings.source) as src:
            geometry = src.geometry
            area = (0, 0, image.get_width(), image.get_height()) if output in ('channel', 'selection') else _geometry(layer)
            if not _overlap(geometry, area):
                raise ValueError(_('Warstwa leży poza obszarem obrazu.'))
            scratch = compute(image, src, settings, report)
        _commit(image, layer, settings, output, name, scratch, geometry)
        Gimp.progress_update(1.)
    finally:
        Gimp.progress_end()
    Gimp.displays_flush()


def _commit(image, layer, settings, output, name, scratch, geometry):
    image.undo_group_start()
    added_layer = added_channel = added_mask = None
    try:
        if output in ('channel', 'selection'):
            dest = Gimp.Channel.new(image, name, image.get_width(), image.get_height(), 50., Gegl.Color.new('red'))
            image.insert_channel(dest, None, 0)
            added_channel = dest
            dest.set_visible(False)
            write(scratch, geometry, dest)
            if output == 'selection':
                image.select_item(Gimp.ChannelOps.REPLACE, dest)
                image.remove_channel(dest)
                added_channel = None
                return
        else:
            dest_layer = layer
            if output == 'new-layer':
                dest_layer = layer.copy()
                dest_layer.set_name(name)
                image.insert_layer(dest_layer, layer.get_parent(), image.get_item_position(layer))
                added_layer = dest_layer
            dest = dest_layer.create_mask(Gimp.AddMaskType.BLACK)
            # A copied original mask is multiplied with the new mask.
            old = dest_layer.get_mask()
            write(scratch, geometry, dest, multiply=old)
            if old is not None:
                dest_layer.remove_mask(Gimp.MaskApplyMode.DISCARD)
            dest_layer.add_mask(dest)
            added_mask = dest if output == 'layer-mask' else None
            dest_layer.set_edit_mask(False)
            image.set_selected_layers([dest_layer])
        dest.attach_parasite(_metadata(settings, output, layer))
    except Exception:
        if added_layer is not None:
            image.remove_layer(added_layer)
        if added_channel is not None:
            image.remove_channel(added_channel)
        if added_mask is not None:
            layer.remove_mask(Gimp.MaskApplyMode.DISCARD)
        raise
    finally:
        image.undo_group_end()


def read_metadata(drawable):
    parasite = drawable.get_parasite(PARASITE)
    if parasite is None:
        return None
    return load_document(bytes(parasite.get_data()).decode('utf-8'))


def edit_target(image, drawables):
    """Mask or channel created by Zetmar Maski -> (target, source layer, settings, metadata)."""
    if image.get_base_type() != Gimp.ImageBaseType.RGB:
        raise ValueError(_('Zmień tryb obrazu na RGB: Obraz → Tryb → RGB.'))
    if len(drawables) != 1:
        raise ValueError(_('Zaznacz jedną warstwę z maską Zetmar Maski albo jej kanał.'))
    item = drawables[0]
    found = item.get_mask() if item.is_layer() and not item.is_group() else item
    stored = read_metadata(found) if found is not None and (found.is_channel() or found.is_layer_mask()) else None
    if stored is None:
        raise ValueError(_('Wybrana warstwa, maska lub kanał nie zawiera maski Zetmar Maski.'))
    settings, meta = stored
    source = None
    if isinstance(meta.get('source_tattoo'), int):
        source = image.get_layer_by_tattoo(meta['source_tattoo'])
    if source is None and found.is_layer_mask():
        source = Gimp.Layer.from_mask(found)
    if source is None or source.is_group():
        raise ValueError(_('Nie znaleziono warstwy źródłowej tej maski.'))
    return found, source, settings, meta


def reedit(image, dest, layer, settings, progress=None):
    """Recompute an existing Zetmar mask or channel in place, as one undo step."""
    report = _progress(progress)
    try:
        with Source(image, layer, settings.source) as src:
            geometry = src.geometry
            if not _overlap(geometry, _geometry(dest)):
                raise ValueError(_('Warstwa leży poza obszarem obrazu.'))
            scratch = compute(image, src, settings, report)
        owner = Gimp.Layer.from_mask(dest) if dest.is_layer_mask() else None
        # A copy made from a masked layer keeps that mask multiplied in, as on creation.
        multiply = layer.get_mask() if owner is not None and owner.get_id() != layer.get_id() else None
        meta = read_metadata(dest)[1]
        image.undo_group_start()
        try:
            write(scratch, geometry, dest, multiply=multiply)
            dest.attach_parasite(_metadata(settings, meta.get('output', 'channel'), layer))
        finally:
            image.undo_group_end()
        Gimp.progress_update(1.)
    finally:
        Gimp.progress_end()
    Gimp.displays_flush()
