
from kolikesimapp.core.box_factory import generate_pattern
from kolikesimapp.core.exporters import export_nested_sheet_to_pdf
from kolikesimapp.core.models import BoxParams, Material


def _pattern():
    return generate_pattern(BoxParams(box_type="0201", length=300, width=200, height=150), Material(thickness=3.0))


class _P:
    def __init__(self, x, y, rotated=False):
        self.x, self.y, self.rotated = x, y, rotated


def test_pdf_is_valid_and_scaled_1_to_1(tmp_path):
    pat = _pattern()
    out = export_nested_sheet_to_pdf(pat, [_P(10, 10), _P(10, 600, True)], 1000, 2000, str(tmp_path / "a.pdf"))
    data = open(out, "rb").read()
    assert data.startswith(b"%PDF-1.4") and data.rstrip().endswith(b"%%EOF")
    # MediaBox = levha boyutu (mm -> pt)
    assert b"/MediaBox [0 0 2834.646 5669.291]" in data
    # xref offset'i gerçekten 'xref' satırını göstermeli
    pos = int(data.split(b"startxref\n")[1].split()[0])
    assert data[pos:pos + 4] == b"xref"
    assert b" m " in data and b" l S" in data


def test_pdf_without_sheet_outline(tmp_path):
    pat = _pattern()
    a = open(export_nested_sheet_to_pdf(pat, [_P(0, 0)], 1000, 2000, str(tmp_path / "a.pdf"), True), "rb").read()
    b = open(export_nested_sheet_to_pdf(pat, [_P(0, 0)], 1000, 2000, str(tmp_path / "b.pdf"), False), "rb").read()
    assert len(a) > len(b)
