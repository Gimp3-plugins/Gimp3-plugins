"""Mask mathematics, independent of GIMP. SPDX-License-Identifier: MIT.

Pixels arrive as native-endian R'G'B'A u16 (GEGL converts any precision, clamps HDR
and maps NaN to 0). Per-pixel work is done with map() chains over lookup tables, so the
loops run in C instead of Python bytecode.
"""
import colorsys
from collections import Counter
import json
import math
from array import array
from dataclasses import dataclass, fields
from functools import lru_cache
from itertools import compress, repeat
from operator import add, lshift, mul, or_, rshift, sub

from zm_i18n import _

VERSION = '1.1.0'
PARASITE = 'zetmar-maski-settings'
FORMAT = "R'G'B'A u16"
MAX_BLUR = 100.0
MAX_U16 = 65535

# (nick, Polish label) - labels are translated with _() where shown.
TONES = (('range', 'Zakres (suwaki)'), ('lights', 'Klasyczne światła'),
         ('shadows', 'Klasyczne cienie'), ('midtones', 'Klasyczne półtony'))
COLOR_SPACES = (('rgb', 'Odległość RGB'), ('hue', 'Odcień (HSV)'))
SOURCES = (('layer', 'Aktywna warstwa'), ('visible', 'Widoczny obraz'))
OUTPUTS = (('new-layer', 'Nowa warstwa z maską'), ('layer-mask', 'Maska aktywnej warstwy'),
           ('channel', 'Kanał'), ('selection', 'Zaznaczenie'))
_CHOICES = {'tone': TONES, 'color_space': COLOR_SPACES, 'source': SOURCES}
_UNIT = ('low', 'high', 'feather', 'red', 'green', 'blue', 'tolerance', 'color_softness', 'contrast')
_FLAGS = ('invert', 'color_enabled', 'selection')


@dataclass(frozen=True)
class Settings:
    low: float = 0.5
    high: float = 1.0
    feather: float = 0.25
    invert: bool = False
    color_enabled: bool = False
    red: float = 0.2
    green: float = 0.4
    blue: float = 0.8
    tolerance: float = 0.2
    color_softness: float = 0.15
    selection: bool = True
    tone: str = 'range'
    degree: int = 1
    color_space: str = 'rgb'
    contrast: float = 0.0
    blur: float = 0.0
    source: str = 'layer'

    def __post_init__(self):
        for name in _UNIT:
            if not _finite(getattr(self, name)) or not 0 <= getattr(self, name) <= 1:
                raise ValueError(_('Nieprawidłowa wartość: {name} (wymagane 0–1).').format(name=name))
        if not _finite(self.blur) or not 0 <= self.blur <= MAX_BLUR:
            raise ValueError(_('Nieprawidłowe rozmycie (wymagane 0–100 px).'))
        if self.low > self.high:
            raise ValueError(_('Początek zakresu nie może być większy od końca.'))
        for name in _FLAGS:
            if type(getattr(self, name)) is not bool:
                raise ValueError(_('Nieprawidłowa wartość logiczna: {name}.').format(name=name))
        if type(self.degree) is not int or not 1 <= self.degree <= 5:
            raise ValueError(_('Stopień maski klasycznej musi być liczbą całkowitą 1–5.'))
        for name, choices in _CHOICES.items():
            if getattr(self, name) not in dict(choices):
                raise ValueError(_('Nieprawidłowa wartość: {name}.').format(name=name))

    def as_dict(self):
        return {f.name: getattr(self, f.name) for f in fields(self)}


def _finite(v):
    return not isinstance(v, bool) and isinstance(v, (float, int)) and math.isfinite(v)


# Stable ids; display names are translated in the UI.
PRESETS = {
    'Światła': (0.5, 1.0, 0.25),
    'Jasne światła': (0.75, 1.0, 0.2),
    'Najjaśniejsze światła': (0.9, 1.0, 0.1),
    'Cienie': (0.0, 0.5, 0.25),
    'Głębokie cienie': (0.0, 0.25, 0.2),
    'Najgłębsze cienie': (0.0, 0.1, 0.1),
    'Półtony': (0.3, 0.7, 0.25),
    'Wszystkie tony / tylko kolor': (0.0, 1.0, 0.0),
}


