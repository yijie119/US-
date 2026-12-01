#!/usr/bin/env python3
"""
Standalone daily public signal exporter for Scheme US-A / US-L / US-S PWA (GitHub Actions & Local).
Strictly reuses the audited T-1 Dual-Slice Multi-Asset Dual Momentum logic (M > T-Bill excess-return filter).
Outputs ONLY public market signal data to docs/signal_latest.json (ZERO personal data).
"""

from __future__ import annotations

import argparse
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

ET = ZoneInfo("America/New_York")
CST = timezone(timedelta(hours=8))
ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = ROOT / "docs" / "signal_latest.json"

HORIZONS = (63, 126, 252)
VOL_WINDOW = 60
VOL_FLOOR = 0.05

SIGNAL_TICKERS = ["QQQ", "QLD", "DBC", "GLD", "TLT", "SHV"]
LIVE_EXTRA_TICKERS = ["QQQM", "PDBC", "GLDM", "SGOV"]

ASSET_META = {
    "QQQ": {
        "code": "QQQ",
        "live_code": "QQQM",
        "name": "纳指100 ETF (成长科技)",
        "live_name": "Invesco NASDAQ 100 (QQQM)",
        "short": "纳指100",
        "quadrant": "增长 / 科技",
        "er_classic": "0.20%",
        "er_live": "0.15%",
        "tax_note": "标准1099",
        "color": "#2563eb",
    },
    "QLD": {
        "code": "QLD",
        "live_code": "QLD",
        "name": "纳指100 2倍杠杆 (单切片限仓≤50%)",
        "live_name": "ProShares Ultra QQQ 2x (QLD)",
        "short": "纳指2x(≤50%)",
        "quadrant": "增长 / 2x限仓",
        "er_classic": "0.95%",
        "er_live": "0.95%",
        "tax_note": "标准1099 · ≤50%硬顶",
        "color": "#7c3aed",
    },
    "DBC": {
        "code": "DBC",
        "live_code": "PDBC",
        "name": "综合大宗商品 ETF (抗通胀)",
        "live_name": "Invesco Optimum Yield Commodity (PDBC)",
        "short": "大宗商品",
        "quadrant": "通胀 / 滞胀",
        "er_classic": "0.85% (K-1)",
        "er_live": "0.59% (无K-1)",
        "tax_note": "实盘用PDBC免K-1",
        "color": "#059669",
    },
    "GLD": {
        "code": "GLD",
        "live_code": "GLDM",
        "name": "实物黄金 ETF (货币信用避险)",
        "live_name": "SPDR Gold MiniShares (GLDM)",
        "short": "实物黄金",
        "quadrant": "货币信用 / 避险",
        "er_classic": "0.40%",
        "er_live": "0.10%",
        "tax_note": "无分红 · 无预扣税",
        "color": "#d97706",
    },
    "TLT": {
        "code": "TLT",
        "live_code": "TLT",
        "name": "20+年美国长期国债 ETF (衰退防御)",
        "live_name": "iShares 20+ Year Treasury Bond (TLT)",
        "short": "20年美债",
        "quadrant": "通缩 / 衰退",
        "er_classic": "0.15%",
        "er_live": "0.15%",
        "tax_note": "标准1099",
        "color": "#0891b2",
    },
    "CASH": {
        "code": "SHV",
        "live_code": "SGOV",
        "name": "0–3月美国超短国债 T-Bill (美元现金底仓)",
        "live_name": "iShares 0-3 Month Treasury Bond (SGOV)",
        "short": "短债现金",
        "quadrant": "无风险底仓",
        "er_classic": "0.15%",
        "er_live": "0.09%",
        "tax_note": "高流动性美元生息",
        "color": "#64748b",
    },
}

