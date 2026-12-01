"""Revision-bound concept drawings from the validated local XY / Z-up model."""
from dataclasses import dataclass, replace
from html import escape
from math import cos, dist, hypot, isfinite, radians, sin
from textwrap import wrap

from shapely.geometry import LineString, Point, Polygon, box

from engine import EPS, asset_shape
from route_selection import route_usage, route_notes
from scripts.benchmark_baseline_v09 import canonical_sha

WIDTH = 680
LABEL_EM = 19  # layout font size: the largest svg text size used (narrow-screen rule below), so labels never collide there
STYLE = """
text{font:14px 'Malgun Gothic',system-ui,sans-serif;fill:#243641;font-variant-numeric:tabular-nums}
svg .ink{stroke:#253b49;stroke-width:1.6;fill:none} svg .dim{stroke:#536875;fill:none}
svg .label{paint-order:stroke;stroke:#fff;stroke-width:4;stroke-linejoin:round}
svg .cut{stroke:#99501f;stroke-width:2;stroke-dasharray:9 4;fill:none}
svg .zone{fill:#ecf1f4;stroke:#8298a5} svg .asset{fill:#bfd6e5;stroke:#294c65;stroke-width:1.7}
svg .obstacle{fill:#f2ddc9;stroke:#99501f} svg .unknown{stroke:#99501f;stroke-width:4;stroke-dasharray:4 3}
svg .ceiling{stroke-dasharray:5 3} svg .route{stroke:#6a777e;stroke-dasharray:2 3}
svg .small{font-size:12px} svg .heading{font-weight:700;font-size:17px} svg .hero{font-weight:700;font-size:25px}
svg .leader{stroke:#536875;stroke-width:1;fill:none} svg .anchor{fill:#536875}
svg .view{stroke:#99501f;stroke-width:2;fill:#99501f}
"""


def measure(value):
    if 0 < abs(value) < 0.01 or abs(value) >= 10_000:
        return f'{value:.4g} m'
    return f'{value or 0.0:.2f} m'


def point_label(point):
    return f'({point[0]:.12g}, {point[1]:.12g})'


def text(x, y, label, *, cls='', anchor='start'):
    return f'<text x="{x:.2f}" y="{y:.2f}" class="{cls}" text-anchor="{anchor}">{escape(label)}</text>'


def line(a, b, cls='ink'):
    return (f'<line x1="{a[0]:.2f}" y1="{a[1]:.2f}" x2="{b[0]:.2f}" '
            f'y2="{b[1]:.2f}" class="{cls}"/>')


def polygon(points, xy, cls, attrs=''):
    coords = ' '.join(f'{x:.2f},{y:.2f}' for x, y in map(xy, points))
    return f'<polygon points="{coords}" class="{cls}"{attrs}/>'


def entity_attrs(number, entity):
    return f' data-entity="{escape(entity, quote=True)}" data-entity-number="{number:02d}"'


def dimension(a, b, label):
    vertical = a[0] == b[0]
    dx, dy = (5, 0) if vertical else (0, 5)
    ticks = ''.join(line((x - dx, y - dy), (x + dx, y + dy), 'dim') for x, y in (a, b))
    if vertical:
        annotation = text(a[0] + 9, (a[1] + b[1]) / 2 + 4, label, cls='label')
    else:
        annotation = text((a[0] + b[0]) / 2, a[1] - 7, label, cls='label', anchor='middle')
    return line(a, b, 'dim') + ticks + annotation


def spans(cut, shape):
    """Positive-length interior hits only; station increases from A toward A′."""
    hit = cut.intersection(shape).difference(shape.boundary)

    def parts(geom):
        if geom.geom_type == 'LineString' and geom.length > EPS:
            yield tuple(sorted(cut.project(Point(p)) for p in (geom.coords[0], geom.coords[-1])))
        elif hasattr(geom, 'geoms'):
            for part in geom.geoms:
                yield from parts(part)

    return sorted(parts(hit))


