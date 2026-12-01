"""Display-only SVG annotations shared by the exported plan and drawing sheets."""
from html import escape
from math import hypot, isfinite

from shapely.geometry import box

LABEL_EM = 19


def display_number(value, *, places=2, fixed=False):
    """Keep display precision bounded without changing stored geometry or tiny values to zero."""
    if type(value) not in (int, float) or not isfinite(value):
        raise ValueError('A drawing label requires a finite number')
    if not 0 <= places <= 2:
        raise ValueError('Drawing labels use at most two decimal places')
    value = value or 0.0
    if value and round(value, places) == 0:
        mantissa, exponent = f'{value:.2e}'.split('e')
        return mantissa.rstrip('0').rstrip('.') + 'e' + str(int(exponent))
    result = f'{value:.{places}f}'
    return result if fixed else result.rstrip('0').rstrip('.') if '.' in result else result


def entity_numbers(ids):
    """One number per obstacle/exhibit, preserving the existing full-ID order."""
    ranked = sorted(range(len(ids)), key=lambda index: (ids[index], index))
    by_index = {index: number for number, index in enumerate(ranked, 1)}
    return [by_index[index] for index in range(len(ids))]


def zone_display_ids(zones):
    """Keep short IDs; give long ones unique display aliases, never rewrite source IDs."""
    short = {row['id'] for row in zones if sum(glyph_em(ch) for ch in row['id']) <= 6}
    used = set(short)
    result = {}
    for number, row in enumerate(sorted(zones, key=lambda row: row['id']), 1):
        key = row['id']
        alias = key
        if key not in short:
            alias = f'Z{number:02d}'
            while alias in used:
                alias = '#' + alias
        used.add(alias)
        result[key] = alias
    return result


def fit_text(value, width, *, size=14):
    """Shorten raw Unicode first; the caller escapes it exactly once for SVG."""
    value = str(value)
    if sum(size * glyph_em(ch) for ch in value) <= width:
        return value
    available = width - size * glyph_em('…')
    output, consumed = [], 0.0
    for ch in value:
        consumed += size * glyph_em(ch)
        if consumed > available:
            break
        output.append(ch)
    return ''.join(output) + '…'


def wrap_text(value, width, *, size=12):
    """Wrap raw display text at word boundaries before escaping it for SVG."""
    lines, remaining = [], str(value)
    while remaining:
        consumed, end = 0.0, 0
        for ch in remaining:
            if end and consumed + size * glyph_em(ch) > width:
                break
            consumed += size * glyph_em(ch)
            end += 1
        if end == len(remaining):
            lines.append(remaining)
            break
        split = remaining.rfind(' ', 0, end + 1)
        if split > 0:
            lines.append(remaining[:split])
            remaining = remaining[split + 1:]
        else:
            lines.append(remaining[:end])
            remaining = remaining[end:]
    return lines or ['']


def text(x, y, label, *, cls='', anchor='start'):
    return f'<text x="{x:.2f}" y="{y:.2f}" class="{cls}" text-anchor="{anchor}">{escape(label)}</text>'


def line(a, b, cls='ink'):
    return (f'<line x1="{a[0]:.2f}" y1="{a[1]:.2f}" x2="{b[0]:.2f}" '
            f'y2="{b[1]:.2f}" class="{cls}"/>')


def glyph_em(ch):
    if ch.isdigit():
        return 0.58
    if ch.isascii():
        return 0.8 if ch.isupper() else 0.6
    return 1.0 if ord(ch) >= 0x1100 else 0.6


def text_box(x, y, label, *, anchor='middle', size=LABEL_EM, pad=1.5):
    width = sum(size * glyph_em(ch) for ch in label)
    left = {'middle': x - width / 2, 'start': x, 'end': x - width}[anchor]
    return left - pad, y - size * 0.9 - pad, left + width + pad, y + size * 0.22 + pad