# Official NYSE market holidays (2025-2029)
NYSE_HOLIDAYS = {
    # 2025
    "2025-01-01", "2025-01-09", "2025-01-20", "2025-02-17", "2025-04-18",
    "2025-05-26", "2025-06-19", "2025-07-04", "2025-09-01", "2025-11-27", "2025-12-25",
    # 2026
    "2026-01-01", "2026-01-19", "2026-02-16", "2026-04-03", "2026-05-25",
    "2026-06-19", "2026-07-03", "2026-09-07", "2026-11-26", "2026-12-25",
    # 2027
    "2027-01-01", "2027-01-18", "2027-02-15", "2027-03-26", "2027-05-31",
    "2027-06-18", "2027-07-05", "2027-09-06", "2027-11-25", "2027-12-24",
    # 2028
    "2028-01-17", "2028-02-21", "2028-04-14", "2028-05-29", "2028-06-19",
    "2028-07-04", "2028-09-04", "2028-11-23", "2028-12-25",
    # 2029
    "2029-01-01", "2029-01-15", "2029-02-19", "2029-03-30", "2029-05-28",
    "2029-06-19", "2029-07-04", "2029-09-03", "2029-11-22", "2029-12-25",
}


def is_us_trading_day(d: date) -> bool:
    if d.weekday() >= 5:
        return False
    return d.isoformat() not in NYSE_HOLIDAYS


def next_us_trading_day(d: date) -> date:
    cur = d + timedelta(days=1)
    while not is_us_trading_day(cur):
        cur += timedelta(days=1)
    return cur


def prev_us_trading_day(d: date) -> date:
    cur = d - timedelta(days=1)
    while not is_us_trading_day(cur):
        cur -= timedelta(days=1)
    return cur


def list_month_us_days(year: int, month: int) -> list[date]:
    d = date(year, month, 1)
    out = []
    while d.month == month:
        if is_us_trading_day(d):
            out.append(d)
        d += timedelta(days=1)
    return out


def is_calendar_rebal_day(d: date) -> tuple[bool, str]:
    if not is_us_trading_day(d):
        return False, ""
    days = list_month_us_days(d.year, d.month)
    if len(days) >= 1 and d == days[0]:
        return True, "切片 A（本月第1个美股交易日）"
    if len(days) >= 11 and d == days[10]:
        return True, "切片 B（本月第11个美股交易日）"
    return False, ""


def compute_next_rebal_info(ref_exec_date: date) -> dict:
    is_open = is_us_trading_day(ref_exec_date)
    cur_days = list_month_us_days(ref_exec_date.year, ref_exec_date.month)
    ny, nm = (ref_exec_date.year + 1, 1) if ref_exec_date.month == 12 else (ref_exec_date.year, ref_exec_date.month + 1)
    next_days = list_month_us_days(ny, nm)

    candidates: list[tuple[date, str]] = []
    if len(cur_days) >= 1:
        candidates.append((cur_days[0], "切片 A（本月第1交易日）"))
    if len(cur_days) >= 11:
        candidates.append((cur_days[10], "切片 B（本月第11交易日）"))
    if len(next_days) >= 1:
        candidates.append((next_days[0], "切片 A（下月第1交易日）"))
    if len(next_days) >= 11:
        candidates.append((next_days[10], "切片 B（下月第11交易日）"))

    next_dt, next_lbl = None, ""
    for dt, lbl in candidates:
        if dt > ref_exec_date:
            next_dt, next_lbl = dt, lbl
            break

    td_until = 0
    if next_dt:
        cur = ref_exec_date + timedelta(days=1)
        while cur <= next_dt:
            if is_us_trading_day(cur):
                td_until += 1
            cur += timedelta(days=1)

    wd_cn = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
    eve_dt = prev_us_trading_day(next_dt) if next_dt else None
    return {
        "is_us_open_today": is_open,
        "today_weekday": wd_cn[ref_exec_date.weekday()],
        "next_rebal_date": next_dt.isoformat() if next_dt else "",
        "next_rebal_weekday": wd_cn[next_dt.weekday()] if next_dt else "",
        "next_rebal_signal_close_date": eve_dt.isoformat() if eve_dt else "",
        "next_rebal_signal_close_weekday": wd_cn[eve_dt.weekday()] if eve_dt else "",
        "next_rebal_label": next_lbl,
        "trading_days_until_next": td_until,
    }