def smooth(v):
    v = min(1.0, max(0.0, v))
    return v * v * (3 - 2 * v)


def tonal(v, low, high, feather):
    """Plateau [low, high]; feather extends outside it, except at 0 and 1."""
    if not math.isfinite(v):
        return 0.0
    if v < low:
        return smooth((v - low + feather) / feather) if feather else 0.0
    if v > high:
        return smooth((high + feather - v) / feather) if feather else 0.0
    return 1.0


def tone_value(y, tone, degree, low, high, feather):
    """Tonal mask for luma y in 0..1. Classic masks follow the Lights/Darks N convention."""
    if tone == 'lights':
        return y ** degree
    if tone == 'shadows':
        return (1 - y) ** degree
    if tone == 'midtones':
        return (4 * y * (1 - y)) ** degree
    return tonal(y, low, high, feather)


@lru_cache(maxsize=1)
def _luma_tables():
    # Rec. 709 weights on perceptual R'G'B'; the integer sum stays within 0..65536.
    return tuple([round(i * w) for i in range(MAX_U16 + 1)] for w in (0.2126, 0.7152, 0.0722))


@lru_cache(maxsize=16)
def tone_lut(tone, degree, low, high, feather):
    return [tone_value(min(1.0, i / MAX_U16), tone, degree, low, high, feather) for i in range(MAX_U16 + 2)]


_K = 16384  # squared-distance quantization per unit


def _soft_step(d, tol, soft):
    return 1 - smooth((d - tol) / soft) if soft else float(d <= tol)


@lru_cache(maxsize=8)
def _rgb_tables(red, green, blue, tolerance, softness):
    channels = tuple([round((i / MAX_U16 - c) ** 2 * _K) for i in range(MAX_U16 + 1)] for c in (red, green, blue))
    curve = [_soft_step(math.sqrt(d / _K / 3), tolerance, softness) for d in range(3 * _K + 1)]
    return channels, curve


_HUE_BITS = 6
_HUE_SHIFT = 16 - _HUE_BITS


@lru_cache(maxsize=1)
def _hue_cells():
    """Hue and chroma weight of every 6-bit R'G'B' cell, computed once."""
    n = 1 << _HUE_BITS
    hues, weights = [], []
    for r in range(n):
        for g in range(n):
            for b in range(n):
                rgb = ((r + .5) / n, (g + .5) / n, (b + .5) / n)
                hues.append(colorsys.rgb_to_hsv(*rgb)[0])
                # Greys have no hue: fade them out by chroma.
                weights.append(smooth((max(rgb) - min(rgb)) / 0.1))
    return hues, weights


@lru_cache(maxsize=8)
def _hue_table(red, green, blue, tolerance, softness):
    hues, weights = _hue_cells()
    target = colorsys.rgb_to_hsv(red, green, blue)[0]
    tol, soft = tolerance * 0.5, softness * 0.5
    curve = [_soft_step(i / 8192, tol, soft) for i in range(4097)]
    d = list(map(abs, map(sub, hues, repeat(target))))
    d = map(min, d, map(sub, repeat(1.0), d))
    c = map(curve.__getitem__, map(round, map(mul, d, repeat(8192.0))))
    return list(map(mul, c, weights))


def _clamp(values):
    """Clamp an iterable to 0..1; NaN becomes 0."""
    return map(min, repeat(1.0), map(max, repeat(0.0), values))


