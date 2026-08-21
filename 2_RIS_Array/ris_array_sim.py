#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""无源 RIS 阵列 1-bit 量化波束仿真。

仿真内容：
- 平面阵列（nx x ny）在目标角 (theta0, phi0) 的理想共相激励；
- 1-bit 相位量化（0 / 180 度），分析量化增益损失；
- 波束方向图（1D 切面 + 2D 热图），检测共轭镜像波束；
- 输出主瓣宽度、峰值增益、量化损失等摘要。

用法：
    python 2_RIS_Array/ris_array_sim.py --freq 1.8 --nx 8 --ny 8 \
        --theta 30 --phi 0 --out results
"""

import argparse
import json
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
import numpy as np

C_LIGHT = 299792458.0  # m/s

# 中文字体回退（Windows 用微软雅黑；CI/无中文字体环境回退默认）
for _f in ("Microsoft YaHei", "SimHei", "PingFang SC",
           "Noto Sans CJK SC", "WenQuanYi Zen Hei"):
    if any(f.name == _f for f in fm.fontManager.ttflist):
        plt.rcParams["font.sans-serif"] = [_f]
        break
plt.rcParams["axes.unicode_minus"] = False


def steering_weights(nx, ny, d_lambda, theta0_deg, phi0_deg, onebit=True):
    """生成指向 (theta0, phi0) 的阵列激励权重。

    返回 (w, X, Y)：w 为复数权重矩阵，X/Y 为单元坐标网格（以波长为单位）。
    """
    xs = (np.arange(nx) - (nx - 1) / 2.0) * d_lambda
    ys = (np.arange(ny) - (ny - 1) / 2.0) * d_lambda
    X, Y = np.meshgrid(xs, ys)
    theta0 = np.deg2rad(theta0_deg)
    phi0 = np.deg2rad(phi0_deg)
    u0 = np.sin(theta0) * np.cos(phi0)
    v0 = np.sin(theta0) * np.sin(phi0)
    # 共相激励：相位取目标方向相位差的负值（坐标已按波长归一）
    w_ideal = np.exp(-1j * 2 * np.pi * (X * u0 + Y * v0))
    if onebit:
        # 1-bit 量化：仅保留 {0, pi} 两个相位，即权重为 ±1
        w = np.where(np.real(w_ideal) >= 0, 1.0, -1.0)
    else:
        w = w_ideal
    return w, X, Y


def array_factor(w, X, Y, theta_deg, phi_deg):
    """计算阵列因子（扫描角 theta/phi 可为数组）。"""
    theta = np.deg2rad(np.asarray(theta_deg, dtype=float))
    phi = np.deg2rad(np.asarray(phi_deg, dtype=float))
    u = np.sin(theta) * np.cos(phi)
    v = np.sin(theta) * np.sin(phi)
    af = np.zeros_like(u, dtype=complex)
    for wx, xx, yy in zip(w.ravel(), X.ravel(), Y.ravel()):
        af += wx * np.exp(1j * 2 * np.pi * (xx * u + yy * v))
    return af


def main():
    ap = argparse.ArgumentParser(description="RIS 1-bit 量化波束仿真")
    ap.add_argument("--freq", type=float, default=1.8, help="频率 GHz")
    ap.add_argument("--nx", type=int, default=8, help="x 方向单元数")
    ap.add_argument("--ny", type=int, default=8, help="y 方向单元数")
    ap.add_argument("--d-lambda", type=float, default=0.5, help="单元间距（波长倍数）")
    ap.add_argument("--theta", type=float, default=30.0, help="目标仰角（度，0=法向）")
    ap.add_argument("--phi", type=float, default=0.0, help="目标方位角（度）")
    ap.add_argument("--out", default="results", help="输出目录")
    args = ap.parse_args()

    lam = C_LIGHT / (args.freq * 1e9)
    d_lambda = args.d_lambda
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    # ---- 权重（坐标以波长为单位）----
    w1, X, Y = steering_weights(args.nx, args.ny, d_lambda,
                                args.theta, args.phi, onebit=True)
    w0, _, _ = steering_weights(args.nx, args.ny, d_lambda,
                                args.theta, args.phi, onebit=False)

    # ---- 1D 切面（过目标方位角，扫描仰角）----
    scan = np.linspace(-90, 90, 1801)
    af1 = array_factor(w1, X, Y, scan, args.phi)
    af0 = array_factor(w0, X, Y, scan, args.phi)
    p1 = 20 * np.log10(np.abs(af1) / args.nx / args.ny)
    p0 = 20 * np.log10(np.abs(af0) / args.nx / args.ny)

    # ---- 摘要指标 ----
    n = args.nx * args.ny
    # 目标方向阵列增益（相对单单元的 10log10(N) 口径增益表达）
    g1 = 10 * np.log10(np.abs(array_factor(w1, X, Y, args.theta, args.phi)) ** 2 / n)
    g0 = 10 * np.log10(np.abs(array_factor(w0, X, Y, args.theta, args.phi)) ** 2 / n)
    quant_loss = g1 - g0  # 1-bit 量化增益损失（dB）

    # 主瓣半功率宽度（仅目标角 ±45° 窗口内，避免 1-bit 镜像波束计入）
    window = (scan >= args.theta - 45) & (scan <= args.theta + 45)
    sub_idx = np.where(window)[0]
    sub_p = p1[sub_idx]
    pk_sub = int(np.argmax(sub_p))
    half = sub_p[pk_sub] - 3.0
    left, right = pk_sub, pk_sub
    while left > 0 and sub_p[left] >= half:
        left -= 1
    while right < len(sub_p) - 1 and sub_p[right] >= half:
        right += 1
    hp = float(scan[sub_idx[right]] - scan[sub_idx[left]])

    # 镜像波束：1-bit 权重为实数 -> 方向图关于原点对称，共轭镜像在 -u 方向
    mir_theta, mir_phi = args.theta, (args.phi + 180.0) % 360.0
    mir_level = 10 * np.log10(
        np.abs(array_factor(w1, X, Y, mir_theta, mir_phi)) ** 2 / n)
    mir_ratio = mir_level - g1  # 镜像波束相对主瓣电平（dB）

    summary = {
        "freq_ghz": args.freq,
        "lambda_m": round(lam, 4),
        "array": f"{args.nx}x{args.ny}",
        "element_spacing_lambda": args.d_lambda,
        "aperture_m": round(args.nx * args.d_lambda * lam, 3),
        "target_theta_deg": args.theta,
        "target_phi_deg": args.phi,
        "aperture_gain_ideal_db": round(g0, 2),
        "aperture_gain_1bit_db": round(g1, 2),
        "quantization_loss_db": round(quant_loss, 3),
        "hpbw_deg": round(hp, 2) if hp is not None else None,
        "mirror_beam_ratio_db": round(mir_ratio, 2),
    }

    # ---- 2D 热图 ----
    th2 = np.linspace(-90, 90, 361)
    ph2 = np.linspace(0, 360, 721)
    TH, PH = np.meshgrid(th2, ph2)
    af2 = array_factor(w1, X, Y, TH.ravel(), PH.ravel()).reshape(TH.shape)
    with np.errstate(divide="ignore", invalid="ignore"):
        p2 = 20 * np.log10(np.abs(af2) / n)
    p2 = np.where(np.isfinite(p2), p2, -80.0)

    fig, axes = plt.subplots(1, 2, figsize=(13, 5.2))
    ax = axes[0]
    ax.plot(scan, p0, lw=1.2, alpha=0.7, label="理想相位")
    ax.plot(scan, p1, lw=1.2, label="1-bit 量化")
    ax.axvline(args.theta, color="gray", ls="--", lw=0.8)
    ax.set_xlim(-90, 90)
    ax.set_ylim(-60, 5)
    ax.set_xlabel("扫描仰角 θ（度）")
    ax.set_ylabel("归一化阵列方向性（dB）")
    ax.set_title(
        f"{args.nx}x{args.ny} 阵列 @{args.freq}GHz  θ0={args.theta}°  "
        f"量化损失 {quant_loss:.2f} dB"
    )
    ax.legend()
    ax.grid(alpha=0.3)

    ax = axes[1]
    im = ax.pcolormesh(th2, ph2, p2, cmap="viridis", vmin=-40, vmax=0)
    ax.set_xlabel("仰角 θ（度）")
    ax.set_ylabel("方位角 φ（度）")
    ax.set_title("1-bit 波束方向图（含镜像波束）")
    cb = fig.colorbar(im, ax=ax, shrink=0.9)
    cb.set_label("dB")
    fig.tight_layout()
    fig.savefig(out / "ris_pattern.png", dpi=150)

    np.savetxt(out / "ris_pattern_1d.csv",
               np.column_stack([scan, p0, p1]),
               header="theta_deg,ideal_db,onebit_db", delimiter=",", comments="")

    with open(out / "ris_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"\n输出: {out / 'ris_pattern.png'}, {out / 'ris_summary.json'}")


if __name__ == "__main__":
    main()