def view_direction(cut):
    """Unit (x, y) the section looks along: the left-hand normal of A→A′ (a +X cut looks toward +Y)."""
    (ax, ay), (bx, by) = cut.coords[0][:2], cut.coords[-1][:2]
    length = hypot(bx - ax, by - ay)
    return -(by - ay) / length, (bx - ax) / length


def view_label(cut):
    nx, ny = (round(v, 3) + 0.0 for v in view_direction(cut))
    return f'({nx:+.3f}, {ny:+.3f})'


# ── label layout ─────────────────────────────────────────────────────────────
# Entity numbers are drawn on a top layer after every shape. Each label takes the first
# candidate that overlaps no other label, fixed annotation or other entity's shape; a label
# moved off its own span gets a leader line to the entity. Boxes estimate the rendered glyph
# extent (ASCII ≈ 0.6 em, CJK ≈ 1 em, plus the white halo); the QA run re-measures them in a
# real browser render.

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
    def __init__(self, bounds):
        self.bounds, self.taken, self.parts = bounds, [], []

    def reserve(self, *rects):
        self.taken.extend(rects)

    def reserve_text(self, x, y, label, **kw):
        self.taken.append(text_box(x, y, label, **kw))

    def fits(self, rect, avoid, inside):
        x0, y0, x1, y1 = self.bounds
        if rect[0] < x0 or rect[1] < y0 or rect[2] > x1 or rect[3] > y1:
            return False
        if any(overlaps(rect, other) for other in (*self.taken, *avoid)):
            return False
        return inside is None or inside.contains(box(rect[0] + 1.5, rect[1] + 1.5, rect[2] - 1.5, rect[3] - 1.5))

    def place(self, label, candidates, *, name, avoid=(), inside=None, number=None):
        """candidates: (x, baseline y, leader anchor or None) in order of preference."""
        crowded = ''
        for x, y, anchor in candidates:
            rect = text_box(x, y, label)
            if self.fits(rect, avoid, inside):
                break
        else:  # no free slot: keep the preferred one, flagged so QA can see it
            x, y, anchor = candidates[0]
            rect = text_box(x, y, label)
            crowded = ' data-label-crowded="true"'
        self.taken.append(rect)
        mark = ''
        if anchor:
            ex, ey = clamp(anchor[0], rect[0] + 2, rect[2] - 2), clamp(anchor[1], rect[1] + 2, rect[3] - 2)
            if hypot(ex - anchor[0], ey - anchor[1]) > 1:
                mark = (line(anchor, (ex, ey), 'leader')
                        + f'<circle cx="{anchor[0]:.2f}" cy="{anchor[1]:.2f}" r="1.8" class="anchor"/>')
        num = f' data-entity-number="{number:02d}"' if number else ''
        self.parts.append(f'<g data-label-for="{escape(name, quote=True)}"{num}{crowded}>{mark}'
                          f'{text(x, y, label, cls="small label", anchor="middle")}</g>')

    def svg(self):
        return ''.join(self.parts)


def profile_candidates(label, x0, x1, ytop, ybot, below):
    """Slots along the entity's own span first, then leader-line rows on either side of it."""
    width = text_box(0, 0, label, pad=0)[2] * 2
    mid = (x0 + x1) / 2
    side = 1 if below else -1
    base = ybot + 22 if below else ytop - 8
    out = []
    if x1 - x0 >= width + 2:
        for frac in (.5, .25, .75, .12, .88):
            cx = clamp(x0 + frac * (x1 - x0), x0 + width / 2, x1 - width / 2)
            out.append((cx, base, None if frac == .5 else (cx, ybot if below else ytop)))
    else:
        out.append((mid, base, None))
    for row in range(1, 6):
        for s in (side, -side):
            y = (ybot + 22 if s > 0 else ytop - 8) + s * row * 25
            for dx in (0, -28, 28, -56, 56, -84, 84, -112, 112, -140, 140):
                out.append((mid + dx, y, (clamp(mid + dx, x0, x1), ybot if s > 0 else ytop)))
    return out