def fetch_market_data(asof_et: date, offline_csv: Path | None = None) -> tuple[pd.DataFrame, pd.DataFrame, str]:
    """
    Returns (adj_close_df, raw_close_df, data_source) indexed by normalized NYSE dates.
    adj_close_df uses auto_adjust=True (total return for momentum/RV60);
    raw_close_df uses unadjusted Close (exact USD share price for limit-order calculations!).
    """
    all_tickers = SIGNAL_TICKERS + LIVE_EXTRA_TICKERS
    if offline_csv is not None:
        df = pd.read_csv(offline_csv, index_col=0, parse_dates=True)
        df.index = pd.to_datetime(df.index).tz_localize(None).normalize()
        # Fill missing live aliases from signal tickers in offline mode
        for src_t, dst_t in [("QQQ", "QQQM"), ("DBC", "PDBC"), ("GLD", "GLDM"), ("SHV", "SGOV")]:
            if dst_t not in df.columns and src_t in df.columns:
                df[dst_t] = df[src_t]
        return df, df.copy(), "local_offline_cache"

    import time
    import yfinance as yf

    start_str = (asof_et - timedelta(days=560)).isoformat()
    raw = None
    for attempt in range(3):
        raw = yf.download(
            all_tickers,
            start=start_str,
            auto_adjust=False,
            progress=False,
            threads=False,
        )
        if raw is not None and not raw.empty and "Close" in raw:
            close_ok = all(
                (t in raw["Close"].columns and not raw["Close"][t].dropna().empty)
                for t in SIGNAL_TICKERS
            )
            if close_ok:
                break
        time.sleep(2.0 * (attempt + 1))

    if raw is None or raw.empty:
        raise RuntimeError("Yahoo Finance 未返回任何美股行情数据")

    unadj_close = raw["Close"].copy()
    adj_close = (raw["Adj Close"] if "Adj Close" in raw else raw["Close"]).copy()
    for frame in (adj_close, unadj_close):
        frame.index = pd.to_datetime(frame.index).tz_localize(None).normalize()
    adj_close = adj_close[~adj_close.index.duplicated(keep="last")].sort_index()
    unadj_close = unadj_close[~unadj_close.index.duplicated(keep="last")].sort_index()
    return adj_close, unadj_close, "yahoo_finance_live"


