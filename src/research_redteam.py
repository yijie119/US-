"""
US ETF Dual-Slice Multi-Asset Dual Momentum — Stage 2B Finalists & 6-Round Red-Team Audit
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import yfinance as yf

from src.data_fetch import PROC_DIR, fetch_all_us_data
from src.engine import StrategyConfig, compute_metrics, run_backtest, run_buy_and_hold

START_COMMON = "2007-07-02"


def run_redteam_audit() -> None:
    df = fetch_all_us_data(use_cache=True)
    cash = df["CASH"]

    finalists = [
        StrategyConfig("US-A1: QQQ+DBC+GLD+TLT (4选2, M>0)", ["QQQ", "DBC", "GLD", "TLT"], top_k=2, abs_filter_mode="zero"),
        StrategyConfig("US-A2: QQQ+DBC+GLD+TLT (4选2, M>TBill)", ["QQQ", "DBC", "GLD", "TLT"], top_k=2, abs_filter_mode="cash"),
        StrategyConfig("US-A3: SPY+DBC+GLD+TLT (4选2, M>TBill)", ["SPY", "DBC", "GLD", "TLT"], top_k=2, abs_filter_mode="cash"),
        StrategyConfig("US-S1: QQQ+DBC+GLD+TLT (4选3稳健, M>TBill)", ["QQQ", "DBC", "GLD", "TLT"], top_k=3, abs_filter_mode="cash"),
        StrategyConfig("US-S2: QQQ+DBC+GLD+TLT (4选3稳健, M>0)", ["QQQ", "DBC", "GLD", "TLT"], top_k=3, abs_filter_mode="zero"),
        StrategyConfig("US-L1: QLD(<=50%)+DBC+GLD+TLT (4选2, M>TBill)", ["QLD", "DBC", "GLD", "TLT"], top_k=2, asset_caps={"QLD": 0.50}, abs_filter_mode="cash"),
        StrategyConfig("US-L2: QLD(<=50%)+GLD+TLT (3选2, M>TBill)", ["QLD", "GLD", "TLT"], top_k=2, asset_caps={"QLD": 0.50}, abs_filter_mode="cash"),
        StrategyConfig("US-M1: QQQ+GLD+TLT (3选2极简, M>TBill)", ["QQQ", "GLD", "TLT"], top_k=2, abs_filter_mode="cash"),
        StrategyConfig("US-V1: QQQ+VTV+GLD+TLT (4选2, M>TBill)", ["QQQ", "VTV", "GLD", "TLT"], top_k=2, abs_filter_mode="cash"),
        StrategyConfig("US-I1: QQQ+IWM+GLD+TLT (4选2, M>TBill)", ["QQQ", "IWM", "GLD", "TLT"], top_k=2, abs_filter_mode="cash"),
    ]

    print("=== 1. FINALISTS HEAD-TO-HEAD (2007-07-02 ~ 2026-11-30, 19.4Y, 2bps slippage) ===")
    rows = []
    res_map = {}
    for cfg in finalists:
        res = run_backtest(df, cash, cfg, start_date=START_COMMON)
        res_map[cfg.name] = res
        nav = res.nav
        m = compute_metrics(nav, cash)
        m1 = compute_metrics(nav.loc[:"2016-12-31"], cash)
        m2 = compute_metrics(nav.loc["2017-01-01":], cash)
        m5 = compute_metrics(nav.loc["2021-12-01":], cash)
        # Positive calendar years
        yr_nav = nav.resample("YE").last()
        yr_ret = yr_nav.pct_change().dropna()
        pos_yrs = int((yr_ret > 0).sum())
        tot_yrs = len(yr_ret)
        rows.append({
            "方案": cfg.name,
            "19.4Y%": round(m["cagr"]*100, 2),
            "终值$万": round(m["end_val"]/10000, 1),
            "MDD%": round(m["mdd"]*100, 2),
            "Sharpe": round(m["sharpe"], 2),
            "Calmar": round(m["calmar"], 2),
            "07-16%": round(m1["cagr"]*100, 2),
            "17-26%": round(m2["cagr"]*100, 2),
            "近5Y%": round(m5["cagr"]*100, 2),
            "5YMDD%": round(m5["mdd"]*100, 2),
            "正年": f"{pos_yrs}/{tot_yrs}",
            "均现金%": round(res.avg_safe_weight*100, 1),
            "年笔数": round(res.total_trades / m["years"], 1),
        })
    f_df = pd.DataFrame(rows)
    pd.set_option("display.max_columns", None)
    pd.set_option("display.width", 260)
    print(f_df.to_string(index=False))

    # 2. Slice offset 0..9 calendar-luck robustness for top 4 candidates
    print("\n=== 2. CALENDAR LUCK ROBUSTNESS (10 SLICE OFFSETS 0..9) ===")
    top4_names = [
        "US-A2: QQQ+DBC+GLD+TLT (4选2, M>TBill)",
        "US-S1: QQQ+DBC+GLD+TLT (4选3稳健, M>TBill)",
        "US-L1: QLD(<=50%)+DBC+GLD+TLT (4选2, M>TBill)",
        "US-L2: QLD(<=50%)+GLD+TLT (3选2, M>TBill)",
        "US-M1: QQQ+GLD+TLT (3选2极简, M>TBill)",
    ]
    for cfg in finalists:
        if cfg.name not in top4_names:
            continue
        cagrs, mdds, shs = [], [], []
        for off in range(10):
            c2 = StrategyConfig(**{**cfg.__dict__, "slice_offset": off})
            r = run_backtest(df, cash, c2, start_date=START_COMMON)
            mt = compute_metrics(r.nav, cash)
            cagrs.append(mt["cagr"] * 100)
            mdds.append(mt["mdd"] * 100)
            shs.append(mt["sharpe"])
        print(
            f"  {cfg.name:44s} | CAGR {min(cagrs):5.2f}%~{max(cagrs):5.2f}% (均{np.mean(cagrs):5.2f}%, 差{max(cagrs)-min(cagrs):.2f}pp) "
            f"| MDD {min(mdds):6.2f}%~{max(mdds):6.2f}% | Sharpe {min(shs):.2f}~{max(shs):.2f}"
        )

    # 3. Slippage stress + no_trade_band sensitivity on US-A2 & US-S1 & US-L2
    print("\n=== 3. SLIPPAGE & BAND STRESS (US-A2 vs US-S1 vs US-L2) ===")
    for base_name in [
        "US-A2: QQQ+DBC+GLD+TLT (4选2, M>TBill)",
        "US-S1: QQQ+DBC+GLD+TLT (4选3稳健, M>TBill)",
        "US-L2: QLD(<=50%)+GLD+TLT (3选2, M>TBill)",
    ]:
        cfg0 = [c for c in finalists if c.name == base_name][0]
        parts = []
        for bps in (0, 2, 5, 10, 20):
            c2 = StrategyConfig(**{**cfg0.__dict__, "slippage_bps": float(bps)})
            mt = compute_metrics(run_backtest(df, cash, c2, start_date=START_COMMON).nav, cash)
            parts.append(f"{bps}bp:{mt['cagr']*100:.2f}%")
        b_parts = []
        for bd in (0.0, 0.05, 0.08, 0.10):
            c2 = StrategyConfig(**{**cfg0.__dict__, "no_trade_band": bd})
            r = run_backtest(df, cash, c2, start_date=START_COMMON)
            mt = compute_metrics(r.nav, cash)
            b_parts.append(f"band{int(bd*100)}%:{mt['cagr']*100:.2f}%({r.total_trades/mt['years']:.0f}笔)")
        print(f"  {base_name}")
        print("    Slippage:", " | ".join(parts))
        print("    Band    :", " | ".join(b_parts))

    # 4. 7 Historical Stress Tests
    print("\n=== 4. 7 HISTORICAL STRESS CRISES ===")
    crises = [
        ("2008 金融危机", "2007-10-09", "2009-03-09"),
        ("2011 欧债/美债降级", "2011-04-29", "2011-10-03"),
        ("2015-16 通缩油崩", "2015-05-21", "2016-02-11"),
        ("2018 Q4 加息缩表", "2018-09-20", "2018-12-24"),
        ("2020 新冠熔断", "2020-02-19", "2020-03-23"),
        ("2022 股债双杀", "2022-01-03", "2022-10-12"),
        ("2025 关税冲击", "2025-02-19", "2025-04-08"),
    ]
    spy_bh = run_buy_and_hold(df["SPY"], START_COMMON)
    qqq_bh = run_buy_and_hold(df["QQQ"], START_COMMON)
    watch = [
        ("US-A2 (4选2)", res_map["US-A2: QQQ+DBC+GLD+TLT (4选2, M>TBill)"].nav),
        ("US-S1 (4选3)", res_map["US-S1: QQQ+DBC+GLD+TLT (4选3稳健, M>TBill)"].nav),
        ("US-L2 (2x限仓)", res_map["US-L2: QLD(<=50%)+GLD+TLT (3选2, M>TBill)"].nav),
        ("SPY", spy_bh),
        ("QQQ", qqq_bh),
    ]
    c_rows = []
    for cname, s_dt, e_dt in crises:
        row = {"危机区间": cname}
        for wname, s_nav in watch:
            sub = s_nav.loc[s_dt:e_dt]
            if len(sub) >= 2:
                row[wname] = f"{(sub.iloc[-1]/sub.iloc[0]-1)*100:+.1f}%"
            else:
                row[wname] = "N/A"
        c_rows.append(row)
    print(pd.DataFrame(c_rows).to_string(index=False))

    # 5. Top 3 Drawdown Episodes of US-A2 & US-S1 & US-L2
    print("\n=== 5. TOP 3 DRAWDOWN EPISODES ===")
    for name in [
        "US-A2: QQQ+DBC+GLD+TLT (4选2, M>TBill)",
        "US-S1: QQQ+DBC+GLD+TLT (4选3稳健, M>TBill)",
        "US-L2: QLD(<=50%)+GLD+TLT (3选2, M>TBill)",
    ]:
        res = res_map[name]
        nav = res.nav
        dd = nav / nav.cummax() - 1.0
        eps = []
        in_dd = False
        pk = tr = nav.index[0]
        mn = 0.0
        for dt, val in dd.items():
            if val < 0:
                if not in_dd:
                    in_dd, pk, tr, mn = True, nav.loc[:dt].idxmax(), dt, val
                elif val < mn:
                    tr, mn = dt, val
            elif in_dd:
                eps.append((pk, tr, dt, mn))
                in_dd = False
        if in_dd:
            eps.append((pk, tr, None, mn))
        eps.sort(key=lambda x: x[3])
        print(f"  {name}:")
        for pk, tr, rec, mn in eps[:3]:
            w_pk = ", ".join(f"{k}:{v*100:.0f}%" for k, v in res.weights_history.loc[pk].items() if v >= 0.05)
            print(f"    {mn*100:6.2f}% | {pk.date()} -> {tr.date()} -> {str(rec.date()) if rec else '未新高'} | 顶点持仓: {w_pk}")

    # 6. Per-ETF Attribution for US-A2 & US-S1 (19.4Y)
    print("\n=== 6. PER-ETF P&L ATTRIBUTION (19.4Y) ===")
    ret_all = df[["QQQ", "DBC", "GLD", "TLT", "QLD", "CASH"]].pct_change().fillna(0.0)
    for name in [
        "US-A2: QQQ+DBC+GLD+TLT (4选2, M>TBill)",
        "US-S1: QQQ+DBC+GLD+TLT (4选3稳健, M>TBill)",
        "US-L2: QLD(<=50%)+GLD+TLT (3选2, M>TBill)",
    ]:
        res = res_map[name]
        nav = res.nav
        w = res.weights_history
        tot_p = float(nav.iloc[-1] - nav.iloc[0])
        print(f"  {name} (总盈利 +${tot_p:,.0f}):")
        for col in w.columns:
            pnl = float((nav.shift(1) * w.shift(1)[col] * ret_all[col].reindex(nav.index)).fillna(0.0).sum())
            held = (w.shift(1)[col] > 0.01).fillna(False)
            twr = (float((1.0 + ret_all[col].reindex(nav.index)[held]).prod()) - 1.0) * 100 if held.sum() > 0 else 0.0
            print(f"    {col:5s}: +${pnl:10,.0f} ({pnl/tot_p*100:5.1f}%) | 持有期收益 {twr:+6.1f}% | 持有 {int(held.sum()):4d}天 ({held.mean()*100:4.1f}%)")

    # 7. Check PDBC vs DBC correlation (non-K1 live replacement)
    print("\n=== 7. PDBC (Non-K1) vs DBC OVERLAP CHECK ===")
    pdbc = yf.download(["PDBC", "DBC"], start="2014-11-01", auto_adjust=True, progress=False)["Close"].dropna()
    corr = pdbc["PDBC"].pct_change().corr(pdbc["DBC"].pct_change())
    r_pdbc = (pdbc["PDBC"].iloc[-1] / pdbc["PDBC"].iloc[0] - 1) * 100
    r_dbc = (pdbc["DBC"].iloc[-1] / pdbc["DBC"].iloc[0] - 1) * 100
    print(f"  Overlap {pdbc.index[0].date()} -> {pdbc.index[-1].date()} ({len(pdbc)}d): daily corr = {corr:.4f} | PDBC {r_pdbc:+.1f}% vs DBC {r_dbc:+.1f}%")


if __name__ == "__main__":
    run_redteam_audit()
