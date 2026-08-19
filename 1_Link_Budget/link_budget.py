#!/usr/bin/env python3
"""
Mine connecting-tunnel RIS hybrid coverage - link budget simulator.

Simulates the "hybrid blind-fill" architecture:
  base-station feeder -> directional coupler -> low-loss coax ->
  terminal radiator (passive RIS or directional antenna) -> tunnel coverage

Propagation model: log-distance model with a tunnel path-loss exponent
n < 2 (waveguide effect: attenuation grows slower than free space),
consistent with published mine-tunnel propagation measurements.
An engineering margin (multipath shadowing, connector losses) is added.

Outputs (into --out dir):
  rsrp_curves.png           RSRP vs tunnel depth for all configurations
  coverage_summary.csv      per-config RSRP/margin vs depth
  link_budget.json          parameters + summary results

Usage:
  python link_budget.py [--freq 1.8 2.6] [--tunnel-len 100]
                        [--cable-len 20] [--coupling-db -25] [--out results]
"""

import argparse
import csv
import json
import os

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

# --- configurable system parameters (defaults for mine 4G/5G) -------------
DEFAULT_PARAMS = {
    "freq_ghz": 1.8,
    "p_bs_dbm": 43.0,          # base-station power injected into feeder
    "coupling_db": -25.0,      # directional coupler tap-off
    "coupler_il_db": 0.1,      # coupler insertion loss on tap path
    "cable_len_m": 20.0,       # coax from coupler to terminal radiator
    "cable_loss_db_per_m": 0.06,   # 1/2" super-flex @1.8GHz (~0.09 @2.6GHz)
    "antenna_gain_dbi": 10.0,       # directional antenna
    "ris_gain_db_1bit": 14.0,       # passive RIS, 1-bit phase quantization
    "ris_gain_db_ideal": 18.0,      # passive RIS, ideal (paper-like)
    # tunnel propagation: log-distance with tunnel exponent n (< 2,
    # waveguide effect; published mine-tunnel values 1.5-1.9)
    "ref_dist_m": 1.0,
    "tunnel_exp": 1.6,             # path-loss exponent @1.8GHz (~1.9 @2.6GHz)
    "margin_db": 15.0,             # engineering margin (multipath, connectors)
}

# coverage thresholds (RSRP)
THRESHOLD_GOOD_DBM = -95.0
THRESHOLD_EDGE_DBM = -105.0
THRESHOLD_WEAK_DBM = -110.0


def fsl_db(freq_ghz, d_m):
    """Free-space path loss (dB); d_m in metres, freq in GHz.

    FSL = 32.44 + 20*log10(f[MHz]) + 20*log10(d[km])
        = 20*log10(f[MHz]) + 20*log10(d[m]) - 27.55
    """
    return (32.44 + 20.0 * np.log10(freq_ghz * 1e3)
            + 20.0 * np.log10(np.asarray(d_m, dtype=float) / 1e3))


def tunnel_path_loss_db(freq_ghz, d_m, ref_m, exp):
    """Log-distance mine-tunnel path loss (dB), vectorised over d_m.

    PL(d) = FSL(ref) + 10*n*log10(d/ref), with tunnel exponent n < 2
    (waveguide effect reduces the rate of attenuation vs free space).
    """
    d = np.atleast_1d(np.asarray(d_m, dtype=float))
    pl = (fsl_db(freq_ghz, ref_m)
          + 10.0 * exp * np.log10(np.maximum(d, ref_m) / ref_m))
    return pl[0] if np.ndim(d_m) == 0 else pl


def compute_rsrp_db(params, d_m):
    """RSRP (dBm) at tunnel depth d_m for the given configuration."""
    p_tap = (params["p_bs_dbm"] + params["coupling_db"]
             - params["coupler_il_db"])
    p_at_radiator = (p_tap
                     - params["cable_loss_db_per_m"] * params["cable_len_m"])
    pl = tunnel_path_loss_db(params["freq_ghz"], d_m,
                             params["ref_dist_m"], params["tunnel_exp"])
    return p_at_radiator + params["terminal_gain_db"] - pl - params["margin_db"]


def coverage_distance(rsrp, d_grid, threshold_db):
    """Furthest tunnel depth (m) with RSRP >= threshold."""
    ok = np.asarray(rsrp) >= threshold_db
    if not ok.any():
        return 0.0
    return float(d_grid[np.where(ok)[0][-1]])


