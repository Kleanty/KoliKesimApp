"""
DXF / SVG üretim modülü
DXF & SVG export module

Gerçek ölçekte (mm), CUT/FOLD/MARK katmanlı,
üretime uygun DXF ve SVG dosyaları üretir.

DXF  -> ana üretim çıktısı
SVG  -> önizleme / uyumlu lazer çıktısı

Yapay zeka içermez.
"""

from pathlib import Path

import ezdxf

from .kerf import chain_lines
from .geometry import (
    FlatPattern,
    LAYER_CUT,
    LAYER_FOLD,
    LAYER_MARK,
)


# ============================================================================
# KATMAN RENKLERİ (DXF / ACI)
# ============================================================================

_LAYER_COLORS = {
    LAYER_CUT: 1,       # Red
    LAYER_FOLD: 5,      # Blue
    LAYER_MARK: 3,      # Green
    "SHEET": 8,         # Gray
}


# ============================================================================
# KATMAN ÇİZGİ TİPLERİ (DXF)
# ============================================================================

_LAYER_LINETYPES = {
    LAYER_CUT: "CONTINUOUS",
    LAYER_FOLD: "DASHED",
    LAYER_MARK: "DASHDOT",
    "SHEET": "CONTINUOUS",
}


# ============================================================================
# SVG SATIR İÇİ (INLINE) STİLLERİ - Lazer Yazılımları İle %100 Uyumluluk
# ============================================================================

_SVG_INLINE_STYLES = {
    LAYER_CUT: 'stroke="#E53935" stroke-width="0.5" fill="none"',
    LAYER_FOLD: 'stroke="#1976D2" stroke-width="0.5" fill="none" stroke-dasharray="4,2"',
    LAYER_MARK: 'stroke="#2E7D32" stroke-width="0.5" fill="none" stroke-dasharray="2,2"',
    "SHEET": 'stroke="#777777" stroke-width="0.5" fill="none" stroke-dasharray="8,4"',
}


# ============================================================================
# DXF DOKÜMANI HAZIRLAMA
# ============================================================================

def _create_dxf_document():
    """
    Yeni DXF dokümanı oluşturur.

    Birimler:
        mm

    Layer:
        CUT
        FOLD
        MARK
        SHEET
    """

    doc = ezdxf.new(
        dxfversion="R2010"
    )

    doc.units = ezdxf.units.MM
    doc.header["$INSUNITS"] = ezdxf.units.MM

    if "DASHED" not in doc.linetypes:
        doc.linetypes.add(
            "DASHED",
            pattern=[0.6, 0.4, -0.2],
        )

    if "DASHDOT" not in doc.linetypes:
        doc.linetypes.add(
            "DASHDOT",
            pattern=[0.6, 0.4, -0.1, 0.0, -0.1],
        )

    for layer_name in (
        LAYER_CUT,
        LAYER_FOLD,
        LAYER_MARK,
    ):
        if layer_name not in doc.layers:
            doc.layers.add(
                name=layer_name,
                color=_LAYER_COLORS[layer_name],
                linetype=_LAYER_LINETYPES[layer_name],
            )

    return doc



# ============================================================================
# KONTÜR BİRLEŞTİRME (lazer için): ayrı LINE yerine LWPOLYLINE
# ============================================================================

_WRITE_ORDER = (LAYER_MARK, LAYER_FOLD, LAYER_CUT)   # önce işaret/katlama, EN SON kesim


def _add_pattern_to_dxf(modelspace, pattern, transform=None):
    """Açınımı katman sırasıyla (MARK, FOLD, CUT) birleştirilmiş kontürler olarak yazar.

    Lazer yazılımları katmanı/nesneyi dosya sırasıyla işler; kesimi sona almak,
    parça düşmeden önce katlama çizgilerinin çizilmesini garanti eder.
    """
    for layer in _WRITE_ORDER:
        layer_lines = [ln for ln in pattern.lines if ln.layer == layer]
        for points, closed in chain_lines(layer_lines):
            if transform is not None:
                points = [transform(p) for p in points]
            if len(points) < 2:
                continue
            modelspace.add_lwpolyline(points, close=closed, dxfattribs={"layer": layer})


# ============================================================================
# FLAT PATTERN -> DXF
# ============================================================================

def export_flat_pattern_to_dxf(
    pattern: FlatPattern,
    filepath: str,
) -> str:
    """
    Tek bir FlatPattern nesnesini DXF olarak kaydeder.
    """

    doc = _create_dxf_document()
    modelspace = doc.modelspace()

    _add_pattern_to_dxf(modelspace, pattern)

    output_path = Path(filepath)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(str(output_path))

    return str(output_path)


# ============================================================================
# NESTED SHEET -> DXF
# ============================================================================

