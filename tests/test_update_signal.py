"""Unit tests for scripts/update_us_signal.py (NYSE calendar & strict T-1 signal export)."""

from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from scripts.update_us_signal import (
    compute_next_rebal_info,
    generate_signal_payload,
    is_calendar_rebal_day,
    is_us_trading_day,
)

ET = ZoneInfo("America/New_York")


def test_nyse_holidays_and_rebal_schedule():
    # 2026-01-01 is New Year's Day (closed); first NYSE trading day of Jan 2026 is Jan 2
    assert not is_us_trading_day(date(2026, 1, 1))
    assert is_us_trading_day(date(2026, 1, 2))
    is_rebal, lbl = is_calendar_rebal_day(date(2026, 1, 2))
    assert is_rebal and "切片 A" in lbl

    # 2026-12-01 is Tuesday, 1st NYSE trading day of Dec 2026
    is_rebal_dec, lbl_dec = is_calendar_rebal_day(date(2026, 12, 1))
    assert is_rebal_dec and "切片 A" in lbl_dec

    nxt = compute_next_rebal_info(date(2026, 12, 1))
    assert nxt["next_rebal_date"] == "2026-12-15"  # 11th NYSE day of Dec 2026
    assert "切片 B" in nxt["next_rebal_label"]


def test_update_us_signal_strict_zero_lookahead(tmp_path: Path):
    """Injecting a massive price spike on exec_trade_date must NOT affect signal_latest.json."""
    dates = pd.bdate_range("2025-06-01", "2026-12-01")
    rng = np.random.default_rng(42)
    base = pd.DataFrame(
        {
            "QQQ": 500.0 * np.cumprod(1 + 0.0008 + rng.normal(0, 0.011, len(dates))),
            "QLD": 70.0 * np.cumprod(1 + 0.0014 + rng.normal(0, 0.022, len(dates))),
            "DBC": 25.0 * np.cumprod(1 + 0.0005 + rng.normal(0, 0.009, len(dates))),
            "GLD": 280.0 * np.cumprod(1 + 0.0006 + rng.normal(0, 0.008, len(dates))),
            "TLT": 90.0 * np.cumprod(1 - 0.0002 + rng.normal(0, 0.008, len(dates))),
            "SHV": 110.0 * np.cumprod(1 + np.full(len(dates), 0.042 / 252.0)),
        },
        index=dates,
    )
    csv_a = tmp_path / "base.csv"
    base.to_csv(csv_a)

    # Shock 2026-12-01 (exec day) by 5x — must be completely ignored at 10:00 ET on 2026-12-01!
    shocked = base.copy()
    shocked.loc[pd.Timestamp("2026-12-01"), "TLT"] *= 5.0
    shocked.loc[pd.Timestamp("2026-12-01"), "QQQ"] *= 0.2
    csv_b = tmp_path / "shocked.csv"
    shocked.to_csv(csv_b)

    now_et = datetime(2026, 12, 1, 10, 0, tzinfo=ET)
    p1 = generate_signal_payload(date(2026, 12, 1), now_et, offline_csv=csv_a)
    p2 = generate_signal_payload(date(2026, 12, 1), now_et, offline_csv=csv_b)

    assert p1["exec_trade_date"] == "2026-12-01"
    assert p1["last_us_close_date"] == "2026-11-30"
    assert p1["presets"]["US_A"]["target_weights"] == p2["presets"]["US_A"]["target_weights"]
    assert p1["presets"]["US_L"]["target_weights"]["QLD"] <= 0.50 + 1e-6

    # Verify US_M is exact 50/50 blend of US_A and US_L with QLD <= 25%
    pm = p1["presets"]["US_M"]
    pa = p1["presets"]["US_A"]
    pl = p1["presets"]["US_L"]
    assert pm["target_weights"]["QLD"] <= 0.25 + 1e-6
    for a in pm["assets"]:
        expected = 0.5 * pa["target_weights"].get(a, 0.0) + 0.5 * pl["target_weights"].get(a, 0.0)
        assert abs(pm["target_weights"][a] - expected) < 1e-5
    assert abs(pm["target_cash"] - 0.5 * (pa["target_cash"] + pl["target_cash"])) < 1e-5
    assert pm["target_weights"] == p2["presets"]["US_M"]["target_weights"]
