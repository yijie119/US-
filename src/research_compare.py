"""
US ETF Dual-Slice Multi-Asset Dual Momentum — Stage 2 Pool & Architecture Comparison

Evaluates 24 distinct US ETF candidate pools & rule variants under strict T-1 causality (2 bps one-way slippage):
- Common 19.4Y full cycle: 2007-07-02 ~ 2026-11-30 (so 2x QLD/SSO and 1x pools share the exact same 2008 GFC + 2022 cycle!)
- Decade 1 (OOS-1): 2007-07 ~ 2016-12
- Decade 2 (OOS-2): 2017-01 ~ 2026-11
- Recent 5Y (2022 Double Crash + High Rates + AI/Gold): 2021-12 ~ 2026-11
"""

from __future__ import annotations

import pandas as pd

from src.data_fetch import PROC_DIR, fetch_all_us_data
from src.engine import (
    StrategyConfig,
    compute_metrics,
    run_backtest,
    run_buy_and_hold,
    run_static_rebalanced,
)

START_COMMON = "2007-07-02"  # 19.4Y: covers 2008 GFC, 2011, 2018, 2020, 2022, 2023-2026 (all 1x & 2x ETFs live!)
START_1X_LONG = "2006-01-03" # 20.9Y: pure 1x ETFs


