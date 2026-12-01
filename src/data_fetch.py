"""
US ETF Dual-Slice Multi-Asset Dual Momentum — Stage 1 Data Pipeline

Free open-source data via Yahoo Finance (yfinance, auto_adjust=True total return).
All core ETFs have 20+ years of pure live trading history (2004/2006 ~ present) — zero synthetic equity proxies needed.
Only pre-2007-01-11 T-Bill cash curve is backfilled using official ^IRX (13-Week US Treasury Bill yield) minus 0.15% ER.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List

import numpy as np
import pandas as pd
import yfinance as yf

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
PROC_DIR = ROOT / "data" / "processed"

CORE_TICKERS: List[str] = [
    # US Equities
    "SPY",   # S&P 500 (1993~)
    "QQQ",   # Nasdaq-100 (1999~)
    "QLD",   # ProShares Ultra QQQ 2x (2006-06-21~)
    "SSO",   # ProShares Ultra S&P500 2x (2006-06-21~)
    "IWM",   # Russell 2000 Small Cap (2000~)
    "VTV",   # Vanguard US Value (2004-01~)
    "XLP",   # US Consumer Staples Defensive (1998~)
    "SMH",   # VanEck Semiconductor (2000~)
    # International Equities
    "EFA",   # MSCI EAFE Developed ex-US (2001~)
    "EEM",   # MSCI Emerging Markets (2003~)
    "EWJ",   # MSCI Japan (1996~)
    # Commodities / Real Assets
    "GLD",   # SPDR Gold Shares (2004-11-18~)
    "DBC",   # Invesco DB Commodity Index (2006-02-06~)
    "VNQ",   # Vanguard US REITs (2004-09-29~)
    # US Treasuries & Cash
    "TLT",   # iShares 20+ Year Treasury Bond (2002-07~)
    "IEF",   # iShares 7-10 Year Treasury Bond (2002-07~)
    "SHV",   # iShares Short Treasury Bond 0-1Y (2007-01-11~)
    "SGOV",  # iShares 0-3 Month Treasury Bond (2020-05~; modern low-ER cash ETF)
]


def fetch_all_us_data(start: str = "2004-01-01", use_cache: bool = True) -> pd.DataFrame:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    PROC_DIR.mkdir(parents=True, exist_ok=True)
    out_csv = PROC_DIR / "us_assets_nav.csv"
    if use_cache and out_csv.exists():
        return pd.read_csv(out_csv, index_col=0, parse_dates=True)

    print(f"Downloading {len(CORE_TICKERS)} US ETFs + ^IRX from Yahoo Finance ({start} ~ present)...")
    dl_tickers = CORE_TICKERS + ["^IRX"]
    raw = yf.download(dl_tickers, start=start, auto_adjust=True, progress=False)
    close = raw["Close"].copy()
    close.index = pd.to_datetime(close.index).tz_localize(None).normalize()
    close = close[~close.index.duplicated(keep="last")].sort_index()

    # Save raw closes
    close.to_csv(RAW_DIR / "us_etf_adj_close.csv")

    # Authoritative NYSE trading calendar from SPY
    cal = close["SPY"].dropna().index
    df = pd.DataFrame(index=cal)
    for t in CORE_TICKERS:
        if t in close.columns:
            df[t] = close[t].reindex(cal).ffill()

    # Build continuous T-Bill cash total-return index (`CASH`):
    # - 2007-01-11 ~ present: pure live SHV (and SGOV blended post-2020 if desired; SHV is continuous 2007~now)
    # - 2004-01-02 ~ 2007-01-10: ^IRX 13-week T-Bill yield minus 0.15% ER
    shv = close["SHV"].reindex(cal)
    irx = (close["^IRX"].reindex(cal).ffill().bfill() / 100.0 - 0.0015).clip(lower=0.0)
    first_shv = shv.first_valid_index()
    cash = pd.Series(index=cal, dtype=float)
    cash.loc[first_shv:] = shv.loc[first_shv:].ffill()
    # Backfill prior to first_shv
    pre_dates = cal[cal < first_shv]
    anchor_val = float(cash.loc[first_shv])
    val = anchor_val
    for d in reversed(pre_dates):
        r_d = float(irx.loc[d]) / 252.0
        val = val / (1.0 + r_d)
        cash.loc[d] = val
    df["CASH"] = cash / float(cash.iloc[0])

    # Anomaly audit
    report: Dict[str, dict] = {}
    for t in CORE_TICKERS + ["CASH"]:
        s = df[t].dropna()
        r = s.pct_change().dropna()
        max_up = float(r.max())
        max_dn = float(r.min())
        report[t] = {
            "start": str(s.index[0].date()),
            "end": str(s.index[-1].date()),
            "days": int(len(s)),
            "max_1d_up_pct": round(max_up * 100, 2),
            "max_1d_dn_pct": round(max_dn * 100, 2),
            "last_adj_close": round(float(s.iloc[-1]), 4),
        }

    df.to_csv(out_csv)
    (PROC_DIR / "data_audit_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"[OK] Saved {out_csv} ({len(df)} NYSE trading days: {df.index[0].date()} -> {df.index[-1].date()})")
    return df


if __name__ == "__main__":
    df = fetch_all_us_data(use_cache=False)
    for col in ["SPY", "QQQ", "QLD", "VTV", "EFA", "EEM", "GLD", "DBC", "VNQ", "TLT", "IEF", "CASH"]:
        s = df[col].dropna()
        print(f"  {col:5s}: {s.index[0].date()} -> {s.index[-1].date()} ({len(s):4d}d) last={s.iloc[-1]:.2f}")