def plan_candidates(rect, center, label):
    """Inside the footprint first, then slots around its bounding box with leader lines."""
    x0, y0, x1, y1 = rect
    width = text_box(0, 0, label, pad=0)[2] * 2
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


def plan_svg(model, site, cut, inside, assets, numbers):
    """numbers: entity numbers for site obstacles followed by assets, in model order."""
    obstacles = model['site']['obstacles']
    numbered = sorted((n, row['id'], Polygon(row['polygon'])) for n, row in zip(numbers, obstacles))
    numbered += sorted((n, asset['id'], shape) for n, (asset, shape) in zip(numbers[len(obstacles):], assets))
    left, low, right, high = site.bounds
    cut_x0, cut_y0, cut_x1, cut_y1 = cut.bounds
    minx, maxx = min(left, cut_x0), max(right, cut_x1)
    miny, maxy = min(low, cut_y0), max(high, cut_y1)
    scale = min(508 / (maxx - minx), 236 / (maxy - miny))
    ox = (WIDTH - (maxx - minx) * scale) / 2 - 18

    def xy(point):
        return ox + (point[0] - minx) * scale, 26 + (maxy - point[1]) * scale

    parts = [polygon(z['polygon'], xy, 'zone') for z in model['zones']]
    route = model['circulation']
    nodes = {n['id']: n['point'] for n in route['nodes']}
    parts.extend(line(xy(nodes[e['from']]), xy(nodes[e['to']]), 'route') for e in route['edges'])
    parts.extend(polygon(o['polygon'], xy, 'obstacle', entity_attrs(n, o['id'])) for n, o in zip(numbers, obstacles))
    parts.extend(polygon(shape.exterior.coords, xy, 'asset', entity_attrs(n, asset['id']))
                 for n, (asset, shape) in zip(numbers[len(obstacles):], assets))
    parts.append(polygon(site.exterior.coords, xy, 'ink'))
    labels = Labels((4, 10, WIDTH - 4, 304))
    usage = route_usage(model)
    for kind, label in [('entrances', 'IN'), ('exits', 'OUT')]:
        for index, portal in enumerate(model['site'][kind]):
            px, py = xy(portal['point'])
            portal_id = portal.get('id', f'{kind.upper()}-{index + 1}')
            state = usage['marker_status'].get(portal_id, 'unknown')
            marker_label = f'{label}{index + 1}' + {'computed': '', 'not_computed': '*', 'unknown': '?'}[state]
            state_label = {'computed': '경로망 반영', 'not_computed': '미계산', 'unknown': '계산 범위 미확인'}[state]
            fill = '#253b49' if state == 'computed' else '#fff'
            dash = '' if state == 'computed' else ' stroke-dasharray="2 1"'
            parts.append(f'<g data-portal-id="{escape(portal_id, quote=True)}" data-route-calculation="{state}">'
                         f'<title>{escape(portal_id)} · {state_label}</title>'
                         f'<circle cx="{px:.2f}" cy="{py:.2f}" r="3" fill="{fill}" stroke="#253b49"{dash}/>'
                         + text(px, py + 16, marker_label, cls='small label', anchor='middle') + '</g>')
            labels.reserve((px - 4, py - 4, px + 4, py + 4))
            labels.reserve_text(px, py + 16, marker_label)
    a_pt, b_pt = xy(cut.coords[0]), xy(cut.coords[-1])
    parts.append(line(a_pt, b_pt, 'cut'))
    labels.reserve(*trace_rects([a_pt, b_pt], half=4))  # keep labels off the dashed cut line itself
    for station in sorted({s for pair in inside for s in pair}):
        px, py = xy(cut.interpolate(station).coords[0])
        parts.append(f'<circle cx="{px:.2f}" cy="{py:.2f}" r="3" fill="#99501f"/>')
    # View arrows at both cut ends: S01 looks along the left-hand normal of A→A′ (screen y is flipped).
    nx, ny = view_direction(cut)
    sx, sy = nx, -ny
    for p in (a_pt, b_pt):
        tip, root = (p[0] + sx * 28, p[1] + sy * 28), (p[0] + sx * 19, p[1] + sy * 19)
        wing = (-sy * 4.5, sx * 4.5)
        head = [tip, (root[0] + wing[0], root[1] + wing[1]), (root[0] - wing[0], root[1] - wing[1])]
        parts.append(line(p, root, 'view')
                     + '<polygon points="' + ' '.join(f'{x:.2f},{y:.2f}' for x, y in head) + '" class="view"/>')
        xs, ys = zip(p, *head)
        labels.reserve((min(xs) - 2, min(ys) - 2, max(xs) + 2, max(ys) + 2))
    x0, y1 = xy((left, low))
    x1, y0 = xy((right, high))
    parts += [dimension((x0, 294), (x1, 294), measure(right - left)),
              dimension((x1 + 20, y0), (x1 + 20, y1), measure(high - low)),
              text(16, 22, '+Y ↑   +X →', cls='small')]
    labels.reserve_text((x0 + x1) / 2, 287, measure(right - left))
    labels.reserve((x0 - 5, 288, x1 + 5, 300))
    labels.reserve_text(x1 + 29, (y0 + y1) / 2 + 4, measure(high - low), anchor='start')
    labels.reserve((x1 + 14, y0 - 2, x1 + 26, y1 + 2))
    labels.reserve_text(16, 22, '+Y ↑   +X →', anchor='start')
    # A / A′ sit on the side opposite the view arrow, then fan out around the end point.
    edge = trace_rects([xy(p) for p in site.exterior.coords], half=3)
    for p, label in ((a_pt, 'A'), (b_pt, 'A′')):
        candidates = []
        for radius in (18, 26, 36, 46, 58):
            for turn in (0, 40, -40, 90, -90, 140, -140, 180):
                c, s = cos(radians(turn)), sin(radians(turn))
                candidates.append((p[0] + radius * (-sx * c + sy * s),
                                   p[1] + radius * (-sx * s - sy * c) + 4, None))
        labels.place(label, candidates, name=label, avoid=edge)
    # Entity numbers follow the entity-ID order shared by P01 / E01 / S01.
    rects = {}
    for number, entity, shape in numbered:
        xs, ys = zip(*(xy(p) for p in shape.exterior.coords))
        rects[number] = (min(xs), min(ys), max(xs), max(ys))
    for number, entity, shape in numbered:
        label = f'{number:02d}'
        center = xy(shape.representative_point().coords[0])
        labels.place(label, plan_candidates(rects[number], center, label), name=entity, number=number,
                     avoid=[r for n, r in rects.items() if n != number])
    for zone in model['zones']:
        px, py = xy(Polygon(zone['polygon']).representative_point().coords[0])
        grid = sorted(((dx, dy) for dx in range(-72, 73, 8) for dy in range(-48, 49, 8)),
                      key=lambda d: (d[0] ** 2 + d[1] ** 2, d))
        labels.place(zone['id'][:18], [(px + dx, py + dy, None) for dx, dy in grid], name=zone['id'],
                     avoid=list(rects.values()), inside=Polygon([xy(p) for p in zone['polygon']]))
    return ''.join(parts) + labels.svg()


