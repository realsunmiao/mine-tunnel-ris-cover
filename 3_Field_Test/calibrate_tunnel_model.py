#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""井下实测巷道传播模型校准。

对实测 RSRP-距离数据拟合对数距离模型：
    RSRP(d) = P0 - 10·n·log10(d)
其中 P0 为 1m 参考功率（含耦合、线缆、末端增益等全部固定项），
n 为巷道路径损耗指数（自由空间为 2，巷道波导效应 n<2）。

输出：拟合 n、P0、R²、与设计假设（n=1.6/1.9）对比、校准曲线图。

用法：
    python 3_Field_Test/calibrate_tunnel_model.py \
        --input 3_Field_Test/field_test_template.csv --out results
"""

import argparse
import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
import numpy as np

DESIGN_N = {1.8: 1.6, 2.6: 1.9}  # 链路预算中的设计假设（保守取值）


def load_data(path):
    """读取实测 CSV，返回 (distance_m, rsrp_dbm, freq_ghz) 数组。"""
    d, y, f = [], [], []
    with open(path, newline="", encoding="utf-8-sig") as fh:
        for row in csv.DictReader(fh):
            d.append(float(row["distance_m"]))
            y.append(float(row["rsrp_dbm"]))
            f.append(float(row["freq_ghz"]))
    return np.array(d), np.array(y), np.array(f)


def fit_tunnel_model(d, y):
    """最小二乘拟合 RSRP(d) = P0 - 10n·log10(d)，返回 (n, P0, R2, x, yhat)。"""
    x = 10.0 * np.log10(d)
    A = np.vstack([x, np.ones_like(x)]).T
    coef, *_ = np.linalg.lstsq(A, y, rcond=None)
    n = float(-coef[0])
    p0 = float(coef[1])
    yhat = A @ coef
    ss_res = float(np.sum((y - yhat) ** 2))
    ss_tot = float(np.sum((y - y.mean()) ** 2))
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else float("nan")
    return n, p0, r2, x, yhat


def main():
    for _f in ("Microsoft YaHei", "SimHei", "PingFang SC",
               "Noto Sans CJK SC", "WenQuanYi Zen Hei"):
        if any(fm_el.name == _f for fm_el in fm.fontManager.ttflist):
            plt.rcParams["font.sans-serif"] = [_f]
            break
    plt.rcParams["axes.unicode_minus"] = False

    ap = argparse.ArgumentParser(description="巷道传播模型校准")
    ap.add_argument("--input", default="3_Field_Test/field_test_template.csv")
    ap.add_argument("--out", default="results")
    args = ap.parse_args()

    d, y, f = load_data(args.input)
    if d.size < 4:
        raise SystemExit("数据点不足（至少 4 个）")

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    freqs = np.unique(f)
    report = {"samples": int(d.size), "freqs": [float(x) for x in freqs], "fits": {}}

    fig, axes = plt.subplots(1, len(freqs), figsize=(6.5 * len(freqs), 5),
                             squeeze=False)
    for i, fq in enumerate(freqs):
        mask = f == fq
        n, p0, r2, x, yhat = fit_tunnel_model(d[mask], y[mask])
        n_design = DESIGN_N.get(float(fq), None)
        report["fits"][str(fq)] = {
            "n_fitted": round(n, 3),
            "p0_db": round(p0, 2),
            "r2": round(r2, 3),
            "n_design": n_design,
            "delta_n": round(n - n_design, 3) if n_design else None,
        }

        ax = axes[0][i]
        ax.scatter(x, y, s=36, label="实测")
        ax.plot(x, yhat, "r-", lw=1.4, label=f"拟合 n={n:.2f}")
        if n_design:
            xq = np.linspace(x.min(), x.max(), 100)
            ax.plot(xq, p0 - n_design * xq, "g--", lw=1.2,
                    label=f"设计假设 n={n_design}")
        ax.set_xlabel("10·log10(d)（d 为距离，m）")
        ax.set_ylabel("RSRP（dBm）")
        ax.set_title(f"{fq} GHz  拟合 n={n:.2f}  R²={r2:.3f}")
        ax.legend()
        ax.grid(alpha=0.3)

    fig.tight_layout()
    fig.savefig(out / "calibration_curve.png", dpi=150)

    with open(out / "calibration_report.json", "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)

    print(json.dumps(report, ensure_ascii=False, indent=2))
    print(f"\n输出: {out / 'calibration_curve.png'}, {out / 'calibration_report.json'}")

    # 结论提示
    for fq, fit in report["fits"].items():
        if fit.get("n_design"):
            tag = "（与设计假设一致）" if abs(fit["delta_n"]) < 0.2 else \
                "（偏离设计假设，需回填模型）"
            print(f"\n{fq}GHz: 实测 n={fit['n_fitted']} vs 设计 {fit['n_design']} {tag}")


if __name__ == "__main__":
    main()