def compute_slice_signal(
    adj_df: pd.DataFrame,
    cash_ser: pd.Series,
    assets: list[str],
    cutoff_ts: pd.Timestamp,
    top_k: int = 2,
    asset_caps: dict[str, float] | None = None,
) -> dict:
    """Strictly T-1 causality signal calculation matching src/engine.py:compute_slice_weights."""
    sub = adj_df.loc[:cutoff_ts]
    c_sub = cash_ser.loc[:cutoff_ts].dropna()
    if len(c_sub) < max(HORIZONS) + 1:
        raise RuntimeError(f"现金基准 T-Bill 历史长度不足: {len(c_sub)}")

    c_cur = float(c_sub.iloc[-1])
    tb_r63 = c_cur / float(c_sub.iloc[-1 - 63]) - 1.0
    tb_r126 = c_cur / float(c_sub.iloc[-1 - 126]) - 1.0
    tb_r252 = c_cur / float(c_sub.iloc[-1 - 252]) - 1.0
    tb_mom = float(np.mean([tb_r63, tb_r126, tb_r252]))

    metrics: dict[str, dict] = {}
    candidates: list[tuple[str, float, float, float, bool]] = []

    for a in assets:
        s = sub[a].dropna()
        if len(s) < max(HORIZONS) + 1:
            continue
        p0 = float(s.iloc[-1])
        r63 = p0 / float(s.iloc[-1 - 63]) - 1.0
        r126 = p0 / float(s.iloc[-1 - 126]) - 1.0
        r252 = p0 / float(s.iloc[-1 - 252]) - 1.0
        mom = float(np.mean([r63, r126, r252]))
        daily_ret = s.iloc[-(VOL_WINDOW + 1) :].pct_change().dropna()
        rv60 = float(daily_ret.std(ddof=1) * np.sqrt(252.0))
        rv_eff = max(rv60, VOL_FLOOR)
        score = mom / rv_eff
        passed = mom > tb_mom
        metrics[a] = {
            "r63": round(r63, 6),
            "r126": round(r126, 6),
            "r252": round(r252, 6),
            "mom": round(mom, 6),
            "excess_mom": round(mom - tb_mom, 6),
            "rv60": round(rv60, 6),
            "score": round(score, 6),
            "passed_abs": passed,
        }
        candidates.append((a, score, mom, rv_eff, passed))

    candidates.sort(key=lambda x: x[1], reverse=True)
    ranked = [c[0] for c in candidates]
    top_selected = [c[0] for c in candidates[:top_k]]
    positive = [c for c in candidates[:top_k] if c[4]]

    weights: dict[str, float] = {a: 0.0 for a in assets}
    cash_w = 0.0

    if len(positive) == 0:
        cash_w = 1.0
    elif len(positive) == 1 and top_k >= 2:
        a = positive[0][0]
        w_a = 0.50
        if asset_caps and a in asset_caps:
            w_a = min(w_a, asset_caps[a])
        weights[a] = w_a
        cash_w = 1.0 - w_a
    else:
        inv_vols = {c[0]: 1.0 / c[3] for c in positive}
        tot_iv = sum(inv_vols.values())
        raw_w = {k: v / tot_iv for k, v in inv_vols.items()}

        if asset_caps:
            for _ in range(len(raw_w) + 1):
                excess = 0.0
                uncapped = []
                for k in list(raw_w.keys()):
                    cap = asset_caps.get(k, 1.0)
                    if raw_w[k] > cap + 1e-12:
                        excess += raw_w[k] - cap
                        raw_w[k] = cap
                    elif raw_w[k] < cap - 1e-12:
                        uncapped.append(k)
                if excess <= 1e-12:
                    break
                if uncapped:
                    sub_sum = sum(raw_w[k] for k in uncapped)
                    for k in uncapped:
                        raw_w[k] += excess * (raw_w[k] / sub_sum if sub_sum > 0 else 1.0 / len(uncapped))
                else:
                    cash_w += excess
                    break

        for k, v in raw_w.items():
            weights[k] = v

    s_tot = sum(weights.values()) + cash_w
    weights = {k: round(v / s_tot, 6) for k, v in weights.items()}
    cash_w = round(cash_w / s_tot, 6)

    return {
        "signal_date": cutoff_ts.strftime("%Y-%m-%d"),
        "tbill_threshold": {
            "r63": round(tb_r63, 6),
            "r126": round(tb_r126, 6),
            "r252": round(tb_r252, 6),
            "mom": round(tb_mom, 6),
        },
        "ranked": ranked,
        "top_selected": top_selected,
        "positive": [c[0] for c in positive],
        "weights": weights,
        "cash_weight": cash_w,
        "metrics": metrics,
    }