def profile_svg(floor, objects, height, limits, *, section=False, look=''):
    """objects: (entity number, entity, start, end, base z, height or None) in drawing order."""
    left, right = limits
    bottom = min([0.0] + [z for *_, z, h in objects if h is not None])
    top = max([0.0, height or 0.0] + [z + h for *_, z, h in objects if h is not None])
    # Fit one metric scale on both axes. Blank height is layout padding, not a datum.
    scale = min(510 / (right - left), 126 / max(top - bottom, 1e-6))
    ox = (WIDTH - (right - left) * scale) / 2 - 14

    def xy(x, z):
        return ox + (x - left) * scale, 162 - (z - bottom) * scale

    labels = Labels((4, 10, WIDTH - 4, 224))
    parts = []
    for a, b in floor:
        parts.append(line(xy(a, 0), xy(b, 0)))
        labels.reserve((xy(a, 0)[0], xy(a, 0)[1] - 1.5, xy(b, 0)[0], xy(b, 0)[1] + 1.5))
        if height is not None:
            parts.append(line(xy(a, height), xy(b, height), 'dim ceiling'))
            labels.reserve((xy(a, height)[0], xy(a, height)[1] - 1.5, xy(b, height)[0], xy(b, height)[1] + 1.5))
    shapes = {}
    for number, entity, a, b, base, h in objects:
        name = escape(entity, quote=True)
        parts.append(f'<g data-entity="{name}" data-entity-number="{number:02d}" data-start-m="{a:.8f}" '
                     f'data-end-m="{b:.8f}" data-height-status="{"unknown" if h is None else "assumed"}">'
                     f'<title>{name}</title>')
        x0, ybot = xy(a, base)
        x1, ytop = xy(b, base + (h or 0))
        if h is None:
            parts.append(line(xy(a, 0), xy(b, 0), 'unknown'))
            shapes[number] = (x0, ybot - 2.5, x1, ybot + 2.5)
        else:
            parts.append(polygon([(a, base), (b, base), (b, base + h), (a, base + h)],
                                 lambda p: xy(*p), 'asset'))
            shapes[number] = (x0, ytop, x1, ybot)
        parts.append('</g>')
    if height is not None:
        x = xy(right, 0)[0] + 16
        parts.append(dimension((x, xy(right, 0)[1]), (x, xy(right, height)[1]), measure(height)))
        labels.reserve_text(x + 9, (xy(right, 0)[1] + xy(right, height)[1]) / 2 + 4, measure(height),
                            anchor='start')
        labels.reserve((x - 5, xy(right, height)[1] - 2, x + 5, xy(right, 0)[1] + 2))
    else:
        parts.append(text(16, 17, '층고 미확인 · 층고선 미표기', cls='small'))
        labels.reserve_text(16, 17, '층고 미확인 · 층고선 미표기', anchor='start')
    xl, xr = xy(left, 0)[0], xy(right, 0)[0]
    parts.append(dimension((xl, 199), (xr, 199), measure(right - left)))
    labels.reserve_text((xl + xr) / 2, 192, measure(right - left))
    labels.reserve((xl - 5, 194, xr + 5, 204))
    if any(h is None for *_, h in objects):  # legend swatch for the bold dashed "height unconfirmed" marker
        parts.append(line((WIDTH - 140, 13), (WIDTH - 114, 13), 'unknown')
                     + text(WIDTH - 108, 17, '높이 미확인', cls='small'))
        labels.reserve((WIDTH - 144, 6, WIDTH - 30, 22))
    if section:
        footer = [(xl, 'A · 0.00 m'), (xr, 'A′ · ' + measure(right)), (WIDTH / 2 - 14, look)]
    else:
        footer = [(WIDTH / 2, '+X →   /   Z=0 바닥 기준')]
    for x, label in footer:
        parts.append(text(x, 219, label, cls='small', anchor='middle'))
        labels.reserve_text(x, 219, label)
    for number, entity, a, b, base, h in sorted(objects):
        x0, y0, x1, y1 = shapes[number]
        label = f'{number:02d}'
        labels.place(label, profile_candidates(label, x0, x1, y0, y1, h is None), name=entity, number=number,
                     avoid=[r for n, r in shapes.items() if n != number])
    return ''.join(parts) + labels.svg()