def run_comparison() -> pd.DataFrame:
    df = fetch_all_us_data(use_cache=True)
    cash = df["CASH"]

    configs = [
        # --- Group A: 1x Pure All-Weather (Zero Leverage, Classic Low-Corr Macro Pools) ---
        StrategyConfig("U1: QQQ+GLD+TLT (3选2, 1x极简全天候)", ["QQQ", "GLD", "TLT"], top_k=2),
        StrategyConfig("U2: QQQ+GLD+IEF (3选2, 中期美债版)", ["QQQ", "GLD", "IEF"], top_k=2),
        StrategyConfig("U3: QQQ+VTV+GLD+TLT (4选2, 美股成长+价值+金+长债)", ["QQQ", "VTV", "GLD", "TLT"], top_k=2),
        StrategyConfig("U4: QQQ+VTV+GLD+IEF (4选2, 美股成长+价值+金+中债)", ["QQQ", "VTV", "GLD", "IEF"], top_k=2),
        StrategyConfig("U5: QQQ+EFA+GLD+TLT (4选2, 纳指+海外发达+金+长债)", ["QQQ", "EFA", "GLD", "TLT"], top_k=2),
        StrategyConfig("U6: QQQ+EEM+GLD+TLT (4选2, 纳指+新兴市场+金+长债)", ["QQQ", "EEM", "GLD", "TLT"], top_k=2),
        StrategyConfig("U7: QQQ+EFA+EEM+GLD+TLT (5选2, 全球全天候)", ["QQQ", "EFA", "EEM", "GLD", "TLT"], top_k=2),
        StrategyConfig("U8: QQQ+SPY+GLD+TLT (4选2, 纳指+标普+金+长债)", ["QQQ", "SPY", "GLD", "TLT"], top_k=2),
        StrategyConfig("U9: QQQ+IWM+GLD+TLT (4选2, 纳指+小盘+金+长债)", ["QQQ", "IWM", "GLD", "TLT"], top_k=2),
        StrategyConfig("U10: QQQ+XLP+GLD+TLT (4选2, 纳指+必选消费+金+长债)", ["QQQ", "XLP", "GLD", "TLT"], top_k=2),
        StrategyConfig("U11: QQQ+DBC+GLD+TLT (4选2, 纳指+大宗商品+金+长债)", ["QQQ", "DBC", "GLD", "TLT"], top_k=2),
        StrategyConfig("U12: QQQ+VNQ+GLD+TLT (4选2, 纳指+REITs+金+长债)", ["QQQ", "VNQ", "GLD", "TLT"], top_k=2),
        StrategyConfig("U13: QQQ+EFA+GLD+DBC+TLT (5选2, 含抗通胀商品)", ["QQQ", "EFA", "GLD", "DBC", "TLT"], top_k=2),
        StrategyConfig("U14: QQQ+EFA+GLD (3选2无债, 现金SGOV兜底)", ["QQQ", "EFA", "GLD"], top_k=2),
        StrategyConfig("U15: QQQ+VTV+GLD (3选2无债, 现金SGOV兜底)", ["QQQ", "VTV", "GLD"], top_k=2),

        # --- Group B: Top3 Steady Variants ---
        StrategyConfig("S1: QQQ+VTV+GLD+TLT (4选3稳健)", ["QQQ", "VTV", "GLD", "TLT"], top_k=3),
        StrategyConfig("S2: QQQ+VTV+GLD+IEF (4选3低波中债)", ["QQQ", "VTV", "GLD", "IEF"], top_k=3),
        StrategyConfig("S3: QQQ+EFA+GLD+TLT (4选3全球稳健)", ["QQQ", "EFA", "GLD", "TLT"], top_k=3),
        StrategyConfig("S4: QQQ+XLP+GLD+IEF (4选3防御稳健)", ["QQQ", "XLP", "GLD", "IEF"], top_k=3),

        # --- Group C: Filter Comparison (M > T-Bill Excess Return vs M > 0) ---
        StrategyConfig("F1: QQQ+VTV+GLD+TLT (4选2, M>TBill)", ["QQQ", "VTV", "GLD", "TLT"], top_k=2, abs_filter_mode="cash"),
        StrategyConfig("F2: QQQ+GLD+TLT (3选2, M>TBill)", ["QQQ", "GLD", "TLT"], top_k=2, abs_filter_mode="cash"),
        StrategyConfig("F3: QQQ+EFA+GLD+DBC+TLT (5选2, M>TBill)", ["QQQ", "EFA", "GLD", "DBC", "TLT"], top_k=2, abs_filter_mode="cash"),

        # --- Group D: Capped 2x Leverage Variants (Mirror of Japan Scheme A's 1579<=50% cap!) ---
        StrategyConfig("L1: QLD(<=50%)+GLD+TLT (3选2, 2x纳指限仓)", ["QLD", "GLD", "TLT"], top_k=2, asset_caps={"QLD": 0.50}),
        StrategyConfig("L2: QLD(<=50%)+VTV+GLD+TLT (4选2, 2x限仓)", ["QLD", "VTV", "GLD", "TLT"], top_k=2, asset_caps={"QLD": 0.50}),
        StrategyConfig("L3: QLD(<=50%)+EFA+GLD+TLT (4选2, 2x限仓)", ["QLD", "EFA", "GLD", "TLT"], top_k=2, asset_caps={"QLD": 0.50}),
        StrategyConfig("L4: QLD(<=50%)+GLD+IEF (3选2, 2x+中债)", ["QLD", "GLD", "IEF"], top_k=2, asset_caps={"QLD": 0.50}),
        StrategyConfig("L5: QLD(<=50%)+GLD+TLT (3选2, M>TBill)", ["QLD", "GLD", "TLT"], top_k=2, asset_caps={"QLD": 0.50}, abs_filter_mode="cash"),
        StrategyConfig("L6: QLD(<=50%)+VTV+GLD (3选2无债, 2x限仓)", ["QLD", "VTV", "GLD"], top_k=2, asset_caps={"QLD": 0.50}),
    ]

    rows = []
    for cfg in configs:
        res = run_backtest(df, cash, cfg, start_date=START_COMMON)
        nav = res.nav
        m_all = compute_metrics(nav, cash)
        m_d1 = compute_metrics(nav.loc[:"2016-12-31"], cash)
        m_d2 = compute_metrics(nav.loc["2017-01-01":], cash)
        m_5y = compute_metrics(nav.loc["2021-12-01":], cash)
        r_2008 = (nav.loc["2008-12-31"] / nav.loc["2007-12-31"] - 1.0) * 100
        r_2022 = (nav.loc["2022-12-30"] / nav.loc["2021-12-31"] - 1.0) * 100
        rows.append(
            {
                "方案": cfg.name,
                "19.4Y年化%": round(m_all["cagr"] * 100, 2),
                "终值$万": round(m_all["end_val"] / 10000, 1),
                "回撤%": round(m_all["mdd"] * 100, 2),
                "夏普": round(m_all["sharpe"], 2),
                "卡玛": round(m_all["calmar"], 2),
                "07-16%": round(m_d1["cagr"] * 100, 2),
                "17-26%": round(m_d2["cagr"] * 100, 2),
                "近5Y%": round(m_5y["cagr"] * 100, 2),
                "近5Y回撤%": round(m_5y["mdd"] * 100, 2),
                "2008%": round(r_2008, 1),
                "2022%": round(r_2022, 1),
                "年换手": round(res.total_turnover / m_all["years"], 2),
            }
        )

    # Benchmarks
    for bname, bnav in [
        ("BM: SPY (标普500 买入持有)", run_buy_and_hold(df["SPY"], START_COMMON)),
        ("BM: QQQ (纳指100 买入持有)", run_buy_and_hold(df["QQQ"], START_COMMON)),
        ("BM: 60/40 (60%SPY + 40%IEF)", run_static_rebalanced(df, {"SPY": 0.6, "IEF": 0.4}, START_COMMON)),
        ("BM: GLD (黄金 买入持有)", run_buy_and_hold(df["GLD"], START_COMMON)),
    ]:
        m_all = compute_metrics(bnav, cash)
        m_d1 = compute_metrics(bnav.loc[:"2016-12-31"], cash)
        m_d2 = compute_metrics(bnav.loc["2017-01-01":], cash)
        m_5y = compute_metrics(bnav.loc["2021-12-01":], cash)
        r_2008 = (bnav.loc["2008-12-31"] / bnav.loc["2007-12-31"] - 1.0) * 100
        r_2022 = (bnav.loc["2022-12-30"] / bnav.loc["2021-12-31"] - 1.0) * 100
        rows.append(
            {
                "方案": bname,
                "19.4Y年化%": round(m_all["cagr"] * 100, 2),
                "终值$万": round(m_all["end_val"] / 10000, 1),
                "回撤%": round(m_all["mdd"] * 100, 2),
                "夏普": round(m_all["sharpe"], 2),
                "卡玛": round(m_all["calmar"], 2),
                "07-16%": round(m_d1["cagr"] * 100, 2),
                "17-26%": round(m_d2["cagr"] * 100, 2),
                "近5Y%": round(m_5y["cagr"] * 100, 2),
                "近5Y回撤%": round(m_5y["mdd"] * 100, 2),
                "2008%": round(r_2008, 1),
                "2022%": round(r_2022, 1),
                "年换手": 0.0,
            }
        )

    out = pd.DataFrame(rows)
    out.to_csv(PROC_DIR / "us_pool_comparison.csv", index=False)
    pd.set_option("display.max_columns", None)
    pd.set_option("display.width", 260)
    print(out.to_string(index=False))
    return out


if __name__ == "__main__":
    run_comparison()