def generate_signal_payload(asof_et: date, now_et: datetime, offline_csv: Path | None = None) -> dict:
    adj_df, unadj_df, data_source = fetch_market_data(asof_et, offline_csv=offline_csv)

    # Determine execution date & expected T-1 close date:
    # - On an open NYSE day AFTER 16:15 ET (post-close): we prepare the signal for the NEXT NYSE trading day
    #   using TODAY's official NYSE closing bar (preorder_mode = True).
    # - On an open NYSE day BEFORE 16:15 ET (pre-market / intraday): we execute TODAY using <= T-1 close (preorder_mode = False).
    # - On weekend / NYSE holiday: we prepare for the next open NYSE day using the last completed NYSE close.
    is_open_today = is_us_trading_day(asof_et)
    after_close_et = (now_et.hour > 16) or (now_et.hour == 16 and now_et.minute >= 15)

    if is_open_today and after_close_et:
        exec_trade_date = next_us_trading_day(asof_et)
        expected_close_date = asof_et
        preorder_mode = True
    elif is_open_today and not after_close_et:
        exec_trade_date = asof_et
        expected_close_date = prev_us_trading_day(asof_et)
        preorder_mode = False
    else:
        exec_trade_date = next_us_trading_day(asof_et)
        expected_close_date = prev_us_trading_day(exec_trade_date)
        preorder_mode = True

    # STRICT ZERO-LOOKAHEAD FILTER: drop any intraday/future bar >= exec_trade_date!
    cutoff_ts = pd.Timestamp(expected_close_date)
    adj_clean = adj_df.loc[adj_df.index < pd.Timestamp(exec_trade_date)].copy()
    unadj_clean = unadj_df.loc[unadj_df.index < pd.Timestamp(exec_trade_date)].copy()

    # Check data readiness for all 6 core signal tickers
    ready_count = 0
    pending_tickers = []
    for t in SIGNAL_TICKERS:
        s = adj_clean[t].dropna()
        if not s.empty and s.index[-1].date() >= expected_close_date:
            ready_count += 1
        else:
            pending_tickers.append(t)
    waiting_close = ready_count < len(SIGNAL_TICKERS)

    # Authoritative NYSE calendar from QQQ strictly < exec_trade_date
    cal = adj_clean["QQQ"].dropna().index
    adj_panel = adj_clean.reindex(cal).ffill()
    unadj_panel = unadj_clean.reindex(cal).ffill()
    cash_ser = adj_panel["SHV"]
    last_close_ts = cal[-1]

    # Dual-slice anchor dates strictly < exec_trade_date
    ym_exec = (exec_trade_date.year, exec_trade_date.month)
    cur_m = cal[(cal.year == ym_exec[0]) & (cal.month == ym_exec[1])]
    prev_all = cal[(cal.year < ym_exec[0]) | ((cal.year == ym_exec[0]) & (cal.month < ym_exec[1]))]
    prev_ym = (prev_all[-1].year, prev_all[-1].month)
    prev_m = prev_all[(prev_all.year == prev_ym[0]) & (prev_all.month == prev_ym[1])]

    slice_a_ts = prev_m[-1]
    if len(cur_m) >= 10:
        slice_b_ts = cur_m[9]
        tranche_b_label = f"{ym_exec[0]}-{ym_exec[1]:02d} 第10交易日收盘 (本月切片B)"
    else:
        slice_b_ts = prev_m[min(9, len(prev_m) - 1)]
        tranche_b_label = f"{prev_ym[0]}-{prev_ym[1]:02d} 第10交易日收盘 (上月切片B)"

    is_exec_rebal, exec_rebal_label = is_calendar_rebal_day(exec_trade_date)
    exec_days_m = list_month_us_days(exec_trade_date.year, exec_trade_date.month)
    exec_td_num = exec_days_m.index(exec_trade_date) + 1 if exec_trade_date in exec_days_m else 0
    is_tranche_a_day = is_exec_rebal and exec_td_num == 1
    is_tranche_b_day = is_exec_rebal and exec_td_num == 11

    warnings: list[str] = []
    if waiting_close:
        warnings.append(
            f"Yahoo Finance 尚未齐备 {expected_close_date.isoformat()} 美股收盘价（已就绪 {ready_count}/{len(SIGNAL_TICKERS)}，待补：{','.join(pending_tickers)}），稍后将自动重试。"
        )
    if (expected_close_date - last_close_ts.date()).days > 5:
        warnings.append(f"最新美股收盘基准 {last_close_ts.date()} 距预期收盘日 {expected_close_date} 超过 5 天，请检查数据源。")

    # Latest prices (both unadjusted USD share prices for broker limit orders & daily % change)
    latest_prices: dict[str, dict] = {}
    for t in SIGNAL_TICKERS + LIVE_EXTRA_TICKERS:
        if t not in unadj_panel.columns:
            continue
        s_u = unadj_panel[t].dropna()
        s_a = adj_panel[t].dropna()
        if len(s_u) < 2:
            continue
        px = float(s_u.iloc[-1])
        chg_1d = float(s_a.iloc[-1] / s_a.iloc[-2] - 1.0)
        latest_prices[t] = {
            "price": round(px, 2),
            "date": s_u.index[-1].strftime("%Y-%m-%d"),
            "chg_1d": round(chg_1d, 6),
        }

    # Estimate annualized T-Bill yield from trailing 63D SHV/SGOV return
    shv_63d = float(cash_ser.iloc[-1] / cash_ser.iloc[-64] - 1.0)
    tbill_apy_est = round((1.0 + shv_63d) ** 4 - 1.0, 4)

    next_rebal = compute_next_rebal_info(exec_trade_date)
    wd_cn = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]

    preset_defs = [
        ("US_A", "方案 US-A · 全天候4选2（零杠杆主推）", ["QQQ", "DBC", "GLD", "TLT"], 2, {}),
        ("US_L", "方案 US-L · QLD 2x限仓≤50%（进阶）", ["QLD", "DBC", "GLD", "TLT"], 2, {"QLD": 0.50}),
        ("US_S", "方案 US-S · 全天候4选3（低波稳健）", ["QQQ", "DBC", "GLD", "TLT"], 3, {}),
    ]

    presets: dict[str, dict] = {}
    for pid, label, assets, top_k, caps in preset_defs:
        tr_a = compute_slice_signal(adj_panel, cash_ser, assets, slice_a_ts, top_k=top_k, asset_caps=caps)
        tr_b = compute_slice_signal(adj_panel, cash_ser, assets, slice_b_ts, top_k=top_k, asset_caps=caps)
        tw = {a: round(0.5 * tr_a["weights"][a] + 0.5 * tr_b["weights"][a], 6) for a in assets}
        tcash = round(0.5 * tr_a["cash_weight"] + 0.5 * tr_b["cash_weight"], 6)
        presets[pid] = {
            "label": label,
            "top_k": top_k,
            "assets": assets,
            "asset_caps": caps,
            "is_rebal_today": is_exec_rebal and (not waiting_close),
            "next_rebal": next_rebal,
            "target_weights": tw,
            "target_cash": tcash,
            "tranche_a": tr_a,
            "tranche_b": tr_b,
        }

    # Build US_M (Balanced Hybrid: 50% US_A + 50% US_L, single-account unified weights)
    m_assets = ["QQQ", "QLD", "DBC", "GLD", "TLT"]
    def _merge_tranche(tr1: dict, tr2: dict) -> dict:
        m_metrics = {}
        for a in m_assets:
            m_metrics[a] = tr1["metrics"][a] if a in tr1["metrics"] else tr2["metrics"][a]
        m_weights = {a: round(0.5 * tr1["weights"].get(a, 0.0) + 0.5 * tr2["weights"].get(a, 0.0), 6) for a in m_assets}
        m_cash = round(0.5 * tr1["cash_weight"] + 0.5 * tr2["cash_weight"], 6)
        m_ranked = sorted(m_assets, key=lambda x: m_metrics[x]["score"], reverse=True)
        m_top = list(dict.fromkeys(tr1["top_selected"] + tr2["top_selected"]))
        m_pos = [a for a in m_assets if m_weights[a] > 1e-6]
        return {
            "signal_date": tr1["signal_date"],
            "tbill_threshold": tr1["tbill_threshold"],
            "ranked": m_ranked,
            "top_selected": m_top,
            "positive": m_pos,
            "weights": m_weights,
            "cash_weight": m_cash,
            "metrics": m_metrics,
        }

    pa, pl = presets["US_A"], presets["US_L"]
    tr_a_m = _merge_tranche(pa["tranche_a"], pl["tranche_a"])
    tr_b_m = _merge_tranche(pa["tranche_b"], pl["tranche_b"])
    presets["US_M"] = {
        "label": "方案 US-M · 折中均衡（50%A + 50%L · 等效1.5x）",
        "top_k": 2,
        "assets": m_assets,
        "asset_caps": {"QLD": 0.25},
        "is_rebal_today": is_exec_rebal and (not waiting_close),
        "next_rebal": next_rebal,
        "target_weights": {a: round(0.5 * pa["target_weights"].get(a, 0.0) + 0.5 * pl["target_weights"].get(a, 0.0), 6) for a in m_assets},
        "target_cash": round(0.5 * pa["target_cash"] + 0.5 * pl["target_cash"], 6),
        "tranche_a": tr_a_m,
        "tranche_b": tr_b_m,
    }

    now_cst = now_et.astimezone(CST)
    return {
        "schema_version": 1,
        "generated_at_et": now_et.strftime("%Y-%m-%d %H:%M ET"),
        "generated_at_cst": now_cst.strftime("%Y-%m-%d %H:%M CST"),
        "asof_et_date": asof_et.isoformat(),
        "exec_trade_date": exec_trade_date.isoformat(),
        "exec_trade_weekday": wd_cn[exec_trade_date.weekday()],
        "expected_close_date": expected_close_date.isoformat(),
        "preorder_mode": preorder_mode,
        "waiting_close": waiting_close,
        "data_ready_count": ready_count,
        "pending_tickers": pending_tickers,
        "data_source": data_source,
        "last_us_close_date": last_close_ts.strftime("%Y-%m-%d"),
        "tbill_apy_est": tbill_apy_est,
        "calendar": {
            "cur_month": f"{exec_trade_date.year}-{exec_trade_date.month:02d}",
            "exec_td_num": exec_td_num,
            "is_us_open_today": is_open_today,
            "today_weekday": wd_cn[asof_et.weekday()],
            "is_exec_rebal_day": is_exec_rebal,
            "exec_rebal_label": exec_rebal_label,
            "is_tranche_a_day": is_tranche_a_day,
            "is_tranche_b_day": is_tranche_b_day,
            "tranche_b_label": tranche_b_label,
        },
        "warnings": warnings,
        "asset_meta": ASSET_META,
        "latest_prices": latest_prices,
        "presets": presets,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Export daily public signal JSON for Scheme US-A/L/S PWA")
    parser.add_argument("--asof", type=str, default="", help="Optional US ET date YYYY-MM-DD (default: today ET)")
    parser.add_argument("--hour-et", type=int, default=None, help="Optional ET hour override (e.g. 17 for post-close test)")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="Output JSON path")
    parser.add_argument("--offline-csv", type=Path, default=None, help="Use local CSV instead of live Yahoo Finance")
    args = parser.parse_args()

    now_et = datetime.now(ET)
    if args.asof:
        asof_et = datetime.strptime(args.asof, "%Y-%m-%d").date()
        hr = 17 if args.hour_et is None else args.hour_et
        now_et = datetime(asof_et.year, asof_et.month, asof_et.day, hr, 30, tzinfo=ET)
    else:
        asof_et = now_et.date()
        if args.hour_et is not None:
            now_et = now_et.replace(hour=args.hour_et, minute=30)

    payload = generate_signal_payload(asof_et, now_et, offline_csv=args.offline_csv)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    p_a = payload["presets"]["US_A"]
    w_str = ", ".join(f"{k}:{v*100:.1f}%" for k, v in p_a["target_weights"].items() if v > 0.001)
    print(
        f"[OK] Saved {args.out} | exec={payload['exec_trade_date']} ({payload['exec_trade_weekday']}) "
        f"| last_close={payload['last_us_close_date']} | ready={payload['data_ready_count']}/{len(SIGNAL_TICKERS)} "
        f"| US-A: {w_str or 'CASH'}, CASH:{p_a['target_cash']*100:.1f}%"
    )


if __name__ == "__main__":
    main()
