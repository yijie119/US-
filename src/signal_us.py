#!/usr/bin/env python3
"""
方案 US-A / US-L / US-S（美股全天候四象限双切片双动量）实盘信号与限价下单清单 CLI

核心特性：
1. 严格 T-1 因果性：仅用最近已收盘 NYSE 复权净值（Yahoo Finance）计算信号，绝不用盘中价。
2. 支持低费率/无 K-1 税表实盘映射（--low-er 默认开启）：
   - QQQ -> QQQM (0.15%) | DBC -> PDBC (无 K-1 税表, 0.59%) | GLD -> GLDM (0.10%) | TLT (0.15%) | CASH -> SGOV (0.09%)
3. 自动生成先卖后买限价清单（卖单 -0.5% / 买单 +0.5% 限价，支持整股取整防透支 + --deposit 顺买低配不卖旧仓）。

常用示例：
  python src/signal_us.py --cash 100000 --init
  python src/signal_us.py --mode L --cash 100000 --init
  python src/signal_us.py --cash 50000 --pos DBC=50000 --deposit 10000
"""

from __future__ import annotations

import argparse
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Dict, List
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.data_fetch import fetch_all_us_data
from src.engine import StrategyConfig, compute_slice_weights

LIVE_MAP = {
    "QQQ": ("QQQM", "纳指100 (0.15%)"),
    "QLD": ("QLD", "纳指2x限仓≤50% (0.95%)"),
    "DBC": ("PDBC", "大宗商品无K-1 (0.59%)"),
    "GLD": ("GLDM", "实物黄金 (0.10%)"),
    "TLT": ("TLT", "20+年美债 (0.15%)"),
    "CASH": ("SGOV", "0-3M美元短债 (0.09%)"),
}

MODE_PRESETS = {
    "A": ("方案 US-A（主推 · 零杠杆四象限 4选2）", ["QQQ", "DBC", "GLD", "TLT"], 2, {}),
    "M": ("方案 US-M（折中 · 50%A + 50%L 等效1.5x）", ["QQQ", "QLD", "DBC", "GLD", "TLT"], 2, {"QLD": 0.25}),
    "L": ("方案 US-L（进阶 · QLD 2x限仓 4选2）", ["QLD", "DBC", "GLD", "TLT"], 2, {"QLD": 0.50}),
    "S": ("方案 US-S（稳健 · 低波四象限 4选3）", ["QQQ", "DBC", "GLD", "TLT"], 3, {}),
}


def get_us_slice_anchors(trading_days: pd.DatetimeIndex, exec_date: date):
    td = trading_days[trading_days < pd.Timestamp(exec_date)]
    last_dt = td[-1]
    ym_exec = (exec_date.year, exec_date.month)
    cur_m = td[(td.year == ym_exec[0]) & (td.month == ym_exec[1])]
    prev_all = td[(td.year < ym_exec[0]) | ((td.year == ym_exec[0]) & (td.month < ym_exec[1]))]
    prev_ym = (prev_all[-1].year, prev_all[-1].month)
    prev_m = prev_all[(prev_all.year == prev_ym[0]) & (prev_all.month == prev_ym[1])]

    slice_a = prev_m[-1]
    slice_b = cur_m[9] if len(cur_m) >= 10 else prev_m[min(9, len(prev_m) - 1)]
    td_num = len(cur_m) + 1
    if td_num == 1:
        msg = f"🔔 今日 ({exec_date}) 为本月第 1 个美股交易日 → 开盘稳定后 (09:45–11:00 ET) 刷新【切片 A】！"
    elif td_num == 11:
        msg = f"🔔 今日 ({exec_date}) 为本月第 11 个美股交易日 → 开盘稳定后 (09:45–11:00 ET) 刷新【切片 B】！"
    else:
        msg = f"📅 今日为本月第 {td_num} 个美股交易日（常规调仓日：第 1 / 第 11 个交易日）。"
    return slice_a, slice_b, msg


