"""Unit tests for US ETF strict T-1 causality dual-slice backtest engine."""

import numpy as np
import pandas as pd
import pytest

from src.engine import StrategyConfig, compute_slice_weights, run_backtest


def _make_prices(n: int = 450):
    dates = pd.bdate_range("2020-01-02", periods=n)
    rng = np.random.default_rng(7)
    prices = pd.DataFrame(
        {
            "A": np.cumprod(1 + 0.0009 + rng.normal(0, 0.012, n)),
            "B": np.cumprod(1 + 0.0006 + rng.normal(0, 0.009, n)),
            "C": np.cumprod(1 - 0.0004 + rng.normal(0, 0.010, n)),
        },
        index=dates,
    )
    cash = pd.Series(np.cumprod(1 + np.full(n, 0.04 / 252.0)), index=dates)
    return prices, cash


def test_us_no_intraday_execution_lookahead():
    """Shocking prices on rebalance day T must NOT alter T-day sell shares OR buy asset set."""
    prices, cash = _make_prices(480)
    cfg = StrategyConfig("strict", ["A", "B", "C"], abs_filter_mode="cash", no_trade_band=0.05)
    start = str(prices.index[260].date())
    base = run_backtest(prices, cash, cfg, start_date=start)
    sells = base.trade_log[base.trade_log["action"] == "SELL"]
    assert len(sells) > 0
    t_day = pd.Timestamp(sells.iloc[len(sells) // 2]["date"])

    shocked = prices.copy()
    shocked.loc[t_day, "A"] *= 3.0
    shocked.loc[t_day, "B"] *= 0.3
    shocked.loc[shocked.index > t_day] *= 0.25

    res_s = run_backtest(shocked, cash, cfg, start_date=start)
    assert (base.nav.loc[:t_day].iloc[:-1] - res_s.nav.loc[:t_day].iloc[:-1]).abs().max() < 1e-9

    sb = base.trade_log[(base.trade_log["date"] == t_day) & (base.trade_log["action"] == "SELL")][["asset", "shares"]].reset_index(drop=True)
    ss = res_s.trade_log[(res_s.trade_log["date"] == t_day) & (res_s.trade_log["action"] == "SELL")][["asset", "shares"]].reset_index(drop=True)
    assert list(sb["asset"]) == list(ss["asset"])
    assert np.allclose(sb["shares"].values, ss["shares"].values, atol=1e-9)

    bb = base.trade_log[(base.trade_log["date"] == t_day) & (base.trade_log["action"] == "BUY")]["asset"].tolist()
    bs = res_s.trade_log[(res_s.trade_log["date"] == t_day) & (res_s.trade_log["action"] == "BUY")]["asset"].tolist()
    assert bb == bs


def test_us_no_cash_accrual_lookahead():
    """Shocking day-T cash/T-Bill return by +50% must NOT alter day-T sell decisions or share counts."""
    prices, cash = _make_prices(480)
    cfg = StrategyConfig("strict_cash", ["A", "B", "C"], abs_filter_mode="cash", no_trade_band=0.05)
    start = str(prices.index[260].date())
    base = run_backtest(prices, cash, cfg, start_date=start)
    sells = base.trade_log[base.trade_log["action"] == "SELL"]
    assert len(sells) > 0
    t_day = pd.Timestamp(sells.iloc[len(sells) // 2]["date"])

    cash_shocked = cash.copy()
    cash_shocked.loc[t_day:] *= 1.50
    res_c = run_backtest(prices, cash_shocked, cfg, start_date=start)
    assert (base.nav.loc[:t_day].iloc[:-1] - res_c.nav.loc[:t_day].iloc[:-1]).abs().max() < 1e-9

    sb = base.trade_log[(base.trade_log["date"] == t_day) & (base.trade_log["action"] == "SELL")][["asset", "shares"]].reset_index(drop=True)
    sc = res_c.trade_log[(res_c.trade_log["date"] == t_day) & (res_c.trade_log["action"] == "SELL")][["asset", "shares"]].reset_index(drop=True)
    assert list(sb["asset"]) == list(sc["asset"])
    assert np.allclose(sb["shares"].values, sc["shares"].values, atol=1e-9)


def test_us_excess_return_filter_tbill():
    """When an asset has +2% return but T-Bill pays +5%, M > T-Bill filter must reject it to CASH."""
    dates = pd.bdate_range("2020-01-02", periods=300)
    prices = pd.DataFrame(
        {
            "WEAK": np.linspace(100.0, 102.0, 300),
            "DOWN": np.linspace(100.0, 85.0, 300),
        },
        index=dates,
    )
    cash = pd.Series(np.linspace(100.0, 106.0, 300), index=dates)
    cfg = StrategyConfig("cash_filter", ["WEAK", "DOWN"], abs_filter_mode="cash")
    w = compute_slice_weights(prices, cash, cfg)
    assert w == {"CASH": 1.0}


def test_us_capped_2x_leverage():
    """Asset cap of 0.50 on QLD must enforce weight <= 0.50 even when QLD has lowest volatility."""
    dates = pd.bdate_range("2020-01-02", periods=300)
    prices = pd.DataFrame(
        {
            "QLD": np.linspace(50.0, 90.0, 300),
            "GLD": np.linspace(100.0, 130.0, 300) * (1 + 0.02 * np.sin(np.arange(300))),
        },
        index=dates,
    )
    cash = pd.Series(np.linspace(100.0, 102.0, 300), index=dates)
    cfg = StrategyConfig("cap", ["QLD", "GLD"], asset_caps={"QLD": 0.50}, abs_filter_mode="cash")
    w = compute_slice_weights(prices, cash, cfg)
    assert w["QLD"] <= 0.50 + 1e-6
    assert pytest.approx(w["QLD"] + w["GLD"], abs=1e-6) == 1.0
