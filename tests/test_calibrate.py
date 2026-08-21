# -*- coding: utf-8 -*-
"""巷道传播模型校准脚本单元测试。"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "3_Field_Test"))
import calibrate_tunnel_model as ctm  # noqa: E402


def _synthetic(n_true, p0_true, n_pts=20, seed=7, d_min=5, d_max=100):
    rng = np.random.default_rng(seed)
    d = np.geomspace(d_min, d_max, n_pts)
    y = p0_true - 10 * n_true * np.log10(d) + rng.normal(0, 0.5, n_pts)
    return d, y


def test_fit_recovers_design_n():
    d, y = _synthetic(n_true=1.6, p0_true=-30.0)
    n, p0, r2, *_ = ctm.fit_tunnel_model(d, y)
    assert abs(n - 1.6) < 0.1
    assert abs(p0 + 30.0) < 1.0
    assert r2 > 0.98


def test_fit_recovers_waveguide_n_under_two():
    d, y = _synthetic(n_true=1.2, p0_true=-25.0)
    n, *_ = ctm.fit_tunnel_model(d, y)
    assert abs(n - 1.2) < 0.1


def test_fit_recovers_free_space_n_two():
    d, y = _synthetic(n_true=2.0, p0_true=-35.0)
    n, *_ = ctm.fit_tunnel_model(d, y)
    assert abs(n - 2.0) < 0.1


def test_load_template_csv():
    tpl = Path(__file__).resolve().parent.parent / "3_Field_Test" / "field_test_template.csv"
    d, y, f = ctm.load_data(str(tpl))
    assert d.size == y.size == f.size
    assert d.size >= 10
    assert np.all(d > 0)
