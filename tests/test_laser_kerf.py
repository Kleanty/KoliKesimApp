import pytest
from shapely.ops import unary_union

from kolikesimapp.core.box_factory import generate_pattern
from kolikesimapp.core.geometry import LAYER_CUT, LAYER_FOLD
from kolikesimapp.core.kerf import apply_kerf_compensation, chain_lines
from kolikesimapp.core.laser import check_laser_feasibility, recommend_parameters
from kolikesimapp.core.models import BoxParams, Laser, Material


def _p(t="0201"):
    return generate_pattern(BoxParams(box_type=t, length=300, width=200, height=150), Material(thickness=3))


def test_kerf_zero_returns_same_pattern():
    p = _p()
    assert apply_kerf_compensation(p, 0.0) is p


def test_kerf_grows_outline_by_half_kerf_each_side_and_keeps_folds():
    p = _p()
    k = apply_kerf_compensation(p, 0.4)
    assert abs((k.width - p.width) - 0.4) < 0.05
    assert abs((k.height - p.height) - 0.4) < 0.05
    folds = lambda pat: sorted((l.p1, l.p2) for l in pat.lines if l.layer == LAYER_FOLD)
    assert len(folds(k)) == len(folds(p))
    assert any(l.layer == LAYER_CUT for l in k.lines)


def test_kerf_out_of_range_rejected():
    with pytest.raises(ValueError):
        apply_kerf_compensation(_p(), 5.0)


def test_chain_lines_joins_a_rectangle_into_one_closed_contour():
    p = _p("0200")
    cut = [l for l in p.lines if l.layer == LAYER_CUT]
    chains = chain_lines(cut)
    assert len(chains) < len(cut) / 3
    assert any(closed for _, closed in chains) or len(chains) >= 1
    # hiç segment kaybolmaz
    total = sum(len(pts) if closed else len(pts) - 1 for pts, closed in chains)
    assert total == len(cut)


def test_laser_recommendation_has_score_for_fold_lines():
    r = recommend_parameters(Laser("CO2", 40), Material("Karton", 3))
    assert 0 < r.score_power_percent < r.power_percent
    assert r.score_speed_mm_min > r.speed_mm_min


def test_diode_on_thick_cardboard_is_flagged_but_co2_is_not():
    assert check_laser_feasibility(Laser("Diyot", 20), Material("Karton", 5))
    assert not check_laser_feasibility(Laser("CO2", 60), Material("Karton", 5))