def object_notes(objects, *, section=False):
    if not objects:
        return ('절단된 전시품·장애물 없음' if section else '투영할 전시품·장애물 없음',)
    return tuple(
        f'{number:02d} · {entity} | {"절단 폭" if section else "투영 폭"} {measure(b-a)}'
        + (f' | A 기준 {measure(a)} → {measure(b)}' if section else '')
        + (' | 높이 미확인 · 바닥 위치만 표기' if height is None
           else f' | 높이 {measure(height)} · 바닥 기준 하단 {measure(base)} · 입력 가정')
        for number, entity, a, b, base, height in sorted(objects)
    )


@dataclass(frozen=True)
class View:
    drawing_id: str
    title: str
    caption: str
    height: int
    marks: str
    notes: tuple[str, ...]

    def svg(self, y=0):
        return (f'<svg xmlns="http://www.w3.org/2000/svg" x="0" y="{y}" width="{WIDTH}" height="{self.height}" '
                f'viewBox="0 0 {WIDTH} {self.height}" role="img" data-drawing-id="{self.drawing_id}">'
                f'<title>{escape(self.title)}</title>{self.marks}</svg>')


@dataclass(frozen=True)
class Sheet:
    sheet_id: str
    source_revision: int
    candidate_id: str
    candidate_revision: int
    program_sha: str
    source_model_sha: str
    unit_source: str
    trace: tuple[str, ...]
    views: tuple[View, ...]
    # Set only on the single-view files of a drawing set (see view_svg); the full sheet leaves them empty.
    spatial_json_sha256: str = ''
    view_id: str = ''

    @property
    def attrs(self):
        extra = ''.join((f' data-view-id="{escape(self.view_id, quote=True)}"' if self.view_id else '',
                         f' data-spatial-json-sha256="{self.spatial_json_sha256}"' if self.spatial_json_sha256 else ''))
        return (f'data-sheet-id="{self.sheet_id}" data-source-revision="{self.source_revision}" '
                f'data-candidate-id="{escape(self.candidate_id, quote=True)}" '
                f'data-candidate-revision="{self.candidate_revision}" data-unit="m" '
                f'data-unit-source="{escape(self.unit_source, quote=True)}" '
                f'data-program-sha256="{self.program_sha}" data-source-model-sha256="{self.source_model_sha}"' + extra)

    def view_svg(self, suffix, spatial_json_sha256):
        """One drawing (P01 / E01 / S01) as a stand-alone SVG carrying the same trace block, sheet id and the
        SHA-256 of the Spatial JSON it was derived from."""
        view = next(v for v in self.views if v.drawing_id.rsplit('/', 1)[-1] == suffix)
        return replace(self, views=(view,), spatial_json_sha256=spatial_json_sha256, view_id=suffix).svg()

    def svg(self):
        rows = ['<title>Exhibit OS 기본설계 시트</title>', f'<style>{STYLE}</style>']
        y = 39
        rows.append(text(16, y, 'Exhibit OS · 기본설계 시트', cls='hero'))

        def notes(lines):
            nonlocal y
            for note in lines:
                for segment in wrap(note, width=54, replace_whitespace=True) or ['']:
                    y += 19
                    rows.append(text(16, y, segment, cls='small'))

        notes(self.trace)
        for view in self.views:
            y += 23
            rows.append(line((16, y), (WIDTH - 16, y), 'dim'))
            y += 25
            rows.append(text(16, y, f'{view.drawing_id.rsplit("/", 1)[-1]}  ·  {view.title}', cls='heading'))
            notes((view.caption,))
            rows.append(view.svg(y + 4))
            y += view.height + 3
            notes(view.notes)
        y += 28
        return (f'<svg xmlns="http://www.w3.org/2000/svg" xml:lang="ko" width="{WIDTH}" height="{y}" '
                f'viewBox="0 0 {WIDTH} {y}" {self.attrs}><rect width="100%" height="100%" fill="#fff"/>'
                + ''.join(rows) + '</svg>')

    def html(self):
        notice, *trace_rows = self.trace
        trace = ''.join(f'<li>{escape(note)}</li>' for note in trace_rows)
        sections = []
        for view in self.views:
            notes = ''.join(f'<li>{escape(note)}</li>' for note in view.notes)
            sections.append(
                f'<section><h2><span>{view.drawing_id.rsplit("/", 1)[-1]}</span> {escape(view.title)}</h2>'
                f'<p>{escape(view.caption)}</p><figure>{view.svg()}</figure><ul>{notes}</ul></section>')
        return f'''<!doctype html><html lang="ko"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>기본설계 시트 | {self.sheet_id}</title>
<style>{STYLE}
*{{box-sizing:border-box}}body{{margin:0;background:#e9eef1;color:#243641;font:16px/1.55 'Malgun Gothic',system-ui,sans-serif}}
main{{max-width:1050px;margin:auto;padding:clamp(12px,3vw,32px)}}
header,section{{background:#fff;border:1px solid #c7d2d9;padding:clamp(12px,2vw,24px);overflow-wrap:anywhere}}
header{{border-top:5px solid #294c65;margin-bottom:12px}}section{{margin-bottom:12px;break-inside:avoid}}
h1,h2,p,figure,ul{{margin:0}}h1{{font-size:clamp(23px,4vw,32px);line-height:1.2}}
.notice{{margin-top:10px;color:#743e19;font-weight:700}}
h2{{font-size:20px}}h2 span{{color:#2d5a73;font-size:14px;margin-right:8px}}
header ul,section ul{{font-size:14px;padding-left:1.3em}}header ul{{margin-top:12px}}
section p{{color:#495b66;font-size:14px;margin:4px 0 8px}}figure{{background:#fff;border-top:1px solid #d9e2e7}}
figure svg{{display:block;width:100%;height:auto;max-width:800px;margin:auto}}
@media screen and (min-width:960px){{
 header ul{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));column-gap:32px}}
 .views{{display:grid;grid-template-columns:minmax(0,1.12fr) minmax(0,1fr);gap:12px;align-items:start}}
 .views section{{margin-bottom:0}}.views section:first-child{{grid-row:span 2}}
}}
@media screen and (max-width:520px){{svg text, svg .small{{font-size:19px}}}}
@media print{{@page{{size:A3 portrait;margin:10mm}}body{{background:white}}main{{max-width:none;padding:0}}section{{padding:10px}}figure svg{{max-width:550px}}}}
</style><main {self.attrs}><header><h1>Exhibit OS · 기본설계 시트</h1>
<p class="notice">{escape(notice)}</p><ul>{trace}</ul></header>
<div class="views">{''.join(sections)}</div></main></html>'''