class Engine:
    def __init__(self, settings):
        self.s = s = settings
        self.lut = tone_lut(s.tone, s.degree, s.low, s.high, s.feather)
        if s.color_enabled:
            key = (s.red, s.green, s.blue, s.tolerance, s.color_softness)
            self.color = _hue_table(*key) if s.color_space == 'hue' else _rgb_tables(*key)

    @staticmethod
    def _unpack(rgba):
        px = array('H')
        px.frombytes(bytes(rgba))
        if len(px) % 4:
            raise ValueError(_('Niepełne dane RGBA.'))
        return px

    def _color(self, r, g, b):
        if self.s.color_space == 'hue':
            sh = repeat(_HUE_SHIFT)
            q = map(or_, map(or_, map(lshift, map(rshift, r, sh), repeat(2 * _HUE_BITS)),
                             map(lshift, map(rshift, g, sh), repeat(_HUE_BITS))), map(rshift, b, sh))
            return map(self.color.__getitem__, q)
        (dr, dg, db), curve = self.color
        d = map(add, map(add, map(dr.__getitem__, r), map(dg.__getitem__, g)), map(db.__getitem__, b))
        return map(curve.__getitem__, d)

    def mask(self, rgba, selection=None, finish=True):
        """R'G'B'A u16 bytes -> Y float bytes. finish=False skips alpha and selection (before blur)."""
        px = self._unpack(rgba)
        s = self.s
        r, g, b = px[0::4], px[1::4], px[2::4]
        wr, wg, wb = _luma_tables()
        y = map(add, map(add, map(wr.__getitem__, r), map(wg.__getitem__, g)), map(wb.__getitem__, b))
        v = map(self.lut.__getitem__, y)
        if s.color_enabled:
            v = map(mul, v, self._color(r, g, b))
        if s.invert:
            v = map(sub, repeat(1.0), v)
        if s.contrast:
            f = 1 + 4 * s.contrast
            v = _clamp(map(add, map(mul, v, repeat(f)), repeat(0.5 * (1 - f))))
        out = array('f', v)
        return self.finish(out, px, selection) if finish else out.tobytes()

    def finish(self, mask, rgba, selection=None):
        """Zero fully transparent pixels and restrict to the selection."""
        m = mask if isinstance(mask, array) else array('f', bytes(mask))
        px = rgba if isinstance(rgba, array) else self._unpack(rgba)
        if len(m) * 4 != len(px):
            raise ValueError(_('Rozmiar maski nie pasuje do obrazu.'))
        alpha = px[3::4]
        v = m
        if 0 in alpha:
            v = map(mul, v, map(bool, alpha))
        if selection is not None and self.s.selection:
            sel = array('f', bytes(selection))
            if len(sel) != len(m):
                raise ValueError(_('Rozmiar zaznaczenia nie pasuje do obrazu.'))
            v = map(mul, v, _clamp(sel))
        return (v if v is m else array('f', v)).tobytes()


def rgba_u16(values):
    """Float R'G'B'A -> u16 bytes, as GEGL converts it (clamp, NaN -> 0). For tests and tools."""
    return array('H', (round(min(1.0, max(0.0, v)) * MAX_U16) if math.isfinite(v) else 0
                       for v in values)).tobytes()


def histogram(px):
    """64-bin luma histogram of R'G'B'A u16 pixels (array 'H'), ignoring transparent ones."""
    wr, wg, wb = _luma_tables()
    y = map(add, map(add, map(wr.__getitem__, px[0::4]), map(wg.__getitem__, px[1::4])), map(wb.__getitem__, px[2::4]))
    # The rounded weights can sum to 65536 for white; keep it in the last bin.
    counts = Counter(map(min, map(rshift, compress(y, px[3::4]), repeat(10)), repeat(63)))
    return [counts.get(i, 0) for i in range(64)]


def luma(r, g, b):
    """Luma 0..1 of one u16 pixel, identical to the engine."""
    wr, wg, wb = _luma_tables()
    return min(1.0, (wr[r] + wg[g] + wb[b]) / MAX_U16)


def dumps(settings, **meta):
    return json.dumps({'zetmar-maski': 1, 'version': VERSION, 'settings': settings.as_dict(), **meta},
                      ensure_ascii=False, indent=2)


def load_document(text):
    """Preset or mask metadata -> (Settings, metadata dict)."""
    if len(text) > 16384:
        raise ValueError(_('Preset jest zbyt duży.'))
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(_('Plik nie jest poprawnym presetem JSON.')) from exc
    if not isinstance(data, dict) or data.get('zetmar-maski') != 1 or not isinstance(data.get('settings'), dict):
        raise ValueError(_('Nieobsługiwany preset Zetmar Maski.'))
    known = {f.name for f in fields(Settings)}
    unknown = sorted(set(data['settings']) - known)
    if unknown:
        raise ValueError(_('Nieznane pole presetu: {name}.').format(name=', '.join(unknown)))
    return Settings(**data['settings']), data


def loads(text):
    return load_document(text)[0]