def build_configs(freqs_ghz):
    """Return list of config dicts to sweep."""
    configs = []
    for f in freqs_ghz:
        cable_loss = 0.06 if f <= 2.0 else 0.09
        exp = 1.6 if f <= 2.0 else 1.9
        for name, gain in [("antenna_10dBi", 10.0),
                           ("RIS_1bit_14dB", 14.0),
                           ("RIS_ideal_18dB", 18.0)]:
            configs.append({
                "label": f"{f:g}GHz_{name}",
                "freq_ghz": f,
                "terminal_gain_db": gain,
                "cable_loss_db_per_m": cable_loss,
                "tunnel_exp": exp,
            })
    return configs


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--freq", nargs="+", type=float, default=[1.8, 2.6])
    ap.add_argument("--tunnel-len", type=float, default=100.0)
    ap.add_argument("--cable-len", type=float, default=20.0)
    ap.add_argument("--coupling-db", type=float, default=-25.0)
    ap.add_argument("--out", default=os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "results"))
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)
    params = dict(DEFAULT_PARAMS)
    params["cable_len_m"] = args.cable_len
    params["coupling_db"] = args.coupling_db

    d_grid = np.linspace(1.0, args.tunnel_len, 400)
    configs = build_configs(args.freq)

    rows = []
    fig, ax = plt.subplots(figsize=(10, 6))
    for cfg in configs:
        p = dict(params)
        p.update(cfg)
        rsrp = compute_rsrp_db(p, d_grid)
        ax.plot(d_grid, rsrp, lw=2, label=cfg["label"])
        idx50 = np.argmin(np.abs(d_grid - 50.0))
        idx100 = np.argmin(np.abs(d_grid - 100.0))
        rows.append({
            "config": cfg["label"],
            "freq_ghz": cfg["freq_ghz"],
            "terminal_gain_db": cfg["terminal_gain_db"],
            "rsrp_at_50m_dbm": round(float(rsrp[idx50]), 2),
            "rsrp_at_100m_dbm": round(float(rsrp[idx100]), 2),
            "margin_at_100m_dbm": round(
                float(rsrp[idx100]) - THRESHOLD_EDGE_DBM, 2),
            "coverage_good_m": round(coverage_distance(
                rsrp, d_grid, THRESHOLD_GOOD_DBM), 1),
            "coverage_edge_m": round(coverage_distance(
                rsrp, d_grid, THRESHOLD_EDGE_DBM), 1),
        })

    for thr, name in [(THRESHOLD_GOOD_DBM, "good -95"),
                      (THRESHOLD_EDGE_DBM, "edge -105"),
                      (THRESHOLD_WEAK_DBM, "weak -110")]:
        ax.axhline(thr, ls="--", lw=1, color="gray")
        ax.text(1.5, thr + 1.5, name, fontsize=8, color="gray")
    ax.set_xlabel("Tunnel depth (m)")
    ax.set_ylabel("RSRP (dBm)")
    ax.set_title("Mine connecting-tunnel hybrid coverage: RSRP vs depth")
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8, ncol=2)
    fig.tight_layout()
    fig.savefig(os.path.join(args.out, "rsrp_curves.png"), dpi=150)
    plt.close(fig)

    with open(os.path.join(args.out, "coverage_summary.csv"), "w",
              newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    summary = {
        "project": "mine-tunnel-ris-cover",
        "script": "1_Link_Budget/link_budget.py",
        "tunnel_len_m": args.tunnel_len,
        "cable_len_m": args.cable_len,
        "coupling_db": args.coupling_db,
        "margin_db": params["margin_db"],
        "thresholds_dbm": {
            "good": THRESHOLD_GOOD_DBM,
            "edge": THRESHOLD_EDGE_DBM,
            "weak": THRESHOLD_WEAK_DBM,
        },
        "configs": rows,
    }
    with open(os.path.join(args.out, "link_budget.json"), "w",
              encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    print(f"Done: {len(rows)} configs, tunnel {args.tunnel_len:g} m")
    for r in rows:
        print(f"  {r['config']:<18s} RSRP@50m {r['rsrp_at_50m_dbm']:6.1f} "
              f"dBm  RSRP@100m {r['rsrp_at_100m_dbm']:6.1f} dBm  "
              f"margin@100m {r['margin_at_100m_dbm']:6.1f} dB")


if __name__ == "__main__":
    main()