def export_nested_sheet_to_dxf(
    pattern: FlatPattern,
    placements,
    sheet_width: float,
    sheet_height: float,
    filepath: str,
    include_sheet_outline: bool = True,
) -> str:
    """
    Nesting sonucunu tek DXF dosyasına aktarır.
    """

    doc = _create_dxf_document()
    modelspace = doc.modelspace()

    if include_sheet_outline:
        if "SHEET" not in doc.layers:
            doc.layers.add(
                name="SHEET",
                color=_LAYER_COLORS["SHEET"],
                linetype=_LAYER_LINETYPES["SHEET"],
            )

        sheet_corners = [
            (0.0, 0.0),
            (sheet_width, 0.0),
            (sheet_width, sheet_height),
            (0.0, sheet_height),
            (0.0, 0.0),
        ]

        for p1, p2 in zip(
            sheet_corners[:-1],
            sheet_corners[1:],
        ):
            modelspace.add_line(
                p1,
                p2,
                dxfattribs={
                    "layer": "SHEET",
                },
            )

    pattern_width = pattern.width

    for placement in placements:
        offset_x = placement.x
        offset_y = placement.y
        rotated = bool(placement.rotated)

        def transform(p, _rot=rotated, _ox=offset_x, _oy=offset_y):
            x, y = p
            if _rot:
                x, y = y, pattern_width - x
            return (x + _ox, y + _oy)

        _add_pattern_to_dxf(modelspace, pattern, transform)

    output_path = Path(filepath)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(str(output_path))

    return str(output_path)


# ============================================================================
# FLAT PATTERN -> SVG (Inline Style)
# ============================================================================

def export_flat_pattern_to_svg(
    pattern: FlatPattern,
    filepath: str,
) -> str:
    """
    Tek bir flat pattern'i SVG olarak dışa aktarır.
    LaserWeb/LaserGRBL uyumu için inline stil kullanılır.
    """

    width = pattern.width
    height = pattern.height

    svg_lines = [
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" '
            f'viewBox="0 0 {width} {height}" '
            f'width="{width}mm" '
            f'height="{height}mm">'
        ),
        '  <g id="FlatPattern">',
    ]

    for line in pattern.lines:
        if line.layer not in (
            LAYER_CUT,
            LAYER_FOLD,
            LAYER_MARK,
        ):
            continue

        x1, y1 = round(line.p1[0], 4), round(height - line.p1[1], 4)   # SVG'de Y aşağı doğru; DXF ile aynı yönelim için çevir
        x2, y2 = round(line.p2[0], 4), round(height - line.p2[1], 4)
        style_attr = _SVG_INLINE_STYLES.get(line.layer, "")

        svg_lines.append(
            (
                f'    <line '
                f'x1="{x1}" '
                f'y1="{y1}" '
                f'x2="{x2}" '
                f'y2="{y2}" '
                f'class="{line.layer}" '
                f'{style_attr} />'
            )
        )

    svg_lines.append("  </g>")
    svg_lines.append("</svg>")

    output_path = Path(filepath)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with open(
        output_path,
        "w",
        encoding="utf-8",
    ) as file:
        file.write("\n".join(svg_lines))

    return str(output_path)


# ============================================================================
# NESTED SHEET -> SVG (Inline Style)
# ============================================================================

def export_nested_sheet_to_svg(
    pattern: FlatPattern,
    placements,
    sheet_width: float,
    sheet_height: float,
    filepath: str,
    include_sheet_outline: bool = True,
) -> str:
    """
    Nesting sonucunu tek SVG dosyasına aktarır.
    LaserWeb/LaserGRBL uyumu için inline stil kullanılır.
    """

    pattern_width = pattern.width

    svg_lines = [
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" '
            f'viewBox="0 0 {sheet_width} {sheet_height}" '
            f'width="{sheet_width}mm" '
            f'height="{sheet_height}mm">'
        ),
    ]

    # Levha sınırı
    if include_sheet_outline:
        sheet_style = _SVG_INLINE_STYLES["SHEET"]
        svg_lines.append(
            (
                f'  <rect '
                f'x="0" '
                f'y="0" '
                f'width="{sheet_width}" '
                f'height="{sheet_height}" '
                f'class="SHEET" '
                f'{sheet_style} />'
            )
        )

    svg_lines.append('  <g id="NestedSheet">')

    # Nesting geometrileri
    for placement in placements:
        offset_x = placement.x
        offset_y = placement.y
        rotated = bool(placement.rotated)

        for line in pattern.lines:
            if line.layer not in (
                LAYER_CUT,
                LAYER_FOLD,
                LAYER_MARK,
            ):
                continue

            p1 = line.p1
            p2 = line.p2

            # 90° dönüş
            if rotated:
                p1 = (
                    p1[1],
                    pattern_width - p1[0],
                )
                p2 = (
                    p2[1],
                    pattern_width - p2[0],
                )

            # Offset
            transformed_p1 = (
                p1[0] + offset_x,
                p1[1] + offset_y,
            )
            transformed_p2 = (
                p2[0] + offset_x,
                p2[1] + offset_y,
            )

            style_attr = _SVG_INLINE_STYLES.get(line.layer, "")

            svg_lines.append(
                (
                    f'    <line '
                    f'x1="{round(transformed_p1[0], 4)}" '
                    f'y1="{round(sheet_height - transformed_p1[1], 4)}" '
                    f'x2="{round(transformed_p2[0], 4)}" '
                    f'y2="{round(sheet_height - transformed_p2[1], 4)}" '
                    f'class="{line.layer}" '
                    f'{style_attr} />'
                )
            )

    svg_lines.append("  </g>")
    svg_lines.append("</svg>")

    output_path = Path(filepath)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with open(
        output_path,
        "w",
        encoding="utf-8",
    ) as file:
        file.write("\n".join(svg_lines))

    return str(output_path)

