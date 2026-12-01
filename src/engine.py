"""
US ETF Dual-Slice Multi-Asset Dual Momentum — Strict T-1 Causality Backtest Engine

Core guarantees:
1. Zero Look-Ahead (strict shift(1)):
   - Momentum, RV60, ranking, No-Trade Band trigger, AND sell share quantities on rebalance day T
     are computed 100% strictly from <= T-1 closing prices.
   - Trades settle at T closing prices with configurable slippage/commission (default 2 bps each way).
2. Flexible Cash / Safe Asset:
   - Default safe_asset="CASH" (US 0-3M T-Bills: SGOV / SHV, earning real historical T-Bill yield).
   - Also supports safe_asset="IEF" / "TLT".
3. Flexible Absolute Momentum Filter:
   - "zero": M > 0
   - "cash": M > T-Bill return (Antonacci excess-return Dual Momentum)
   - "ma200": M > 0 and P > MA200
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd


@dataclass
class StrategyConfig:
    name: str
    risk_assets: List[str]
    safe_asset: str = "CASH"
    momentum_windows: Tuple[int, ...] = (63, 126, 252)
    vol_window: int = 60
    vol_floor: float = 0.05
    top_k: int = 2
    weighting: str = "inv_vol"  # "inv_vol" | "equal"
    single_pos_weight: float = 0.50
    asset_caps: Dict[str, float] = field(default_factory=dict)
    abs_filter_mode: str = "zero"  # "zero" | "cash" | "ma200"
    rebalance_mode: str = "dual_slice"  # "dual_slice" | "monthly" | "weekly_4slice"
    slice_offset: int = 0
    no_trade_band: float = 0.05
    slippage_bps: float = 2.0  # One-way slippage + spread in basis points (2 bps = 0.02%)
    initial_capital: float = 100_000.0
    blend_sub_configs: Optional[List["StrategyConfig"]] = None


@dataclass
class BacktestResult:
    config: StrategyConfig
    nav: pd.Series
    weights_history: pd.DataFrame
    trade_log: pd.DataFrame
    total_trades: int
    total_turnover: float
    total_slippage_cost: float
    avg_safe_weight: float


def compute_slice_weights(
    prices_hist: pd.DataFrame,
    cash_hist: Optional[pd.Series],
    cfg: StrategyConfig,
) -> Dict[str, float]:
    if cfg.blend_sub_configs:
        merged: Dict[str, float] = {}
        n_sub = len(cfg.blend_sub_configs)
        for sub_cfg in cfg.blend_sub_configs:
            sw = compute_slice_weights(prices_hist, cash_hist, sub_cfg)
            for k, v in sw.items():
                merged[k] = merged.get(k, 0.0) + v / n_sub
        s_tot = sum(merged.values())
        return {k: v / s_tot for k, v in merged.items() if v > 1e-9} if s_tot > 0 else {cfg.safe_asset: 1.0}

    max_win = max(max(cfg.momentum_windows), cfg.vol_window + 1)
    if cfg.abs_filter_mode == "ma200":
        max_win = max(max_win, 200)

    candidates: List[Tuple[str, float, float, float, bool]] = []
    for asset in cfg.risk_assets:
        if asset not in prices_hist.columns:
            continue
        s = prices_hist[asset].dropna()
        if len(s) < max_win + 1:
            continue

        cur_p = float(s.iloc[-1])
        m_val = float(np.mean([cur_p / float(s.iloc[-1 - w]) - 1.0 for w in cfg.momentum_windows]))
        daily_ret = s.iloc[-(cfg.vol_window + 1) :].pct_change().dropna()
        rv60 = float(daily_ret.std(ddof=1) * np.sqrt(252.0))
        rv_eff = max(rv60, cfg.vol_floor)
        score = m_val / rv_eff

        if cfg.abs_filter_mode == "cash" and cash_hist is not None and len(cash_hist.dropna()) >= max_win + 1:
            cs = cash_hist.dropna()
            c_cur = float(cs.iloc[-1])
            thresh = float(np.mean([c_cur / float(cs.iloc[-1 - w]) - 1.0 for w in cfg.momentum_windows]))
            passed_abs = m_val > thresh
        elif cfg.abs_filter_mode == "ma200":
            ma200 = float(s.iloc[-200:].mean())
            passed_abs = (m_val > 0.0) and (cur_p > ma200)
        else:
            passed_abs = m_val > 0.0

        candidates.append((asset, score, m_val, rv_eff, passed_abs))

    if not candidates:
        return {cfg.safe_asset: 1.0}

    candidates.sort(key=lambda x: x[1], reverse=True)
    top_selected = candidates[: cfg.top_k]
    positive = [c for c in top_selected if c[4]]

    weights: Dict[str, float] = {}
    if len(positive) == 0:
        return {cfg.safe_asset: 1.0}

    if len(positive) == 1 and cfg.top_k >= 2:
        asset = positive[0][0]
        w_asset = cfg.single_pos_weight
        if asset in cfg.asset_caps:
            w_asset = min(w_asset, cfg.asset_caps[asset])
        weights[asset] = w_asset
        if 1.0 - w_asset > 1e-9:
            weights[cfg.safe_asset] = 1.0 - w_asset
        return weights

    if cfg.weighting == "equal":
        raw_w = {c[0]: 1.0 / len(positive) for c in positive}
    else:
        inv_vols = {c[0]: 1.0 / c[3] for c in positive}
        tot_iv = sum(inv_vols.values())
        raw_w = {k: v / tot_iv for k, v in inv_vols.items()}

    if cfg.asset_caps:
        for _ in range(len(raw_w) + 1):
            excess = 0.0
            uncapped = []
            for k in list(raw_w.keys()):
                cap = cfg.asset_caps.get(k, 1.0)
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
                weights[cfg.safe_asset] = weights.get(cfg.safe_asset, 0.0) + excess
                break

    for k, v in raw_w.items():
        weights[k] = weights.get(k, 0.0) + v

    s_tot = sum(weights.values())
    return {k: v / s_tot for k, v in weights.items() if v > 1e-9}


def build_rebalance_schedule(dates: pd.DatetimeIndex, mode: str, slice_offset: int = 0) -> Dict[pd.Timestamp, int]:
    schedule: Dict[pd.Timestamp, int] = {}
    if mode in ("dual_slice", "monthly"):
        by_month: Dict[Tuple[int, int], List[pd.Timestamp]] = {}
        for d in dates:
            by_month.setdefault((d.year, d.month), []).append(d)
        for ym in sorted(by_month.keys()):
            mdates = by_month[ym]
            idx_a = min(slice_offset, len(mdates) - 1)
            schedule[mdates[idx_a]] = 0
            if mode == "dual_slice":
                idx_b = min(10 + slice_offset, len(mdates) - 1)
                if idx_b != idx_a:
                    schedule[mdates[idx_b]] = 1
    elif mode == "weekly_4slice":
        seen = set()
        wk = 0
        for d in dates:
            iso = (d.isocalendar().year, d.isocalendar().week)
            if iso not in seen:
                seen.add(iso)
                schedule[d] = wk % 4
                wk += 1
    else:
        raise ValueError(f"Unknown rebalance_mode: {mode}")
    return schedule


def run_backtest(
    prices: pd.DataFrame,
    cash_index: pd.Series,
    cfg: StrategyConfig,
    start_date: str,
    end_date: Optional[str] = None,
) -> BacktestResult:
    all_assets = list(dict.fromkeys(cfg.risk_assets + ([cfg.safe_asset] if cfg.safe_asset != "CASH" else [])))
    p_df = prices[all_assets].copy()
    c_ser = cash_index.reindex(p_df.index).ffill()

    bt_dates = p_df.index[p_df.index >= pd.Timestamp(start_date)]
    if end_date is not None:
        bt_dates = bt_dates[bt_dates <= pd.Timestamp(end_date)]
    if len(bt_dates) < 20:
        raise ValueError("Backtest date range too short.")

    schedule = build_rebalance_schedule(bt_dates, cfg.rebalance_mode, cfg.slice_offset)
    n_slices = 2 if cfg.rebalance_mode == "dual_slice" else (4 if cfg.rebalance_mode == "weekly_4slice" else 1)
    slice_weights: List[Dict[str, float]] = [{cfg.safe_asset: 1.0} for _ in range(n_slices)]
    initialized = False

    cash_bal = float(cfg.initial_capital)
    shares: Dict[str, float] = {a: 0.0 for a in all_assets}
    slip_rate = cfg.slippage_bps / 10_000.0

    nav_list: List[float] = []
    weights_rows: List[Dict[str, float]] = []
    trades: List[Dict] = []
    total_turnover = 0.0
    total_slip = 0.0

    p_idx = p_df.index
    p_loc = {d: i for i, d in enumerate(p_idx)}

    for i_bt, d in enumerate(bt_dates):
        def port_val_at(dt: pd.Timestamp, c_bal: float) -> float:
            return c_bal + sum(shares[a] * float(p_df.loc[dt, a]) for a in all_assets if shares[a] > 0)

        # 1) Strictly T-1 signal, band check, sell share sizing, AND buy dollar planning
        #    (Computed BEFORE day-T T-Bill yield accrual so ZERO day-T data enters any order decision!)
        sell_sh_plan: Dict[str, float] = {}
        buy_amt_plan: Dict[str, float] = {}
        tgt_cash_w = 0.0
        tot_val_ref = 0.0
        has_rebalance = False

        if (d in schedule) or (not initialized):
            pos_in_all = p_loc[d]
            if pos_in_all > 0:
                has_rebalance = True
                prev_dt = p_idx[pos_in_all - 1]
                hist_p = p_df.iloc[:pos_in_all]
                hist_c = c_ser.iloc[:pos_in_all]
                new_w = compute_slice_weights(hist_p, hist_c, cfg)

                if not initialized:
                    slice_weights = [dict(new_w) for _ in range(n_slices)]
                    initialized = True
                    is_first_build = True
                else:
                    slice_weights[schedule[d]] = new_w
                    is_first_build = False

                target_w: Dict[str, float] = {}
                for sw in slice_weights:
                    for k, v in sw.items():
                        target_w[k] = target_w.get(k, 0.0) + v / n_slices
                tgt_cash_w = target_w.get("CASH", 0.0)

                # STRICT T-1 valuation using T-1 EOD cash_bal and T-1 close prices
                ref_dt = prev_dt
                tot_val_ref = port_val_at(ref_dt, cash_bal)

                for a in all_assets:
                    w_tgt = target_w.get(a, 0.0)
                    p_ref = float(p_df.loc[ref_dt, a])
                    cur_v_ref = shares[a] * p_ref
                    w_cur_ref = cur_v_ref / tot_val_ref if tot_val_ref > 0 else 0.0
                    diff = w_tgt - w_cur_ref

                    if is_first_build:
                        if w_tgt > 1e-6:
                            buy_amt_plan[a] = w_tgt * tot_val_ref
                    elif w_tgt <= 1e-9 and shares[a] > 1e-9:
                        sell_sh_plan[a] = shares[a]
                    elif shares[a] <= 1e-9 and w_tgt > 1e-6:
                        buy_amt_plan[a] = w_tgt * tot_val_ref
                    elif abs(diff) >= cfg.no_trade_band:
                        if diff < 0:
                            sell_sh_plan[a] = min(shares[a], (-diff * tot_val_ref) / p_ref)
                        else:
                            buy_amt_plan[a] = diff * tot_val_ref

        # 2) Earn daily T-Bill cash yield on overnight cash_bal carried from T-1 close to T close
        if i_bt > 0:
            prev_d = bt_dates[i_bt - 1]
            c_ret = float(c_ser.loc[d] / c_ser.loc[prev_d] - 1.0)
            cash_bal *= (1.0 + c_ret)

        # 3) Execute pre-planned T-1 orders at day-T close with slippage
        if has_rebalance:
            for a, sh_s in sell_sh_plan.items():
                px = float(p_df.loc[d, a])
                gross = sh_s * px
                cost = gross * slip_rate
                net = gross - cost
                shares[a] = max(0.0, shares[a] - sh_s)
                cash_bal += net
                total_slip += cost
                total_turnover += gross / max(tot_val_ref, 1.0)
                trades.append({"date": d, "asset": a, "action": "SELL", "amount": gross, "price": px, "shares": sh_s, "cost": cost})

            if buy_amt_plan:
                # Strictly use T-1 planned dollar amounts, bounded by realized cash above T-1 cash floor
                # (When target cash is 0%, deploy full available cash proportionally to T-1 buy plan to avoid cash drag)
                tot_want = sum(buy_amt_plan.values())
                cash_floor = tgt_cash_w * tot_val_ref
                avail_cash = max(0.0, cash_bal - cash_floor)
                if tot_want > 0 and avail_cash > 1.0:
                    if tgt_cash_w <= 1e-9:
                        spend_total = avail_cash / (1.0 + slip_rate)
                        scale = spend_total / tot_want
                    else:
                        scale = min(1.0, avail_cash / (tot_want * (1.0 + slip_rate)))
                    for a, want in buy_amt_plan.items():
                        amt = want * scale
                        if amt < 1.0:
                            continue
                        px = float(p_df.loc[d, a])
                        cost = amt * slip_rate
                        sh_b = amt / px
                        shares[a] += sh_b
                        cash_bal = max(0.0, cash_bal - amt - cost)
                        total_slip += cost
                        total_turnover += amt / max(tot_val_ref, 1.0)
                        trades.append({"date": d, "asset": a, "action": "BUY", "amount": amt, "price": px, "shares": sh_b, "cost": cost})

        # 4) Mark-to-market at day-T close
        tot_eod = port_val_at(d, cash_bal)
        nav_list.append(tot_eod)
        row_w = {a: (shares[a] * float(p_df.loc[d, a]) / tot_eod if tot_eod > 0 else 0.0) for a in all_assets}
        row_w["CASH"] = cash_bal / tot_eod if tot_eod > 0 else 1.0
        weights_rows.append(row_w)

    nav_ser = pd.Series(nav_list, index=bt_dates, name=cfg.name)
    wh_df = pd.DataFrame(weights_rows, index=bt_dates)
    tl_df = pd.DataFrame(trades)
    safe_col = cfg.safe_asset if cfg.safe_asset in wh_df.columns else "CASH"
    avg_safe = float(wh_df[safe_col].mean())

    return BacktestResult(
        config=cfg,
        nav=nav_ser,
        weights_history=wh_df,
        trade_log=tl_df,
        total_trades=len(trades),
        total_turnover=total_turnover,
        total_slippage_cost=total_slip,
        avg_safe_weight=avg_safe,
    )


def compute_metrics(nav: pd.Series, cash_index: Optional[pd.Series] = None) -> Dict[str, float]:
    n_days = (nav.index[-1] - nav.index[0]).days
    years = max(n_days / 365.25, 1e-6)
    tot_ret = float(nav.iloc[-1] / nav.iloc[0] - 1.0)
    cagr = float((nav.iloc[-1] / nav.iloc[0]) ** (1.0 / years) - 1.0)
    rets = nav.pct_change().dropna()
    ann_vol = float(rets.std(ddof=1) * np.sqrt(252.0))
    mdd = float((nav / nav.cummax() - 1.0).min())

    if cash_index is not None:
        c_sub = cash_index.reindex(nav.index).ffill()
        c_rets = c_sub.pct_change().dropna()
        excess = rets - c_rets.reindex(rets.index).fillna(0.0)
        sharpe = float(excess.mean() / excess.std(ddof=1) * np.sqrt(252.0)) if excess.std(ddof=1) > 0 else 0.0
    else:
        sharpe = float(rets.mean() / rets.std(ddof=1) * np.sqrt(252.0)) if rets.std(ddof=1) > 0 else 0.0

    calmar = cagr / abs(mdd) if mdd < -1e-9 else 0.0
    return {
        "years": years,
        "total_ret": tot_ret,
        "cagr": cagr,
        "ann_vol": ann_vol,
        "mdd": mdd,
        "sharpe": sharpe,
        "calmar": calmar,
        "end_val": float(nav.iloc[-1]),
    }


def run_buy_and_hold(price_ser: pd.Series, start_date: str, initial_capital: float = 100_000.0) -> pd.Series:
    s = price_ser[price_ser.index >= pd.Timestamp(start_date)].dropna()
    return s / float(s.iloc[0]) * initial_capital


def run_static_rebalanced(
    prices: pd.DataFrame,
    weights: Dict[str, float],
    start_date: str,
    initial_capital: float = 100_000.0,
) -> pd.Series:
    sub = prices[list(weights.keys())].loc[pd.Timestamp(start_date) :].dropna()
    dates = sub.index
    nav = float(initial_capital)
    shares = {k: nav * w / float(sub.iloc[0][k]) for k, w in weights.items()}
    vals = []
    prev_m = (dates[0].year, dates[0].month)
    for d in dates:
        cur_m = (d.year, d.month)
        tot = sum(shares[k] * float(sub.loc[d, k]) for k in weights)
        if cur_m != prev_m:
            shares = {k: tot * w / float(sub.loc[d, k]) for k, w in weights.items()}
            prev_m = cur_m
        vals.append(tot)
    return pd.Series(vals, index=dates)