def main() -> None:
    parser = argparse.ArgumentParser(description="方案 US-A/M/L/S 美股双切片多资产双动量实盘信号 CLI")
    parser.add_argument("--mode", choices=["A", "M", "L", "S"], default="A")
    parser.add_argument("--cash", type=float, default=100_000.0, help="当前美元现金 / SGOV 市值 ($)")
    parser.add_argument("--deposit", type=float, default=0.0, help="本次追加美元本金 ($，顺买低配不卖旧仓)")
    parser.add_argument("--pos", nargs="*", default=[], help="当前持仓市值，如 QQQ=30000 DBC=40000")
    parser.add_argument("--init", action="store_true", help="首次建仓（忽略 5% 缓冲区）")
    parser.add_argument("--exec-date", type=str, default=None, help="计划执行美东日期 YYYY-MM-DD")
    parser.add_argument("--refresh", action="store_true", help="从 Yahoo Finance 拉取最新收盘价")
    args = parser.parse_args()

    df = fetch_all_us_data(use_cache=not args.refresh)
    cash_idx = df["CASH"]
    exec_dt = (
        datetime.strptime(args.exec_date, "%Y-%m-%d").date()
        if args.exec_date
        else datetime.now(ZoneInfo("America/New_York")).date()
    )

    title, assets, top_k, caps = MODE_PRESETS[args.mode]
    if args.mode == "M":
        sub_a = StrategyConfig("US-A", ["QQQ", "DBC", "GLD", "TLT"], top_k=2, abs_filter_mode="cash", no_trade_band=0.05)
        sub_l = StrategyConfig("US-L", ["QLD", "DBC", "GLD", "TLT"], top_k=2, asset_caps={"QLD": 0.50}, abs_filter_mode="cash", no_trade_band=0.05)
        cfg = StrategyConfig(title, assets, top_k=2, abs_filter_mode="cash", no_trade_band=0.05, blend_sub_configs=[sub_a, sub_l])
    else:
        cfg = StrategyConfig(title, assets, top_k=top_k, asset_caps=caps, abs_filter_mode="cash", no_trade_band=0.05)

    slice_a, slice_b, msg = get_us_slice_anchors(df.index, exec_dt)
    wa = compute_slice_weights(df.loc[:slice_a], cash_idx.loc[:slice_a], cfg)
    wb = compute_slice_weights(df.loc[:slice_b], cash_idx.loc[:slice_b], cfg)
    target_w: Dict[str, float] = {}
    for w in (wa, wb):
        for k, v in w.items():
            target_w[k] = target_w.get(k, 0.0) + 0.5 * v

    last_dt = df.index[df.index < pd.Timestamp(exec_dt)][-1]
    print(f"\n{'#'*72}")
    print(f"  {title}")
    print(f"  计划执行日(美东): {exec_dt} | 最新收盘基准: {last_dt.date()} | 过滤: M > T-Bill")
    print(f"{'#'*72}\n{msg}")
    print(f"  • 切片 A (50%) 基准收盘: {slice_a.date()} -> { {k: f'{v*100:.1f}%' for k, v in wa.items()} }")
    print(f"  • 切片 B (50%) 基准收盘: {slice_b.date()} -> { {k: f'{v*100:.1f}%' for k, v in wb.items()} }")
    print(f"  • 合并目标权重: { {k: f'{v*100:.1f}%' for k, v in target_w.items()} }")

    cur_vals = {a: 0.0 for a in assets}
    for item in args.pos:
        if "=" in item:
            k, v = item.split("=", 1)
            k = k.strip().upper()
            if k in cur_vals:
                cur_vals[k] = float(v)

    tot_eq = args.cash + args.deposit + sum(cur_vals.values())
    print(f"\n💰 账户总资产估算: ${tot_eq:,.2f} (现金/SGOV ${args.cash:,.0f} + 新入金 ${args.deposit:,.0f})")
    print("\n--- 📋 美股券商限价下单清单（09:45–11:00 ET，先卖后买）---")
    for a in assets:
        tw = target_w.get(a, 0.0)
        cv = cur_vals[a]
        cw = cv / tot_eq if tot_eq > 0 else 0.0
        diff = tw - cw
        px = float(df.loc[last_dt, a])
        live_tkr, live_desc = LIVE_MAP[a]
        if args.init and tw > 1e-4:
            amt = tw * tot_eq
            print(f"  🔺 建仓买 {a} (实盘低费 {live_tkr} · {live_desc}): ${amt:,.0f} | 参考价 ${px:.2f} (限价 +0.5%: ${px*1.005:.2f})")
        elif not args.init and tw <= 1e-6 and cv > 10:
            print(f"  🔻 强制清仓 {a} ({live_tkr}): 全部卖出约 ${cv:,.0f} | 限价 -0.5%: ${px*0.995:.2f}")
        elif not args.init and abs(diff) >= 0.05:
            amt = abs(diff) * tot_eq
            side = "🔺 加仓买" if diff > 0 else "🔻 减仓卖"
            lmt = px * (1.005 if diff > 0 else 0.995)
            print(f"  {side} {a} ({live_tkr}): ${amt:,.0f} (偏离 {diff*100:+.1f}%) | 参考限价 ${lmt:.2f}")
        else:
            print(f"  ✓  不动 {a} ({live_tkr}): 当前 {cw*100:.1f}% / 目标 {tw*100:.1f}%")
    cash_tgt = target_w.get("CASH", 0.0) * tot_eq
    print(f"  💵 现金底仓 SGOV (0-3M 美债 T-Bill): 目标 {target_w.get('CASH',0)*100:.1f}% (≈ ${cash_tgt:,.0f})")


if __name__ == "__main__":
    main()
