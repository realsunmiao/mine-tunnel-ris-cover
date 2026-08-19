"""Unit tests for the mine-tunnel hybrid coverage link budget model."""

import json
import os
import sys

import numpy as np
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
SIM_DIR = os.path.join(os.path.dirname(HERE), "1_Link_Budget")
sys.path.insert(0, SIM_DIR)

from link_budget import (  # noqa: E402
    DEFAULT_PARAMS,
    THRESHOLD_EDGE_DBM,
    THRESHOLD_GOOD_DBM,
    THRESHOLD_WEAK_DBM,
    build_configs,
    compute_rsrp_db,
    coverage_distance,
    fsl_db,
    tunnel_path_loss_db,
)

RESULTS_DIR = os.path.join(SIM_DIR, "results")


# --------------------------------------------------------------------------
# Propagation model
# --------------------------------------------------------------------------


def test_fsl_reference_value():
    # FSL at 1 GHz, 100 m: 32.44 + 60 - 20 = 72.44 dB (textbook)
    assert fsl_db(1.0, 100.0) == pytest.approx(72.44, abs=0.01)


def test_fsl_increases_with_distance():
    d = np.linspace(2, 500, 50)
    pl = fsl_db(1.8, d)
    assert np.all(np.diff(pl) > 0)
    assert pl[0] < pl[-1]


def test_tunnel_loss_monotonic():
    d = np.linspace(1, 150, 300)
    pl = tunnel_path_loss_db(1.8, d, 1.0, 1.6)
    assert np.all(np.diff(pl) >= 0)


def test_tunnel_loss_slower_than_free_space():
    # tunnel exponent n < 2 => marginal attenuation below free space
    rate_tunnel = (tunnel_path_loss_db(1.8, 100.0, 1.0, 1.6)
                   - tunnel_path_loss_db(1.8, 50.0, 1.0, 1.6)) / 50.0
    rate_fs = (fsl_db(1.8, 100.0) - fsl_db(1.8, 50.0)) / 50.0
    assert rate_tunnel < rate_fs


def test_higher_frequency_larger_loss():
    pl_lo = tunnel_path_loss_db(1.8, 100.0, 1.0, 1.6)
    pl_hi = tunnel_path_loss_db(2.6, 100.0, 1.0, 1.9)
    assert pl_hi > pl_lo


# --------------------------------------------------------------------------
# RSRP computation
# --------------------------------------------------------------------------


def test_rsrp_matches_hand_calculation():
    p = dict(DEFAULT_PARAMS)
    p["freq_ghz"] = 1.8
    p["coupling_db"] = -25.0
    p["cable_len_m"] = 20.0
    p["cable_loss_db_per_m"] = 0.06
    p["terminal_gain_db"] = 10.0
    rsrp = compute_rsrp_db(p, 50.0)
    p_tap = 43.0 - 25.0 - 0.1
    p_rad = p_tap - 0.06 * 20.0
    pl = tunnel_path_loss_db(1.8, 50.0, 1.0, 1.6)
    assert rsrp == pytest.approx(
        p_rad + 10.0 - pl - p["margin_db"], abs=1e-9)


def test_rsrp_decreases_with_depth():
    p = dict(DEFAULT_PARAMS)
    p["terminal_gain_db"] = 14.0
    d = np.linspace(5, 100, 50)
    rsrp = compute_rsrp_db(p, d)
    assert np.all(np.diff(rsrp) < 0)


def test_higher_gain_gives_better_rsrp():
    d = 80.0
    p = dict(DEFAULT_PARAMS)
    p["terminal_gain_db"] = 10.0
    r_ant = compute_rsrp_db(p, d)
    p["terminal_gain_db"] = 14.0
    r_ris = compute_rsrp_db(p, d)
    assert r_ris > r_ant


def test_coverage_distance_behavior():
    d = np.linspace(1, 100, 100)
    rsrp = -np.linspace(80, 130, 100)  # decreasing
    assert coverage_distance(rsrp, d, -105.0) == pytest.approx(
        d[np.where(rsrp >= -105.0)[0][-1]])
    assert coverage_distance([-120.0] * 10, d[:10], -105.0) == 0.0


# --------------------------------------------------------------------------
# Simulation conclusions (recorded results)
# --------------------------------------------------------------------------


def test_recommended_config_covers_100m_with_margin():
    # 1.8 GHz + 1-bit passive RIS must cover 100 m with margin > 40 dB
    p = dict(DEFAULT_PARAMS)
    p.update({"freq_ghz": 1.8, "terminal_gain_db": 14.0,
              "cable_loss_db_per_m": 0.06, "tunnel_exp": 1.6})
    d = np.linspace(1, 100, 400)
    rsrp = compute_rsrp_db(p, d)
    assert coverage_distance(rsrp, d, THRESHOLD_EDGE_DBM) >= 99.0
    margin = float(rsrp[np.argmin(np.abs(d - 100.0))]) - THRESHOLD_EDGE_DBM
    assert margin > 40.0


def test_lower_frequency_better_than_higher():
    d = 80.0
    lo = dict(DEFAULT_PARAMS, freq_ghz=1.8, terminal_gain_db=14.0,
              cable_loss_db_per_m=0.06, tunnel_exp=1.6)
    hi = dict(DEFAULT_PARAMS, freq_ghz=2.6, terminal_gain_db=14.0,
              cable_loss_db_per_m=0.09, tunnel_exp=1.9)
    assert compute_rsrp_db(lo, d) > compute_rsrp_db(hi, d) + 5.0


def test_all_configs_cover_100m():
    # near-end coupling provides ample power; every swept config covers the
    # full 100 m tunnel at the edge threshold
    for cfg in build_configs([1.8, 2.6]):
        p = dict(DEFAULT_PARAMS)
        p.update(cfg)
        d = np.linspace(1, 100, 400)
        rsrp = compute_rsrp_db(p, d)
        assert coverage_distance(rsrp, d, THRESHOLD_EDGE_DBM) >= 99.0


# --------------------------------------------------------------------------
# Recorded result files
# --------------------------------------------------------------------------


def test_results_files_exist():
    assert os.path.exists(os.path.join(RESULTS_DIR, "rsrp_curves.png"))
    assert os.path.exists(os.path.join(RESULTS_DIR, "coverage_summary.csv"))
    assert os.path.exists(os.path.join(RESULTS_DIR, "link_budget.json"))


def test_link_budget_json_consistent():
    with open(os.path.join(RESULTS_DIR, "link_budget.json"),
              encoding="utf-8") as f:
        data = json.load(f)
    assert len(data["configs"]) == 6
    assert data["tunnel_len_m"] == 100.0
    for cfg in data["configs"]:
        assert "margin_at_100m_dbm" in cfg
        assert "rsrp_at_100m_dbm" in cfg


def test_config_sweep_labels():
    cfgs = build_configs([1.8, 2.6])
    assert len(cfgs) == 6
    assert {c["label"] for c in cfgs} == {
        "1.8GHz_antenna_10dBi", "1.8GHz_RIS_1bit_14dB", "1.8GHz_RIS_ideal_18dB",
        "2.6GHz_antenna_10dBi", "2.6GHz_RIS_1bit_14dB", "2.6GHz_RIS_ideal_18dB",
    }
