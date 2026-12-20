"""
Lazer kerf (kesim payı) telafisi ve kontür birleştirme yardımcıları.

Lazer ışını çizgi üzerinde ortalanır ve ~kerf kadar malzeme yakar; parça her
kesilen kenardan kerf/2 küçülür, delik/yuvalar ise kerf/2 büyür. Telafi, kesim
konturunu parçanın dışına doğru kerf/2 öteler (mitre köşe: dik köşeler dik kalır).
Katlama (FOLD) ve işaret (MARK) çizgileri DEĞİŞMEZ.

Tipik kerf: CO2 ~0.15-0.30 mm, diyot ~0.25-0.50 mm (malzeme ve odağa göre).
Varsayılan 0'dır (kapalı); test kesimiyle ölçüp girin.
"""

from __future__ import annotations

from typing import Dict, List, Tuple

from shapely.geometry import Polygon
from shapely.ops import unary_union

from .geometry import (
    FlatPattern, Line, LAYER_CUT, LAYER_FOLD, LAYER_MARK,
    _geometry_boundaries_to_cut, optimize_lines,
)

Point = Tuple[float, float]


def apply_kerf_compensation(pattern: FlatPattern, kerf_mm: float) -> FlatPattern:
    """Kesim konturunu kerf/2 dışa öteleyip yeni bir FlatPattern döndürür."""
    kerf = float(kerf_mm)
    if kerf < 0 or kerf > 2.0:
        raise ValueError("Kerf 0 ile 2 mm arasında olmalıdır.")
    if kerf == 0 or not pattern.polygons:
        return pattern

    union = unary_union(pattern.polygons)
    grown = union.buffer(kerf / 2.0, join_style=2, mitre_limit=5.0)  # 2 = mitre
    cuts = _geometry_boundaries_to_cut(grown)
    others = [ln for ln in pattern.lines if ln.layer != LAYER_CUT]

    # Sınırlayıcı kutu (bounds) polygonlardan hesaplanır -> büyütülmüş dış hatla
    # tutarlı olsun diye polygonlar da büyütülmüş birleşim parçalarıyla değiştirilir.
    parts = list(getattr(grown, "geoms", [grown]))
    new = FlatPattern(
        lines=optimize_lines(cuts + others),
        box_type=pattern.box_type,
        polygons=parts,
        mark_lines=list(pattern.mark_lines),
    )
    new.update_dimensions()
    return new.normalize()


def _key(p: Point) -> Tuple[int, int]:
    return (round(p[0] * 1000), round(p[1] * 1000))


def chain_lines(lines: List[Line]) -> List[Tuple[List[Point], bool]]:
    """Ayrı doğru parçalarını sürekli kontürlere (polyline) birleştirir.

    Döner: [(noktalar, kapalı_mı), ...]. Deterministiktir. Lazer yazılımı her
    kontürü tek hamlede keser (ayrı LINE'lara göre daha hızlı, köşelerde yanık yok).
    """
    edges = []
    adj: Dict[Tuple[int, int], List[int]] = {}
    pts: Dict[Tuple[int, int], Point] = {}
    for ln in lines:
        a, b = _key(ln.p1), _key(ln.p2)
        if a == b:
            continue
        i = len(edges)
        edges.append((a, b))
        pts.setdefault(a, ln.p1)
        pts.setdefault(b, ln.p2)
        adj.setdefault(a, []).append(i)
        adj.setdefault(b, []).append(i)

    used = [False] * len(edges)
    chains: List[Tuple[List[Point], bool]] = []

    def walk(start):
        path = [start]
        cur = start
        while True:
            nxt = None
            for ei in adj[cur]:
                if not used[ei]:
                    nxt = ei
                    break
            if nxt is None:
                break
            used[nxt] = True
            a, b = edges[nxt]
            cur = b if a == cur else a
            path.append(cur)
        return path

    # önce uç noktalar (derece != 2), sonra kalan döngüler
    starts = sorted(k for k, v in adj.items() if len(v) != 2)
    for s in starts + sorted(adj):
        while any(not used[e] for e in adj[s]):
            path = walk(s)
            closed = len(path) > 2 and path[0] == path[-1]
            plist = [pts[k] for k in path]
            if closed:
                plist = plist[:-1]
            chains.append((plist, closed))
    return chains