def overlaps(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def clamp(value, low, high):
    return min(max(value, low), high)


def trace_rects(points, half, step=4):
    """Small boxes along a polyline so labels stay off thin drawn lines."""
    out = []
    for (ax, ay), (bx, by) in zip(points, points[1:]):
        n = max(int(hypot(bx - ax, by - ay) / step), 1)
        out += [(ax + (bx - ax) * i / n - half, ay + (by - ay) * i / n - half,
                 ax + (bx - ax) * i / n + half, ay + (by - ay) * i / n + half) for i in range(n + 1)]
    return out


class Labels:
    def __init__(self, bounds, *, size=LABEL_EM, text_class='small label'):
        self.bounds, self.taken, self.parts = bounds, [], []
        self.size, self.text_class = size, text_class

    def reserve(self, *rects):
        self.taken.extend(rects)

    def reserve_text(self, x, y, label, **kw):
        self.taken.append(text_box(x, y, label, size=kw.pop('size', self.size), **kw))

    def fits(self, rect, avoid, inside):
        x0, y0, x1, y1 = self.bounds
        if rect[0] < x0 or rect[1] < y0 or rect[2] > x1 or rect[3] > y1:
            return False
        if any(overlaps(rect, other) for other in (*self.taken, *avoid)):
            return False
        return inside is None or inside.contains(box(rect[0] + 1.5, rect[1] + 1.5, rect[2] - 1.5, rect[3] - 1.5))

    def place(self, label, candidates, *, name, avoid=(), inside=None, number=None,
              full_label=None, allow_crowded=True):
        """candidates: (x, baseline y, leader anchor or None) in order of preference."""
        crowded = ''
        for x, y, anchor in candidates:
            rect = text_box(x, y, label, size=self.size)
            if self.fits(rect, avoid, inside):
                break
        else:
            if not allow_crowded:
                return False
            x, y, anchor = candidates[0]
            rect = text_box(x, y, label, size=self.size)
            crowded = ' data-label-crowded="true"'
        self.taken.append(rect)
        mark = ''
        if anchor:
            ex, ey = clamp(anchor[0], rect[0] + 2, rect[2] - 2), clamp(anchor[1], rect[1] + 2, rect[3] - 2)
            if hypot(ex - anchor[0], ey - anchor[1]) > 1:
                mark = (line(anchor, (ex, ey), 'leader')
                        + f'<circle cx="{anchor[0]:.2f}" cy="{anchor[1]:.2f}" r="1.8" class="anchor"/>')
        num = f' data-entity-number="{number:02d}"' if number else ''
        accessible = escape(full_label or name, quote=True)
        self.parts.append(f'<g data-label-for="{escape(name, quote=True)}"{num}{crowded} '
                          f'role="img" aria-label="{accessible}"><title>{accessible}</title>{mark}'
                          f'{text(x, y, label, cls=self.text_class, anchor="middle")}</g>')
        return True

    def svg(self):
        return ''.join(self.parts)


def plan_candidates(rect, center, label, *, size=LABEL_EM):
    """Inside the footprint first, then bounded leader-line rows around it."""
    x0, y0, x1, y1 = rect
    width = text_box(0, 0, label, pad=0, size=size)[2] * 2
    cx, cy = center
    out = [(cx, cy + 4, None)]
    for row in range(5):
        for slide in (0, -28, 28, -56, 56, -84, 84):
            ux, uy = clamp(cx + slide, x0, x1), clamp(cy + slide, y0, y1)
            out += [(cx + slide, y0 - 6 - row * 25, (ux, y0)),
                    (cx + slide, y1 + 22 + row * 25, (ux, y1)),
                    (x1 + 7 + width / 2 + row * 25, cy + slide + 4, (x1, uy)),
                    (x0 - 7 - width / 2 - row * 25, cy + slide + 4, (x0, uy))]
    return out


def zone_candidates(center, *, dx=72, dy=48, step=8):
    grid = sorted(((x, y) for x in range(-dx, dx + 1, step) for y in range(-dy, dy + 1, step)),
                  key=lambda point: (point[0] ** 2 + point[1] ** 2, point))
    return [(center[0] + x, center[1] + y, None) for x, y in grid]


def legend_only(entity, label):
    description = escape(f'{label} · 도형 주변 라벨 공간이 부족하여 범례에서 확인', quote=True)
    return (f'<g data-unplaced-label="{escape(entity, quote=True)}" data-label-placement="legend-only" '
            f'role="img" aria-label="{description}"><title>{description}</title></g>')