def make_sheet(model, candidate_id, source, program_sha, version, start, end, *, unit_source):
    site_data = model['site']
    source_project_id, source_revision, source_model_sha = source
    site = Polygon(site_data['boundary'])
    cut = LineString([start, end])
    inside = spans(cut, site)
    if not inside:
        raise ValueError('절단선 A–A′가 현장 내부를 통과해야 합니다. 경계에 닿기만 하는 선은 사용할 수 없습니다.')
    # Keep endpoints near the drawing; otherwise large empty extensions obscure all views.
    if cut.length > 4 * dist(site.bounds[:2], site.bounds[2:]):
        raise ValueError('절단선이 현장에 비해 너무 깁니다. 현장 경계 인근에 시작점과 끝점을 지정하세요.')

    assets = [(asset, asset_shape(asset)) for asset in model['assets']]
    entities = [(row['id'], Polygon(row['polygon']), 0.0, None) for row in site_data['obstacles']]
    entities += [(row['id'], shape, row['position'][2], row['dimensions_m'][2]) for row, shape in assets]
    # One number per entity, by entity ID, so P01 / E01 / S01 and their notes agree.
    ranked = sorted(range(len(entities)), key=lambda i: (entities[i][0], i))
    numbers = [ranked.index(i) + 1 for i in range(len(entities))]
    objects = [(number, *entity) for number, entity in zip(numbers, entities)]
    ids = ('엔티티 번호(ID순) ' + ' · '.join(f'{n:02d} {key}' for n, key in sorted((n, e[0]) for n, e in zip(numbers, entities)))
           if entities else '배치된 전시품·장애물 없음')

    def by_position(row):
        return row[2], row[1]

    elevation = sorted(((n, key, p.bounds[0], p.bounds[2], base, h) for n, key, p, base, h in objects),
                       key=by_position)
    section = sorted(((n, key, a, b, base, h) for n, key, p, base, h in objects for a, b in spans(cut, p)),
                     key=by_position)
    left, low, right, high = site.bounds
    height = site_data.get('height_m')
    if not isinstance(height, (float, int)) or not isfinite(height) or height <= 0:
        height = None
    sheet_id = f'DS-{candidate_id}-{canonical_sha([version, start, end])[:12]}'
    trace = (
        '미승인 개념 설계 · 시공용 아님 · 실측·안전·법규·권리 확인 별도',
        '리비전 스냅샷 · 다운로드 사본은 자동 갱신되지 않습니다.',
        f'시트 {sheet_id} | 후보 프로젝트 {model["project_id"]} / {model["case_id"]}',
        f'원본 프로젝트 {source_project_id} R{source_revision} | 후보 {candidate_id} R{model["revision"]}',
        '입력 프로그램 SHA-256: ' + program_sha,
        f'도면 단위 m · 근거: {unit_source} · 로컬 XY / Z↑ · 인쇄 축척 아님',
        f'입력 근거: {site_data["evidence"]} [{site_data["status"]}]',
        ('자료: 합성 예제 · 실측 아님' if site_data.get('source_kind') == 'synthetic_fixture'
         else '자료: 미검증 입력 · 원도면 단위 및 실제 치수 별도 확인'),
        ('층고 미확인 · 수직 여유 미검증' if height is None
         else f'층고 {measure(height)} · 입력 site.height_m의 가정값 · 수직 여유 실측 아님'),
    )
    look = '시선: 평면도 화살표 방향 (A→A′ 왼쪽)'
    unknown = '굵은 갈색 점선: 높이 미확인(바닥 위치만 표기)'
    views = (
        View(f'{sheet_id}/P01', '평면도',
             '회색 면: 존 · 파랑: 전시품 · 갈색: 장애물 · 번호: 엔티티 ID순(E01·S01 공통) · '
             '갈색 점선: A–A′ · 갈색 화살표: 단면 시선 방향 · 회색 점선: 개념 동선', 308,
             plan_svg(model, site, cut, inside, assets, numbers),
             (f'현장 전체 범위 X {measure(right-left)} × Y {measure(high-low)} | 면적 {site.area:.2f} m²',
              f'절단선 A {point_label(start)} → A′ {point_label(end)} (m)',
              f'단면 시선 방향 {view_label(cut)} (m 좌표 단위벡터) · A→A′ 진행의 왼쪽 90° · A는 S01 왼쪽',
               ids, '입출점 채움: 경로망 반영 · 빈 원(*): 미계산 · 물음표(?): 계산 범위 미확인') + route_notes(model)),
        View(f'{sheet_id}/E01', '입면도',
             f'−Y에서 +Y를 바라본 개념 정투영 · 겹침/가림 미해석 · 점선: 입력 층고 · {unknown} · 번호: P01과 동일',
             227, profile_svg([(left, right)], elevation, height, (left, right)), object_notes(elevation)),
        View(f'{sheet_id}/S01', '단면도 A–A′',
             f'A → A′ 수평 거리 / Z 높이 · 절단면만 표시 · 배경 미표기 · {look} · {unknown} · 번호: P01과 동일',
             227, profile_svg(inside, section, height, (0, cut.length), section=True, look=look),
             tuple(f'현장 내부 {idx} | A 기준 {measure(a)} → {measure(b)} | 절단 길이 {measure(b-a)}'
                   for idx, (a, b) in enumerate(inside, 1)) + object_notes(section, section=True)),
    )
    return Sheet(sheet_id, source_revision, candidate_id, model['revision'], program_sha, source_model_sha,
                 unit_source, trace, views)