# ============================================================================
# NESTED SHEET -> PDF (bağımlılıksız, vektör, gerçek ölçek)
# ============================================================================

_PDF_STYLES = {
    # layer: (R, G, B, dash-array or None)
    LAYER_CUT: (0.898, 0.224, 0.208, None),
    LAYER_FOLD: (0.098, 0.463, 0.824, (4, 2)),
    LAYER_MARK: (0.180, 0.490, 0.196, (2, 2)),
    "SHEET": (0.467, 0.467, 0.467, (8, 4)),
}


def export_nested_sheet_to_pdf(
    pattern: FlatPattern,
    placements,
    sheet_width: float,
    sheet_height: float,
    filepath: str,
    include_sheet_outline: bool = True,
) -> str:
    """
    Nesting sonucunu tek sayfalık, vektörel ve 1:1 ölçekli PDF olarak yazar
    (Pacdora/ArtiosCAD benzeri 'PDF dieline' çıktısı; baskı/onay için).

    Harici kütüphane gerektirmez: minimal PDF 1.4 doğrudan yazılır.
    Sayfa boyutu = levha boyutu (mm -> pt, 72/25.4). Y ekseni DXF/SVG ile
    aynı yönde görünsün diye çevrilir.
    """

    k = 72.0 / 25.4
    page_w = sheet_width * k
    page_h = sheet_height * k
    pattern_width = pattern.width

    def pt(x, y):
        return x * k, page_h - y * k  # üstten alta (SVG ile aynı yön)

    # Katmana göre grupla ki stil komutları az olsun
    by_layer = {LAYER_CUT: [], LAYER_FOLD: [], LAYER_MARK: []}
    for placement in placements:
        rotated = bool(placement.rotated)
        for line in pattern.lines:
            if line.layer not in by_layer:
                continue
            p1, p2 = line.p1, line.p2
            if rotated:
                p1 = (p1[1], pattern_width - p1[0])
                p2 = (p2[1], pattern_width - p2[0])
            by_layer[line.layer].append((
                pt(p1[0] + placement.x, p1[1] + placement.y),
                pt(p2[0] + placement.x, p2[1] + placement.y),
            ))

    ops = []

    def style(layer):
        r, g, b, dash = _PDF_STYLES[layer]
        ops.append(f"{r:.3f} {g:.3f} {b:.3f} RG 0.5 w")
        if dash:
            ops.append(f"[{dash[0]} {dash[1]}] 0 d")
        else:
            ops.append("[] 0 d")

    if include_sheet_outline:
        style("SHEET")
        ops.append(f"0 0 {page_w:.3f} {page_h:.3f} re S")

    for layer in (LAYER_MARK, LAYER_FOLD, LAYER_CUT):  # CUT en üstte
        if not by_layer[layer]:
            continue
        style(layer)
        for (x1, y1), (x2, y2) in by_layer[layer]:
            ops.append(f"{x1:.3f} {y1:.3f} m {x2:.3f} {y2:.3f} l S")

    stream = "\n".join(ops).encode("ascii")

    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        (f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {page_w:.3f} {page_h:.3f}] "
         f"/Contents 4 0 R /Resources << >> >>").encode("ascii"),
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
    ]

    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, body in enumerate(objs, start=1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + body + b"\nendobj\n"
    xref_pos = len(out)
    out += f"xref\n0 {len(objs) + 1}\n".encode()
    out += b"0000000000 65535 f \n"
    for off in offsets:
        out += f"{off:010d} 00000 n \n".encode()
    out += (f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref_pos}\n%%EOF\n").encode()

    output_path = Path(filepath)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(bytes(out))
    return str(output_path)
