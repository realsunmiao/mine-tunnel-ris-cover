# -*- coding: utf-8 -*-
"""RIS 阵列 1-bit 量化仿真单元测试。"""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "2_RIS_Array"))
import ris_array_sim as ras  # noqa: E402

N = 64  # 8x8


def test_ideal_gain_equals_10log10n():
    w, X, Y = ras.steering_weights(8, 8, 0.5, 30, 0, onebit=False)
    g = 10 * np.log10(np.abs(ras.array_factor(w, X, Y, 30, 0)) ** 2 / N)
    assert g == pytest.approx(10 * np.log10(N), abs=0.01)


def test_onebit_weights_are_real_unity():
    w, _, _ = ras.steering_weights(8, 8, 0.5, 30, 0, onebit=True)
    assert np.all(np.isin(w, [-1.0, 1.0]))
    assert np.iscomplexobj(w) is False or np.allclose(w.imag, 0)


def test_quantization_loss_in_expected_range():
    w1, X, Y = ras.steering_weights(8, 8, 0.5, 30, 0, onebit=True)
    w0, _, _ = ras.steering_weights(8, 8, 0.5, 30, 0, onebit=False)
    g1 = 10 * np.log10(np.abs(ras.array_factor(w1, X, Y, 30, 0)) ** 2 / N)
    g0 = 10 * np.log10(np.abs(ras.array_factor(w0, X, Y, 30, 0)) ** 2 / N)
    loss = g1 - g0
    # 1-bit 量化损失：理论下界约 -3.9dB（均匀量化误差），实际 -1~-3.7dB
    assert -4.0 < loss < -1.0


def test_mirror_beam_equal_to_main_beam():
    w, X, Y = ras.steering_weights(8, 8, 0.5, 30, 0, onebit=True)
    main = np.abs(ras.array_factor(w, X, Y, 30, 0)) ** 2
    mir = np.abs(ras.array_factor(w, X, Y, 30, 180)) ** 2
    assert mir == pytest.approx(main, rel=1e-6)


def test_onebit_peak_near_target_angle():
    w, X, Y = ras.steering_weights(8, 8, 0.5, 30, 0, onebit=True)
    scan = np.linspace(-90, 90, 361)
    af = np.abs(ras.array_factor(w, X, Y, scan, 0))
    # 全局峰值可能落在等增益的镜像波束上，主瓣检测限定在目标角 ±45° 窗口
    window = (scan >= 30 - 45) & (scan <= 30 + 45)
    peak = scan[int(np.argmax(np.where(window, af, -np.inf)))]
    assert abs(peak - 30) < 3.0


def test_aperture_gain_decreases_with_fewer_elements():
    w, X, Y = ras.steering_weights(4, 4, 0.5, 30, 0, onebit=False)
    g = 10 * np.log10(np.abs(ras.array_factor(w, X, Y, 30, 0)) ** 2 / 16)
    assert g == pytest.approx(10 * np.log10(16), abs=0.01)
