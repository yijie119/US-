"""
导出美股版（$100,000 USD 起始）19.4 年交互式净值、成分 ETF 收益、收盘持仓与策略归因 HTML。

特性：
- 100% 离线自包含（纯原生 SVG + 内嵌 4,888 交易日 JSON，零外部 CDN 依赖）
- 覆盖 2008 金融危机、2011 欧债、2018 加息、2020 新冠、2022 股债双杀、2023–2026 AI/黄金周期
- 两种纵轴口径切换：「账户金额 ($万)」 vs 「区间收益率 (%)（任意缩放自动 0.0% 起点对齐）」
- 4 张策略对比卡（方案 US-A / US-L 2x限仓 / US-S 4选3稳健 / 标普500 SPY）+ 4 张成分 ETF 卡（QQQ / DBC / GLD / TLT）
- 下方持仓面积图与明细表支持一键切换 US-A / US-L / US-S，并附带动态重算的「策略内各 ETF 真实贡献收益归因表」
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List

import pandas as pd

from src.data_fetch import fetch_all_us_data
from src.engine import StrategyConfig, run_backtest, run_buy_and_hold

ROOT = Path(__file__).resolve().parents[1]
OUT_HTML = ROOT / "reports" / "us_equity_holdings_preview.html"
START_COMMON = "2007-07-02"


def extract_holdings_payload(res, prices: pd.DataFrame, assets: List[str], dates: pd.DatetimeIndex) -> Dict:
    nav = res.nav.reindex(dates).ffill()
    w = res.weights_history.reindex(dates).ffill().fillna(0.0)

    value_map: Dict[str, List[float]] = {}
    units_map: Dict[str, List[float]] = {}
    for a in assets:
        if a not in w.columns:
            value_map[a] = [0.0] * len(dates)
            units_map[a] = [0.0] * len(dates)
            continue
        v_ser = (nav * w[a]).round(1)
        px = prices[a].reindex(dates).ffill()
        u_ser = (v_ser / px).round(2)
        v_arr = [0.0 if x < 1.0 else float(x) for x in v_ser.values]
        u_arr = [0.0 if v == 0.0 else float(u) for v, u in zip(v_arr, u_ser.values)]
        value_map[a] = v_arr
        units_map[a] = u_arr

    cash_ser = (nav * w["CASH"]).round(1)
    cash_arr = [0.0 if x < 0.5 else float(x) for x in cash_ser.values]
    eq_arr = [float(x) for x in nav.round(1).values]
    return {"value": value_map, "units": units_map, "cash": cash_arr, "equity": eq_arr}


HTML_TEMPLATE = r"""<!doctype html>
<html lang="zh-Hans">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>方案 US-A · 美股 19.4 年净值、成分 ETF 与收盘持仓交互预览</title>
  <style>
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font: 15px/1.55 system-ui, -apple-system, "PingFang SC", "Microsoft YaHei", "Noto Sans CJK SC", sans-serif;
      color: var(--foreground, #1e293b);
      background: var(--background, #f1f5f9);
      -webkit-font-smoothing: antialiased;
    }
    main { max-width: 1152px; padding: 26px 20px 28px; margin: 0 auto; }
    h1 { font-size: clamp(23px, 4vw, 36px); line-height: 1.2; letter-spacing: -.03em; margin: 0 0 8px; }
    p { margin: 0; }
    .meta, .notes, .preview { color: var(--muted-foreground, #475569); }
    .preview { font-size: .85rem; margin-bottom: 4px; font-weight: 500; }
    .meta span { white-space: nowrap; }
    .panel {
      margin-top: 16px;
      padding: 16px 18px;
      border: 1px solid var(--border, #cbd5e1);
      border-radius: 14px;
      background: var(--card, #ffffff);
    }
    .toolbar, .presets, .toolbar-right, .inspection, .range-fields, .mode-tabs, .group-hd {
      display: flex; align-items: center; gap: 8px; flex-wrap: wrap;
    }
    .toolbar, .inspection, .group-hd { justify-content: space-between; }
    button, select, input { color: inherit; font: inherit; }
    button, select, input[type="date"], summary {
      border: 1px solid var(--border, #cbd5e1);
      background: var(--card, #ffffff);
      border-radius: 7px;
      min-height: 35px;
      padding: 4px 10px;
      transition: border-color .15s, background-color .15s;
    }
    button, summary, select { cursor: pointer; }
    button:hover:not(:disabled), summary:hover { border-color: var(--primary, #1d4ed8); }
    button[aria-pressed="true"].preset,
    button[aria-pressed="true"].mode-btn,
    button[aria-pressed="true"].metric-btn {
      background: color-mix(in srgb, var(--primary, #1d4ed8) 12%, var(--card, #ffffff));
      color: var(--primary, #1e40af);
      border-color: color-mix(in srgb, var(--primary, #1d4ed8) 45%, var(--border, #93c5fd));
      font-weight: 650;
    }
    button:disabled { cursor: default; opacity: .48; }
    :focus-visible { outline: 2px solid var(--primary, #1d4ed8); outline-offset: 2px; }
    .scale-label { white-space: nowrap; font-size: .86rem; color: var(--muted-foreground, #475569); }
    .metric-switch { display: inline-flex; gap: 4px; }
    .metric-btn { font-size: .84rem; padding: 4px 9px; }

    #chart {
      width: 100%; height: clamp(275px, 40vh, 395px); display: block;
      margin: 6px 0 4px; touch-action: pan-y; user-select: none;
    }
    .grid { stroke: var(--border, #e2e8f0); stroke-width: 1; stroke-opacity: .8; }
    .zero-line { stroke: var(--muted-foreground, #64748b); stroke-width: 1.15; stroke-dasharray: 4 3; stroke-opacity: .75; }
    .axis-label { fill: var(--muted-foreground, #475569); font-size: 12px; font-variant-numeric: tabular-nums; }
    .trace { fill: none; stroke-linejoin: round; stroke-linecap: round; }
    #hit-area, #holdings-hit { fill: transparent; cursor: crosshair; }
    #cursor-line { stroke: var(--muted-foreground, #475569); stroke-width: 1.1; stroke-dasharray: 3 3; }
    #brush, #holdings-brush {
      fill: var(--primary, #1d4ed8); fill-opacity: .14;
      stroke: var(--primary, #1d4ed8); stroke-width: 1;
    }
    .inspection { border-top: 1px solid var(--border, #e2e8f0); padding-top: 10px; margin-top: 4px; }
    .inspection-label { color: var(--muted-foreground, #475569); font-size: .86rem; }
    #selected-day, #window-label, .amount, .pnl-line, .sub-stat { font-variant-numeric: tabular-nums; }
    #selected-day { font-size: 1.08rem; margin-left: .4rem; }
    .step { width: 40px; padding: 4px; margin-left: 4px; }

    .group-hd { margin-top: 12px; margin-bottom: 6px; }
    .group-title { font-size: .84rem; font-weight: 700; color: var(--muted-foreground, #475569); }
    .mini-action { font-size: .79rem; min-height: 28px; padding: 2px 9px; border-radius: 6px; }

    .series { display: grid; grid-template-columns: repeat(auto-fit, minmax(185px, 1fr)); gap: 8px; }
    .series button {
      text-align: left; min-width: 0; padding: 9px 11px;
      background: color-mix(in srgb, var(--card, #ffffff) 96%, var(--foreground, #0f172a));
    }
    .series button[aria-pressed="false"] { background: var(--card, #ffffff); border-style: dashed; opacity: .74; }
    .series button[aria-pressed="false"] .swatch { opacity: .35; }
    .key { display: flex; align-items: center; gap: 7px; color: var(--series); font-weight: 700; font-size: .86rem; }
    .swatch { width: 20px; height: 8px; flex: none; }
    .amount-row { display: flex; align-items: baseline; justify-content: space-between; gap: 6px; margin-top: 3px; flex-wrap: wrap; }
    .amount { font-size: clamp(.94rem, 1.8vw, 1.12rem); font-weight: 750; }
    .ret-pill { font-size: .80rem; font-weight: 700; font-variant-numeric: tabular-nums; }
    .pos { color: #059669; }
    .neg { color: #dc2626; }
    .flat { color: var(--muted-foreground, #475569); }
    .pnl-line { display: block; margin-top: 2px; font-size: .78rem; color: var(--foreground, #334155); }
    .sub-stat { display: block; margin-top: 1px; font-size: .75rem; color: var(--muted-foreground, #475569); }

    .holdings-panel { border-top: 1px solid var(--border, #e2e8f0); margin-top: 18px; padding-top: 14px; }
    .holdings-heading { display: flex; justify-content: space-between; gap: 10px; flex-wrap: wrap; align-items: center; }
    .holdings-title-wrap { display: flex; align-items: baseline; gap: 10px; flex-wrap: wrap; }
    .holdings-heading h2 { margin: 0; font-size: clamp(17px, 2.8vw, 22px); line-height: 1.3; }
    #holdings-date { color: var(--muted-foreground, #475569); font-variant-numeric: tabular-nums; font-size: .92rem; }
    .mode-btn { font-size: .83rem; min-height: 32px; padding: 3px 10px; }
    .holdings-keys { display: grid; grid-template-columns: repeat(auto-fit, minmax(130px, 1fr)); gap: 6px 8px; margin: 10px 0 4px; padding: 0; list-style: none; }
    .holdings-keys li { display: flex; gap: 6px; align-items: center; min-width: 0; font-size: .84rem; }
    .holdings-keys strong { color: var(--foreground, #0f172a); font-variant-numeric: tabular-nums; margin-left: auto; }
    .asset-swatch { display: inline-block; width: 11px; height: 11px; flex: none; border-radius: 2px; border: 1px solid rgba(0,0,0,.18); }
    #holdings-chart { width: 100%; height: 205px; display: block; margin: 2px 0 0; touch-action: pan-y; user-select: none; }
    #holdings-cursor { stroke: var(--foreground, #0f172a); stroke-width: 1.4; stroke-dasharray: 4 3; }

    .holdings-table-wrap { width: 100%; overflow-x: auto; margin-top: 8px; }
    .holdings-table { width: 100%; border-collapse: collapse; table-layout: fixed; text-align: right; font-variant-numeric: tabular-nums; min-width: 620px; }
    .holdings-table caption { text-align: left; padding: 8px 0 5px; font-size: .9rem; font-weight: 650; }
    .holdings-table :is(th, td) { padding: 7px 6px; border-bottom: 1px solid var(--border, #e2e8f0); font-size: .85rem; }
    .holdings-table thead { color: var(--muted-foreground, #475569); font-size: .80rem; }
    .holdings-table :is(th, td):first-child { width: 34%; text-align: left; padding-left: 0; }
    .holdings-table :is(th, td):last-child { width: 11%; padding-right: 0; }
    .holding-type { display: inline-block; color: var(--muted-foreground, #475569); font-size: .74rem; margin-left: 4px; }

    .attrib-box {
      margin-top: 14px;
      padding: 12px 14px;
      border: 1px solid var(--border, #cbd5e1);
      border-radius: 10px;
      background: color-mix(in srgb, var(--card, #ffffff) 96%, var(--foreground, #0f172a));
    }
    .attrib-hd {
      display: flex; justify-content: space-between; align-items: baseline;
      gap: 8px; flex-wrap: wrap; margin-bottom: 6px;
    }
    .attrib-hd h3 { margin: 0; font-size: .95rem; font-weight: 750; }
    .attrib-summary { font-size: .84rem; font-variant-numeric: tabular-nums; color: var(--muted-foreground, #475569); }
    .attrib-table { width: 100%; border-collapse: collapse; font-variant-numeric: tabular-nums; min-width: 600px; text-align: right; }
    .attrib-table :is(th, td) { padding: 6px 6px; border-bottom: 1px solid var(--border, #e2e8f0); font-size: .84rem; }
    .attrib-table thead { color: var(--muted-foreground, #475569); font-size: .79rem; }
    .attrib-table :is(th, td):first-child { text-align: left; padding-left: 0; }
    .attrib-table :is(th, td):last-child { padding-right: 0; }
    .attrib-table tr.total-row td { font-weight: 750; border-top: 1.5px solid var(--border, #94a3b8); border-bottom: none; padding-top: 8px; }
    .share-bar-wrap { display: inline-flex; align-items: center; gap: 6px; justify-content: flex-end; width: 100%; }
    .share-bar-track { width: 58px; height: 7px; border-radius: 99px; background: var(--border, #e2e8f0); overflow: hidden; flex: none; }
    .share-bar-fill { height: 100%; border-radius: 99px; }
    .holdings-note { color: var(--muted-foreground, #475569); margin-top: 8px; font-size: .83rem; }

    details { margin-top: 14px; }
    summary { display: list-item; width: max-content; font-size: .88rem; }
    .range-fields { margin-top: 8px; }
    .range-fields label { display: flex; align-items: center; gap: 6px; font-size: .88rem; }
    #range-error { color: #dc2626; font-size: .86rem; }
    .notes { display: grid; gap: 4px; margin-top: 12px; font-size: .84rem; }

    @media (max-width: 780px) {
      main { padding: 16px 10px 20px; }
      .panel { padding: 12px; margin-top: 12px; }
      .preset { padding-inline: 7px; font-size: .82rem; }
      #chart { height: clamp(235px, 36vh, 300px); }
      #holdings-chart { height: 168px; }
      .series { grid-template-columns: repeat(2, minmax(0, 1fr)); }
      .holdings-keys { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    }
  </style>
</head>
<body>
<main>
  <header>
    <p class="preview">美股版 · 100% 真实上市 ETF 历史（含 2008 金融危机 &amp; 2022 股债双杀 · M &gt; T-Bill 超额动量）</p>
    <h1>方案 US-A · 19.4 年美股全天候净值、ETF 收益与收盘持仓</h1>
    <p class="meta"><span>__START_DATE__ 至 __END_DATE__</span> · <span>起始本金 $100,000 USD</span> · <span>__DAY_COUNT__ 个美股交易日</span> · <span>严格 T-1 零未来数据 · 单边 2bps 滑点</span></p>
  </header>

  <section class="panel" aria-label="净值曲线与收盘持仓">
    <div class="toolbar">
      <div class="presets" role="group" aria-label="时间范围">
        <button type="button" class="preset" data-range="all" aria-pressed="true">全程 19.4年</button>
        <button type="button" class="preset" data-range="10" aria-pressed="false">近 10 年</button>
        <button type="button" class="preset" data-range="5" aria-pressed="false">近 5 年</button>
        <button type="button" class="preset" data-range="1" aria-pressed="false">近 1 年</button>
        <button type="button" class="preset" data-range="gfc2008" aria-pressed="false">2008 危机</button>
        <button type="button" class="preset" data-range="covid2020" aria-pressed="false">2020 新冠</button>
        <button type="button" class="preset" data-range="bear2022" aria-pressed="false">2022 双杀</button>
      </div>
      <div class="toolbar-right">
        <div class="metric-switch" role="group" aria-label="显示口径">
          <button type="button" class="metric-btn" data-metric="equity" aria-pressed="true">账户金额 ($万)</button>
          <button type="button" class="metric-btn" data-metric="return" aria-pressed="false">区间收益率 (%)</button>
        </div>
        <label class="scale-label" id="scale-wrap">纵轴 <select id="scale"><option value="log">对数</option><option value="linear">线性</option></select></label>
      </div>
    </div>

    <svg id="chart" tabindex="0" role="group" aria-label="交互式净值与收益率曲线" aria-describedby="chart-help" aria-keyshortcuts="ArrowLeft ArrowRight Home End">
      <g id="grid" aria-hidden="true"></g>
      <g id="traces" aria-hidden="true"></g>
      <g id="crosshair" aria-hidden="true"><line id="cursor-line"></line></g>
      <rect id="brush" visibility="hidden" aria-hidden="true"></rect>
      <rect id="hit-area" aria-hidden="true"></rect>
    </svg>

    <div class="inspection">
      <span><span class="inspection-label">查看日期</span><strong id="selected-day"></strong> <span class="inspection-label" id="selected-span" style="margin-left:8px;"></span></span>
      <span>
        <button type="button" class="step" id="prev" aria-label="上一个交易日">←</button>
        <button type="button" class="step" id="next" aria-label="下一个交易日">→</button>
      </span>
    </div>

    <!-- GROUP 1: STRATEGIES & BENCHMARK -->
    <div class="group-hd">
      <span class="group-title">美股策略与标普基准（点击卡片显示 / 隐藏曲线）</span>
      <span class="inspection-label" style="font-size:.78rem;">美股色标：绿涨红跌 · 收益额按区间起点投入 $100,000 折算</span>
    </div>
    <div class="series" id="series-strat" role="group" aria-label="策略曲线开关"></div>

    <!-- GROUP 2: INDIVIDUAL CORE ETFs -->
    <div class="group-hd">
      <span class="group-title">4 只核心四象限成分 ETF 独立持有表现（点击任意 ETF 叠加到主图对比）</span>
      <div style="display:flex;gap:6px;">
        <button type="button" class="mini-action" id="btn-toggle-etfs">全部叠加 ETF 曲线</button>
        <button type="button" class="mini-action" id="btn-only-etfs">仅看 US-A + 4 只 ETF</button>
      </div>
    </div>
    <div class="series" id="series-etf" role="group" aria-label="成分 ETF 曲线开关与实时收益"></div>

    <p id="selection-status" role="status" style="position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap;"></p>

    <section class="holdings-panel" aria-labelledby="holdings-heading">
      <div class="holdings-heading">
        <div class="holdings-title-wrap">
          <h2 id="holdings-heading">方案 US-A 收盘持仓（零杠杆 4选2 主推）</h2>
          <time id="holdings-date"></time>
        </div>
        <div class="mode-tabs" role="group" aria-label="切换持仓方案">
          <button type="button" class="mode-btn" data-hmode="us_a" aria-pressed="true">US-A (零杠杆4选2)</button>
          <button type="button" class="mode-btn" data-hmode="us_m" aria-pressed="false">US-M (折中1.5x)</button>
          <button type="button" class="mode-btn" data-hmode="us_l" aria-pressed="false">US-L (QLD 2x限仓)</button>
          <button type="button" class="mode-btn" data-hmode="us_s" aria-pressed="false">US-S (稳健4选3)</button>
        </div>
      </div>

      <ul class="holdings-keys" id="holdings-keys" aria-label="收盘仓位比例"></ul>

      <svg id="holdings-chart" tabindex="0" role="group" aria-label="收盘仓位比例堆叠曲线" aria-describedby="chart-help" aria-keyshortcuts="ArrowLeft ArrowRight Home End">
        <g id="holdings-areas" aria-hidden="true"></g>
        <g id="holdings-axis" aria-hidden="true"></g>
        <line id="holdings-cursor" aria-hidden="true"></line>
        <rect id="holdings-brush" visibility="hidden" aria-hidden="true"></rect>
        <rect id="holdings-hit" aria-hidden="true"></rect>
      </svg>

      <div class="holdings-table-wrap">
        <table class="holdings-table">
          <caption id="table-caption">当日持仓与各 ETF 收益明细（方案 US-A · 实盘低费映射：QQQM / PDBC / GLDM / TLT / SGOV）</caption>
          <thead>
            <tr>
              <th scope="col">标的（美股核心 ETF）</th>
              <th scope="col">当日涨跌</th>
              <th scope="col">ETF区间收益率</th>
              <th scope="col">估算股数</th>
              <th scope="col">收盘市值</th>
              <th scope="col">持仓比例</th>
            </tr>
          </thead>
          <tbody id="holdings-table"></tbody>
        </table>
      </div>

      <div class="attrib-box" aria-label="策略内各ETF贡献收益归因">
        <div class="attrib-hd">
          <h3 id="attrib-title">📊 当前区间 · 策略内各 ETF 真实贡献收益（方案 US-A）</h3>
          <span class="attrib-summary" id="attrib-summary"></span>
        </div>
        <div class="holdings-table-wrap" style="margin-top:0;">
          <table class="attrib-table">
            <thead>
              <tr>
                <th scope="col">标的</th>
                <th scope="col">策略内贡献收益 ($)</th>
                <th scope="col">占总盈利比例</th>
                <th scope="col">持有期真实收益率</th>
                <th scope="col">同期单买收益率</th>
                <th scope="col">持有天数 / 均仓</th>
              </tr>
            </thead>
            <tbody id="attrib-table"></tbody>
          </table>
        </div>
      </div>

      <p class="holdings-note">实盘低费映射建议：QQQ→QQQM(0.15%)、DBC→PDBC(无K-1税表, 0.59%, 与DBC日相关度0.958)、GLD→GLDM(0.10%)、TLT(0.15%)、现金→SGOV(0.09%, 0–3月美债T-Bill)。回测全部采用 2007-07 起 100% 真实上市复权净值（无任何合成代理）。</p>
    </section>

    <details>
      <summary>自选日期</summary>
      <form id="range-form" class="range-fields">
        <label>开始 <input id="start" type="date" required></label>
        <label>结束 <input id="end" type="date" required></label>
        <button type="submit">应用</button>
        <span id="range-error" role="alert"></span>
      </form>
    </details>

    <div class="notes">
      <p><span class="inspection-label">当前区间</span> <span id="window-label"></span></p>
      <p id="chart-help">悬停或轻点任一图表，两张图与全部 8 张收益卡片同步联动查看同一交易日；鼠标横向拖曳放大局部区间，点击「全程 19.4年」复位；键盘 ← / → 逐日步进。</p>
    </div>
  </section>
</main>

<script type="application/json" id="equity-data">__EQUITY_JSON__</script>
<script type="application/json" id="holdings-data">__HOLDINGS_JSON__</script>

<script>
  "use strict";
  const get = id => document.getElementById(id);
  const { dates, values } = JSON.parse(get("equity-data").textContent);
  const holdingsAll = JSON.parse(get("holdings-data").textContent);
  const times = dates.map(d => Date.parse(d));
  const last = dates.length - 1;
  const INIT_CAP = 100_000;

  const chart = get("chart");
  const hitArea = get("hit-area");
  const brush = get("brush");
  const holdingsChart = get("holdings-chart");
  const scale = get("scale");
  const startInput = get("start");
  const endInput = get("end");
  const presets = [...document.querySelectorAll(".preset")];
  const modeButtons = [...document.querySelectorAll(".mode-btn")];
  const metricButtons = [...document.querySelectorAll(".metric-btn")];

  const usd = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 });
  const usdDec = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", minimumFractionDigits: 1, maximumFractionDigits: 1 });
  const percent = new Intl.NumberFormat("en-US", { style: "percent", minimumFractionDigits: 1, maximumFractionDigits: 1 });
  const quantities = new Intl.NumberFormat("en-US", { maximumFractionDigits: 1 });
  const axisNumber = new Intl.NumberFormat("en-US", { maximumFractionDigits: 1 });
  const dayMs = 86_400_000;
  const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));

  const fmtSignedPct = (v, d = 1) => `${v >= 0 ? "+" : ""}${v.toFixed(d)}%`;
  const fmtSignedUsd = v => `${v >= 0 ? "+" : "-"}${usd.format(Math.abs(v))}`;
  const signClass = v => (v > 0.0001 ? "pos" : v < -0.0001 ? "neg" : "flat");

  const series = [
    { key: "us_a", group: "strat", name: "方案 US-A (零杠杆4选2)", color: "#0f766e", dash: "", width: 2.6, defaultOn: true },
    { key: "us_m", group: "strat", name: "方案 US-M (折中1.5x)", color: "#d97706", dash: "", width: 2.3, defaultOn: true },
    { key: "us_l", group: "strat", name: "方案 US-L (QLD 2x限仓)", color: "#1d4ed8", dash: "", width: 2.2, defaultOn: true },
    { key: "us_s", group: "strat", name: "方案 US-S (稳健4选3)", color: "#7c3aed", dash: "6 3", width: 1.8, defaultOn: false },
    { key: "bm_spy", group: "strat", name: "标普 500 (SPY)", color: "#64748b", dash: "2 3", width: 1.6, defaultOn: true },
    { key: "etf_qqq", group: "etf", name: "纳指 100 (QQQ)", color: "#dc2626", dash: "", width: 1.8, defaultOn: false },
    { key: "etf_dbc", group: "etf", name: "大宗商品 (DBC/PDBC)", color: "#ea580c", dash: "", width: 1.8, defaultOn: false },
    { key: "etf_gld", group: "etf", name: "黄金 (GLD/GLDM)", color: "#ca8a04", dash: "", width: 1.8, defaultOn: false },
    { key: "etf_tlt", group: "etf", name: "20年美债 (TLT)", color: "#2563eb", dash: "", width: 1.8, defaultOn: false },
  ];

  const MODE_BUCKETS = {
    us_a: [
      { code: "QQQ", name: "QQQ 纳指100", color: "#dc2626", meta: "实盘可换 QQQM 0.15%", etfKey: "etf_qqq" },
      { code: "DBC", name: "DBC 大宗商品", color: "#ea580c", meta: "无K-1可换 PDBC 0.59%", etfKey: "etf_dbc" },
      { code: "GLD", name: "GLD 实物黄金", color: "#ca8a04", meta: "实盘可换 GLDM 0.10%", etfKey: "etf_gld" },
      { code: "TLT", name: "TLT 20+年美债", color: "#2563eb", meta: "ER 0.15% · 通缩避险", etfKey: "etf_tlt" },
      { code: "CASH", name: "SGOV 美元短债", color: "#cbd5e1", meta: "0-3M T-Bill 活期生息", etfKey: "etf_cash" },
    ],
    us_m: [
      { code: "QQQ", name: "QQQ 纳指100 (50%A)", color: "#dc2626", meta: "实盘可换 QQQM 0.15%", etfKey: "etf_qqq" },
      { code: "QLD", name: "QLD 纳指2x (≤25%)", color: "#7c3aed", meta: "50%L子仓 · 等效1.5x", etfKey: "etf_qld" },
      { code: "DBC", name: "DBC 大宗商品", color: "#ea580c", meta: "无K-1可换 PDBC 0.59%", etfKey: "etf_dbc" },
      { code: "GLD", name: "GLD 实物黄金", color: "#ca8a04", meta: "实盘可换 GLDM 0.10%", etfKey: "etf_gld" },
      { code: "TLT", name: "TLT 20+年美债", color: "#2563eb", meta: "ER 0.15% · 通缩避险", etfKey: "etf_tlt" },
      { code: "CASH", name: "SGOV 美元短债", color: "#cbd5e1", meta: "0-3M T-Bill 活期生息", etfKey: "etf_cash" },
    ],
    us_l: [
      { code: "QLD", name: "QLD 纳指2x (≤50%)", color: "#b91c1c", meta: "单切片硬顶50% · ER 0.95%", etfKey: "etf_qld" },
      { code: "DBC", name: "DBC 大宗商品", color: "#ea580c", meta: "无K-1可换 PDBC 0.59%", etfKey: "etf_dbc" },
      { code: "GLD", name: "GLD 实物黄金", color: "#ca8a04", meta: "实盘可换 GLDM 0.10%", etfKey: "etf_gld" },
      { code: "TLT", name: "TLT 20+年美债", color: "#2563eb", meta: "ER 0.15% · 通缩避险", etfKey: "etf_tlt" },
      { code: "CASH", name: "SGOV 美元短债", color: "#cbd5e1", meta: "0-3M T-Bill 活期生息", etfKey: "etf_cash" },
    ],
    us_s: [
      { code: "QQQ", name: "QQQ 纳指100", color: "#dc2626", meta: "实盘可换 QQQM 0.15%", etfKey: "etf_qqq" },
      { code: "DBC", name: "DBC 大宗商品", color: "#ea580c", meta: "无K-1可换 PDBC 0.59%", etfKey: "etf_dbc" },
      { code: "GLD", name: "GLD 实物黄金", color: "#ca8a04", meta: "实盘可换 GLDM 0.10%", etfKey: "etf_gld" },
      { code: "TLT", name: "TLT 20+年美债", color: "#2563eb", meta: "ER 0.15% · 通缩避险", etfKey: "etf_tlt" },
      { code: "CASH", name: "SGOV 美元短债", color: "#cbd5e1", meta: "0-3M T-Bill 活期生息", etfKey: "etf_cash" },
    ],
  };

  let activeHMode = "us_a";
  let metricMode = "equity";
  let first = 0;
  let end = last;
  let selected = last;
  const shown = new Set(series.filter(item => item.defaultOn).map(item => item.key));
  let layout;
  let holdingsLayout;
  let activeBuckets = [];

  const curHoldings = () => holdingsAll[activeHMode];
  const holdingValue = (code, idx) => {
    const h = curHoldings();
    return code === "CASH" ? h.cash[idx] : (h.value[code] ? h.value[code][idx] : 0);
  };

  function plotVal(key, idx) {
    const arr = values[key];
    if (metricMode === "return") return (arr[idx] / arr[first] - 1) * 100;
    return arr[idx];
  }

  function attrs(el, props) {
    for (const [k, v] of Object.entries(props)) el.setAttribute(k, v);
    return el;
  }

  function svg(tag, props, text) {
    const el = attrs(document.createElementNS("http://www.w3.org/2000/svg", tag), props);
    if (text !== undefined) el.textContent = text;
    return el;
  }

  function lowerBound(list, val) {
    let lo = 0, hi = list.length;
    while (lo < hi) {
      const mid = (lo + hi) >> 1;
      if (list[mid] < val) lo = mid + 1;
      else hi = mid;
    }
    return lo;
  }

  function nearestDay(t) {
    const r = clamp(lowerBound(times, t), first, end);
    const l = Math.max(first, r - 1);
    return t - times[l] < times[r] - t ? l : r;
  }

  function rangeStats(arr, s, e) {
    const startVal = arr[s], endVal = arr[e];
    const ret = (endVal / startVal - 1) * 100;
    const yrs = Math.max((times[e] - times[s]) / (365.25 * dayMs), 1 / 252);
    const cagr = yrs >= 0.5 ? ((Math.pow(endVal / startVal, 1 / yrs) - 1) * 100) : null;
    let peak = -Infinity, mdd = 0;
    for (let i = s; i <= e; i++) {
      if (arr[i] > peak) peak = arr[i];
      const dd = (arr[i] / peak - 1) * 100;
      if (dd < mdd) mdd = dd;
    }
    return { ret, cagr, mdd };
  }

  function syncEtfToggleLabel() {
    const etfKeys = series.filter(s => s.group === "etf").map(s => s.key);
    const allOn = etfKeys.every(k => shown.has(k));
    get("btn-toggle-etfs").textContent = allOn ? "隐藏全部 ETF 曲线" : "全部叠加 ETF 曲线";
    for (const item of series) item.btn.setAttribute("aria-pressed", shown.has(item.key));
  }

  function rebuildHoldingsDOM() {
    get("holdings-keys").innerHTML = "";
    get("holdings-areas").innerHTML = "";
    get("holdings-table").innerHTML = "";
    activeBuckets = MODE_BUCKETS[activeHMode].map(b => ({ ...b }));
    for (const b of activeBuckets) {
      const li = document.createElement("li");
      const sw = document.createElement("span");
      sw.className = "asset-swatch";
      sw.style.backgroundColor = b.color;
      sw.setAttribute("aria-hidden", "true");
      const label = document.createElement("span");
      label.textContent = b.code === "CASH" ? "SGOV现金" : b.code;
      b.readout = document.createElement("strong");
      li.append(sw, label, b.readout);
      get("holdings-keys").append(li);

      b.area = svg("path", { fill: b.color, "fill-opacity": 0.90 });
      get("holdings-areas").append(b.area);

      b.row = document.createElement("tr");
      b.nameCell = document.createElement("td");
      b.dayRetCell = document.createElement("td");
      b.spanRetCell = document.createElement("td");
      b.qtyCell = document.createElement("td");
      b.valCell = document.createElement("td");
      b.wCell = document.createElement("td");
      b.row.append(b.nameCell, b.dayRetCell, b.spanRetCell, b.qtyCell, b.valCell, b.wCell);
      get("holdings-table").append(b.row);
    }
  }

  function selectHoldings(dateStr) {
    const h = curHoldings();
    const account = h.equity[selected];
    const dateLabel = get("holdings-date");
    dateLabel.dateTime = dateStr;
    dateLabel.textContent = dateStr;

    for (const b of activeBuckets) {
      const val = holdingValue(b.code, selected);
      const w = account > 0 ? val / account : 0;
      b.readout.textContent = percent.format(w);
      b.row.style.opacity = (b.code !== "CASH" && val <= 0.5) ? "0.62" : "1";

      b.nameCell.textContent = b.name;
      const metaSpan = document.createElement("span");
      metaSpan.className = "holding-type";
      metaSpan.textContent = b.meta;
      b.nameCell.append(metaSpan);

      const arr = values[b.etfKey];
      const dRet = selected > 0 ? (arr[selected] / arr[selected - 1] - 1) * 100 : 0;
      const sRet = (arr[selected] / arr[first] - 1) * 100;
      b.dayRetCell.textContent = fmtSignedPct(dRet, 2);
      b.dayRetCell.className = signClass(dRet);
      b.spanRetCell.textContent = fmtSignedPct(sRet, 1);
      b.spanRetCell.className = signClass(sRet);

      if (b.code === "CASH") {
        b.qtyCell.textContent = "—";
      } else if (val <= 0.5) {
        b.qtyCell.textContent = "0 股";
      } else {
        b.qtyCell.textContent = quantities.format(h.units[b.code][selected]) + " 股";
      }
      b.valCell.textContent = usdDec.format(val);
      b.wCell.textContent = percent.format(w);
    }
    const x = holdingsLayout.x(times[selected]);
    attrs(get("holdings-cursor"), { x1: x, x2: x, y1: holdingsLayout.top, y2: holdingsLayout.bottom });
  }

  function selectDay(index, announce = false) {
    selected = clamp(index, first, end);
    const dateStr = dates[selected];
    const x = layout.x(times[selected]);
    get("selected-day").textContent = dateStr;
    get("selected-span").textContent = selected === first ? "（区间起点）" : `（自 ${dates[first]} 起）`;
    get("prev").disabled = selected === first;
    get("next").disabled = selected === end;
    attrs(get("cursor-line"), { x1: x, x2: x, y1: layout.top, y2: layout.bottom });

    for (const item of series) {
      const arr = values[item.key];
      const amount = arr[selected];
      const spanRatio = arr[selected] / arr[first] - 1;
      const spanPct = spanRatio * 100;
      const spanProfit = INIT_CAP * spanRatio;
      const visible = shown.has(item.key);

      if (metricMode === "return") {
        item.amount.textContent = fmtSignedPct(spanPct, 1);
        item.amount.className = "amount " + signClass(spanPct);
        item.retPill.textContent = fmtSignedUsd(spanProfit);
        item.retPill.className = "ret-pill " + signClass(spanProfit);
        item.pnlLine.textContent = `全程净值 ${usd.format(amount)} · 较起点盈亏 ${fmtSignedUsd(spanProfit)}`;
      } else {
        item.amount.textContent = usd.format(amount);
        item.amount.className = "amount";
        item.retPill.textContent = fmtSignedPct(spanPct, 1);
        item.retPill.className = "ret-pill " + signClass(spanPct);
        const totalPnl = amount - INIT_CAP;
        item.pnlLine.textContent = first === 0
          ? `累计盈利 ${fmtSignedUsd(totalPnl)}`
          : `区间$10万盈利 ${fmtSignedUsd(spanProfit)}`;
      }

      item.path.style.display = visible ? "" : "none";
      item.marker.style.display = visible ? "" : "none";
      attrs(item.marker, { cx: x, cy: visible ? layout.y(plotVal(item.key, selected)) : layout.bottom });
    }
    selectHoldings(dateStr);
  }

  function tickValues(low, high, logarithmic, pixels) {
    const count = Math.max(2, Math.floor(pixels / 44));
    const min = logarithmic ? Math.exp(low) : low;
    const max = logarithmic ? Math.exp(high) : high;
    if (logarithmic) {
      const candidates = [];
      let prev = -Infinity;
      for (let p = Math.floor(Math.log10(min)); p <= Math.ceil(Math.log10(max)); p++) {
        for (const m of [1, 1.5, 2, 3, 5, 7]) {
          const val = m * 10 ** p;
          const pos = pixels * (Math.log(val) - low) / (high - low);
          if (pos >= 2 && pos <= pixels - 2 && pos - prev >= 30) {
            candidates.push(val);
            prev = pos;
          }
        }
      }
      if (candidates.length >= 3) return candidates;
    }
    const gap = Math.max((max - min) / count, 1e-6);
    const mag = 10 ** Math.floor(Math.log10(gap));
    const step = ([1, 2, 2.5, 5, 10].find(m => m * mag >= gap) ?? 10) * mag;
    const ticks = [];
    for (let i = Math.ceil(min / step); i * step <= max; i++) ticks.push(i * step);
    return ticks;
  }

  function dateTicks(tStart, tEnd, width) {
    const span = tEnd - tStart;
    if (span > 3.5 * 365.25 * dayMs) {
      const targetYears = span / (365.25 * dayMs * Math.max(1, Math.ceil(width / 88)));
      const step = [1, 2, 3, 4, 5].find(y => y >= targetYears) ?? 5;
      const startYear = new Date(tStart).getUTCFullYear();
      const ticks = [];
      for (let yr = Math.ceil(startYear / step) * step; Date.UTC(yr, 0) <= tEnd; yr += step) {
        const t = Date.UTC(yr, 0);
        if (t >= tStart) ticks.push({ time: t, label: String(yr), anchor: "middle" });
      }
      return ticks;
    }
    const count = Math.min(end - first, Math.max(1, Math.floor(width / 88)));
    const ticks = [];
    for (let i = 0; i <= count; i++) {
      const idx = nearestDay(tStart + span * (count ? i / count : 0.5));
      const anchor = !count ? "middle" : i === 0 ? "start" : i === count ? "end" : "middle";
      ticks.push({ time: times[idx], label: dates[idx], anchor });
    }
    return ticks;
  }

  function drawHoldings(tStart, tEnd) {
    const width = holdingsChart.clientWidth;
    const height = holdingsChart.clientHeight;
    if (!width || !height) return;
    const { left, right, x, time } = layout;
    const top = 6, bottom = height - 25;
    const y = frac => bottom - frac * (bottom - top);
    holdingsLayout = { left, right, top, bottom, x, time };
    attrs(holdingsChart, { viewBox: `0 0 ${width} ${height}` });
    attrs(get("holdings-hit"), { x: left, y: top, width: right - left, height: bottom - top });

    const h = curHoldings();
    const edges = activeBuckets.map(() => []);
    const pts = [];
    const stride = Math.max(1, Math.floor((end - first) / Math.max(300, width)));
    for (let i = first; i <= end; i += stride) pts.push({ index: i, x: x(times[i]) });
    if (pts.length && pts[pts.length - 1].index !== end) pts.push({ index: end, x: x(times[end]) });
    if (first === end) pts.splice(0, 1, { index: first, x: left }, { index: first, x: right });

    const floor = pts.map(p => p.x.toFixed(1) + "," + bottom);
    for (const p of pts) {
      let tot = 0;
      const eq = h.equity[p.index] || 1;
      for (const [bi, b] of activeBuckets.entries()) {
        tot += holdingValue(b.code, p.index);
        const frac = bi === activeBuckets.length - 1 ? 1 : Math.min(1, tot / eq);
        edges[bi].push(p.x.toFixed(1) + "," + y(frac).toFixed(1));
      }
    }
    for (const [bi, b] of activeBuckets.entries()) {
      const lower = bi === 0 ? floor : edges[bi - 1];
      b.area.setAttribute("d", "M" + edges[bi].join("L") + "L" + [...lower].reverse().join("L") + "Z");
    }

    const grid = [];
    for (const v of [0, 0.25, 0.5, 0.75, 1]) {
      const row = y(v);
      grid.push(svg("line", { x1: left, x2: right, y1: row, y2: row, stroke: "#ffffff", "stroke-opacity": 0.55 }));
      grid.push(svg("text", { x: left - 8, y: Math.max(12, row + 4), "text-anchor": "end", class: "axis-label" }, Math.round(v * 100) + "%"));
    }
    for (const tk of dateTicks(tStart, tEnd, right - left)) {
      grid.push(svg("text", { x: x(tk.time), y: bottom + 18, "text-anchor": tk.anchor, class: "axis-label" }, tk.label));
    }
    get("holdings-axis").replaceChildren(...grid);
  }

  function renderAttribution() {
    const h = curHoldings();
    const modeNames = {
      us_a: "方案 US-A (零杠杆4选2)",
      us_m: "方案 US-M (折中50%A+50%L)",
      us_l: "方案 US-L (QLD 2x限仓)",
      us_s: "方案 US-S (稳健4选3)",
    };
    const modeName = modeNames[activeHMode];
    get("attrib-title").textContent = `📊 当前区间 · 策略内各 ETF 真实贡献收益（${modeName}）`;

    const eqStart = h.equity[first] || INIT_CAP;
    const eqEnd = h.equity[end] || eqStart;
    const scale = INIT_CAP / eqStart;
    const stratProfit = (eqEnd - eqStart) * scale;
    const stratRet = (eqEnd / eqStart - 1) * 100;
    const spanDays = Math.max(end - first, 1);

    get("attrib-summary").innerHTML =
      `${dates[first]} → ${dates[end]} · 区间起投 $100,000 策略总盈亏 <strong class="${signClass(stratProfit)}">${fmtSignedUsd(stratProfit)} (${fmtSignedPct(stratRet, 1)})</strong>`;

    const rows = [];
    let sumPnl = 0;
    for (const b of activeBuckets) {
      const arr = values[b.etfKey];
      let pnl = 0, heldDays = 0, heldGrowth = 1.0, wSum = 0;
      for (let i = first; i <= end; i++) {
        const eqI = h.equity[i] || 1;
        wSum += holdingValue(b.code, i) / eqI;
        if (i === first) continue;
        const prevVal = holdingValue(b.code, i - 1);
        const prevEq = h.equity[i - 1] || 1;
        const r = arr[i - 1] > 0 ? (arr[i] / arr[i - 1] - 1) : 0;
        pnl += prevVal * r * scale;
        if (prevVal / prevEq > 0.01) {
          heldDays++;
          heldGrowth *= (1 + r);
        }
      }
      sumPnl += pnl;
      rows.push({
        b,
        pnl,
        heldTwr: heldDays > 0 ? (heldGrowth - 1) * 100 : 0,
        bhTwr: arr[first] > 0 ? (arr[end] / arr[first] - 1) * 100 : 0,
        heldDays,
        heldPct: (heldDays / spanDays) * 100,
        avgW: (wSum / (end - first + 1)) * 100,
      });
    }

    const maxAbsPnl = Math.max(1, ...rows.map(r => Math.abs(r.pnl)));
    let html = "";
    for (const r of rows) {
      const sharePct = Math.abs(stratProfit) > 10 ? (r.pnl / Math.abs(stratProfit)) * 100 : 0;
      const barW = Math.min(100, (Math.abs(r.pnl) / maxAbsPnl) * 100).toFixed(1);
      const shareTxt = stratProfit > 10 ? `${(r.pnl / stratProfit * 100).toFixed(1)}%` : `${r.pnl >= 0 ? "+" : ""}${sharePct.toFixed(1)}%`;
      html += `<tr>
        <td><span class="asset-swatch" style="background:${r.b.color};vertical-align:-1px;margin-right:6px;"></span><strong>${r.b.name}</strong></td>
        <td class="${signClass(r.pnl)}" style="font-weight:700;">${fmtSignedUsd(r.pnl)}</td>
        <td>
          <span class="share-bar-wrap">
            <span>${shareTxt}</span>
            <span class="share-bar-track"><span class="share-bar-fill" style="width:${barW}%;background:${r.b.color};"></span></span>
          </span>
        </td>
        <td class="${signClass(r.heldTwr)}" style="font-weight:650;">${r.heldDays > 0 ? fmtSignedPct(r.heldTwr, 1) : "未持有"}</td>
        <td class="${signClass(r.bhTwr)}">${fmtSignedPct(r.bhTwr, 1)}</td>
        <td>${r.heldDays}天 (${r.heldPct.toFixed(0)}%) · 均仓 ${r.avgW.toFixed(1)}%</td>
      </tr>`;
    }
    html += `<tr class="total-row">
      <td>合计（${modeName}）</td>
      <td class="${signClass(sumPnl)}">${fmtSignedUsd(sumPnl)}</td>
      <td>100.0%</td>
      <td class="${signClass(stratRet)}">${fmtSignedPct(stratRet, 1)}</td>
      <td>—</td>
      <td>${end - first + 1} 交易日 · 100%</td>
    </tr>`;
    get("attrib-table").innerHTML = html;
  }

  function draw() {
    const width = chart.clientWidth;
    const height = chart.clientHeight;
    if (!width || !height) return;
    const left = width < 480 ? 58 : 68;
    const right = width - 18;
    const top = 24, bottom = height - 30;
    const isReturn = metricMode === "return";
    const logarithmic = !isReturn && scale.value === "log";
    get("scale-wrap").style.opacity = isReturn ? "0.42" : "1";
    scale.disabled = isReturn;
    const transform = logarithmic ? Math.log : v => v;

    let min = Infinity, max = -Infinity;
    for (const k of shown) {
      for (let i = first; i <= end; i++) {
        const pv = plotVal(k, i);
        if (pv < min) min = pv;
        if (pv > max) max = pv;
      }
    }
    if (isReturn) { min = Math.min(min, 0); max = Math.max(max, 0); }
    const lower = transform(min), upper = transform(max);
    const pad = Math.max((upper - lower) * 0.08, logarithmic ? 0.005 : (isReturn ? 2.0 : 1000));
    const low = lower - pad, high = upper + pad;
    const tStart = times[first] - (first === end ? dayMs : 0);
    const tEnd = times[end] + (first === end ? dayMs : 0);
    const tSpan = tEnd - tStart;
    const x = t => left + (t - tStart) * (right - left) / tSpan;
    const y = v => bottom - (transform(v) - low) * (bottom - top) / (high - low);
    const time = px => tStart + (px - left) * tSpan / (right - left);
    layout = { left, right, top, bottom, x, y, time };

    attrs(chart, { viewBox: `0 0 ${width} ${height}` });
    attrs(hitArea, { x: left, y: top, width: right - left, height: bottom - top });

    const grid = [svg("text", { x: left, y: 14, class: "axis-label" }, isReturn ? "区间收益率 (%)" : "$ 万 (USD)")];
    for (const v of tickValues(low, high, logarithmic, bottom - top)) {
      const row = y(v);
      const isZero = isReturn && Math.abs(v) < 1e-6;
      grid.push(svg("line", { x1: left, x2: right, y1: row, y2: row, class: isZero ? "zero-line" : "grid" }));
      const lbl = isReturn ? `${v >= 0 ? "+" : ""}${Math.round(v)}%` : `$${axisNumber.format(v / 1e4)}万`;
      grid.push(svg("text", { x: left - 8, y: row + 4, "text-anchor": "end", class: "axis-label" }, lbl));
    }
    for (const tk of dateTicks(tStart, tEnd, right - left)) {
      const col = x(tk.time);
      grid.push(svg("line", { x1: col, x2: col, y1: top, y2: bottom, class: "grid" }));
      grid.push(svg("text", { x: col, y: bottom + 20, "text-anchor": tk.anchor, class: "axis-label" }, tk.label));
    }
    get("grid").replaceChildren(...grid);

    const stride = Math.max(1, Math.floor((end - first) / Math.max(450, width)));
    for (const item of series) {
      const st = rangeStats(values[item.key], first, end);
      const cagrTxt = st.cagr !== null ? ` · 年化 ${fmtSignedPct(st.cagr, 1)}` : "";
      item.subStat.textContent = `全段 ${fmtSignedPct(st.ret, 1)}${cagrTxt} · 回撤 ${st.mdd.toFixed(1)}%`;
      if (!shown.has(item.key)) continue;
      const pts = [];
      for (let i = first; i <= end; i += stride) pts.push(`${x(times[i]).toFixed(1)},${y(plotVal(item.key, i)).toFixed(1)}`);
      if ((end - first) % stride !== 0) pts.push(`${x(times[end]).toFixed(1)},${y(plotVal(item.key, end)).toFixed(1)}`);
      item.path.setAttribute("d", `M${pts.join("L")}`);
    }
    drawHoldings(tStart, tEnd);
    renderAttribution();
    selectDay(selected);
  }

  function setRange(start, stop, preset) {
    first = start; end = stop; selected = end;
    startInput.value = dates[first];
    endInput.value = dates[end];
    for (const btn of presets) btn.setAttribute("aria-pressed", btn.dataset.range === preset);
    get("range-error").textContent = "";
    get("window-label").textContent = `${dates[first]} 至 ${dates[end]} · ${(end - first + 1).toLocaleString("en-US")} 个美股交易日`;
    draw();
  }

  function useDates(start, stop, preset) {
    const from = lowerBound(dates, start);
    const stopIdx = lowerBound(dates, stop);
    const through = dates[stopIdx] === stop ? stopIdx : stopIdx - 1;
    if (from > through) {
      get("range-error").textContent = start > stop ? "结束日期必须不早于开始日期。" : "这个日期范围内没有交易日。";
      return;
    }
    setRange(from, through, preset);
  }

  for (const item of series) {
    const stroke = { stroke: item.color, "stroke-width": item.width, "stroke-dasharray": item.dash };
    item.path = svg("path", { class: "trace", ...stroke });
    item.marker = svg("circle", { r: 4, fill: item.color, stroke: "#ffffff", "stroke-width": 1.4 });

    const btn = document.createElement("button");
    btn.type = "button";
    btn.setAttribute("aria-pressed", shown.has(item.key));
    btn.style.setProperty("--series", item.color);
    item.btn = btn;

    const key = document.createElement("span");
    key.className = "key";
    const sw = svg("svg", { class: "swatch", viewBox: "0 0 22 8", "aria-hidden": "true" });
    sw.append(svg("line", { x1: 0, x2: 22, y1: 4, y2: 4, ...stroke }));
    key.append(sw, item.name);

    const amountRow = document.createElement("span");
    amountRow.className = "amount-row";
    item.amount = document.createElement("span");
    item.amount.className = "amount";
    item.retPill = document.createElement("span");
    item.retPill.className = "ret-pill";
    amountRow.append(item.amount, item.retPill);

    item.pnlLine = document.createElement("span");
    item.pnlLine.className = "pnl-line";
    item.subStat = document.createElement("span");
    item.subStat.className = "sub-stat";

    btn.append(key, amountRow, item.pnlLine, item.subStat);
    btn.addEventListener("click", () => {
      if (shown.has(item.key) && shown.size === 1) return;
      if (shown.has(item.key)) shown.delete(item.key);
      else shown.add(item.key);
      syncEtfToggleLabel();
      draw();
      selectDay(selected, true);
    });
    get(item.group === "strat" ? "series-strat" : "series-etf").append(btn);
    get("crosshair").append(item.marker);
  }
  get("traces").append(...[...series].reverse().map(item => item.path));

  get("btn-toggle-etfs").addEventListener("click", () => {
    const etfKeys = series.filter(s => s.group === "etf").map(s => s.key);
    const allOn = etfKeys.every(k => shown.has(k));
    if (allOn) { etfKeys.forEach(k => shown.delete(k)); if (shown.size === 0) shown.add("us_a"); }
    else { etfKeys.forEach(k => shown.add(k)); }
    syncEtfToggleLabel();
    draw();
  });
  get("btn-only-etfs").addEventListener("click", () => {
    shown.clear();
    shown.add("us_a");
    series.filter(s => s.group === "etf").forEach(s => shown.add(s.key));
    syncEtfToggleLabel();
    draw();
  });

  for (const btn of metricButtons) {
    btn.addEventListener("click", () => {
      metricMode = btn.dataset.metric;
      for (const b of metricButtons) b.setAttribute("aria-pressed", b.dataset.metric === metricMode);
      draw();
    });
  }

  for (const inp of [startInput, endInput]) { inp.min = dates[0]; inp.max = dates[last]; }

  for (const btn of presets) {
    btn.addEventListener("click", () => {
      const r = btn.dataset.range;
      if (r === "all") setRange(0, last, r);
      else if (r === "gfc2008") useDates("2007-10-01", "2009-12-31", r);
      else if (r === "covid2020") useDates("2020-01-02", "2020-12-31", r);
      else if (r === "bear2022") useDates("2021-12-31", "2023-12-29", r);
      else {
        const dt = new Date(times[last]);
        dt.setUTCFullYear(dt.getUTCFullYear() - Number(r));
        useDates(dt.toISOString().slice(0, 10), dates[last], r);
      }
    });
  }

  for (const btn of modeButtons) {
    btn.addEventListener("click", () => {
      activeHMode = btn.dataset.hmode;
      for (const b of modeButtons) b.setAttribute("aria-pressed", b.dataset.hmode === activeHMode);
      const titles = {
        us_a: "方案 US-A 收盘持仓（零杠杆 4选2 主推）",
        us_m: "方案 US-M 收盘持仓（折中均衡 50%A + 50%L）",
        us_l: "方案 US-L 收盘持仓（QLD 2x限仓 4选2）",
        us_s: "方案 US-S 收盘持仓（低波稳健 4选3）",
      };
      get("holdings-heading").textContent = titles[activeHMode];
      rebuildHoldingsDOM();
      draw();
    });
  }

  get("range-form").addEventListener("submit", e => { e.preventDefault(); useDates(startInput.value, endInput.value, "custom"); });
  scale.addEventListener("change", draw);
  get("prev").addEventListener("click", () => selectDay(selected - 1, true));
  get("next").addEventListener("click", () => selectDay(selected + 1, true));

  function navigateDay(e) {
    const idx = { ArrowLeft: selected - 1, ArrowRight: selected + 1, Home: first, End: end }[e.key];
    if (idx === undefined) return;
    e.preventDefault();
    selectDay(idx, true);
  }

  function bindChartNavigation(el, surface, selection, getLayout) {
    let dragX = null;
    const pointerX = e => clamp(e.clientX - el.getBoundingClientRect().left, getLayout().left, getLayout().right);
    const clearBrush = () => { dragX = null; selection.setAttribute("visibility", "hidden"); };
    el.addEventListener("keydown", navigateDay);
    surface.addEventListener("pointerdown", e => {
      if (e.pointerType !== "mouse" || e.button !== 0) return;
      dragX = pointerX(e);
      surface.setPointerCapture(e.pointerId);
    });
    surface.addEventListener("pointermove", e => {
      if (e.pointerType === "touch") return;
      const plot = getLayout(), x = pointerX(e);
      if (dragX !== null) {
        attrs(selection, { x: Math.min(dragX, x), y: plot.top, width: Math.abs(x - dragX), height: plot.bottom - plot.top, visibility: "visible" });
      } else {
        selectDay(nearestDay(plot.time(x)));
      }
    });
    surface.addEventListener("pointerup", e => {
      if (e.pointerType === "mouse" && e.button !== 0) return;
      const plot = getLayout(), x = pointerX(e), idx = nearestDay(plot.time(x)), origin = dragX;
      clearBrush();
      if (origin !== null && Math.abs(x - origin) > 12) {
        const other = nearestDay(plot.time(origin));
        if (other !== idx) { setRange(Math.min(idx, other), Math.max(idx, other), "custom"); return; }
      }
      selectDay(idx, true);
    });
    surface.addEventListener("pointercancel", clearBrush);
    surface.addEventListener("lostpointercapture", clearBrush);
  }

  rebuildHoldingsDOM();
  syncEtfToggleLabel();
  bindChartNavigation(chart, hitArea, brush, () => layout);
  bindChartNavigation(holdingsChart, get("holdings-hit"), get("holdings-brush"), () => holdingsLayout);
  new ResizeObserver(draw).observe(chart);
  window.addEventListener("themechange", draw);
  setRange(0, last, "all");
</script>
</body>
</html>
"""


def build_interactive_html(output_path: Path = OUT_HTML) -> Path:
    df = fetch_all_us_data(use_cache=True)
    cash = df["CASH"]
    pool_a = ["QQQ", "DBC", "GLD", "TLT"]
    pool_l = ["QLD", "DBC", "GLD", "TLT"]
    pool_m = ["QQQ", "QLD", "DBC", "GLD", "TLT"]

    cfg_a = StrategyConfig("US-A", pool_a, top_k=2, abs_filter_mode="cash", no_trade_band=0.05, slippage_bps=2.0, initial_capital=100_000.0)
    cfg_l = StrategyConfig("US-L", pool_l, top_k=2, asset_caps={"QLD": 0.50}, abs_filter_mode="cash", no_trade_band=0.05, slippage_bps=2.0, initial_capital=100_000.0)
    cfg_m = StrategyConfig("US-M", pool_m, top_k=2, abs_filter_mode="cash", no_trade_band=0.05, slippage_bps=2.0, initial_capital=100_000.0, blend_sub_configs=[cfg_a, cfg_l])
    cfg_s = StrategyConfig("US-S", pool_a, top_k=3, abs_filter_mode="cash", no_trade_band=0.05, slippage_bps=2.0, initial_capital=100_000.0)

    res_a = run_backtest(df, cash, cfg_a, start_date=START_COMMON)
    res_m = run_backtest(df, cash, cfg_m, start_date=START_COMMON)
    res_l = run_backtest(df, cash, cfg_l, start_date=START_COMMON)
    res_s = run_backtest(df, cash, cfg_s, start_date=START_COMMON)
    dates = res_a.nav.index

    equity_payload = {
        "dates": [d.strftime("%Y-%m-%d") for d in dates],
        "values": {
            "us_a": [float(x) for x in res_a.nav.reindex(dates).round(1).values],
            "us_m": [float(x) for x in res_m.nav.reindex(dates).round(1).values],
            "us_l": [float(x) for x in res_l.nav.reindex(dates).round(1).values],
            "us_s": [float(x) for x in res_s.nav.reindex(dates).round(1).values],
            "bm_spy": [float(x) for x in run_buy_and_hold(df["SPY"], START_COMMON).reindex(dates).round(1).values],
            "etf_qqq": [float(x) for x in run_buy_and_hold(df["QQQ"], START_COMMON).reindex(dates).round(1).values],
            "etf_qld": [float(x) for x in run_buy_and_hold(df["QLD"], START_COMMON).reindex(dates).round(1).values],
            "etf_dbc": [float(x) for x in run_buy_and_hold(df["DBC"], START_COMMON).reindex(dates).round(1).values],
            "etf_gld": [float(x) for x in run_buy_and_hold(df["GLD"], START_COMMON).reindex(dates).round(1).values],
            "etf_tlt": [float(x) for x in run_buy_and_hold(df["TLT"], START_COMMON).reindex(dates).round(1).values],
            "etf_cash": [float(x) for x in run_buy_and_hold(cash, START_COMMON).reindex(dates).round(1).values],
        },
    }

    holdings_payload = {
        "us_a": extract_holdings_payload(res_a, df, pool_a, dates),
        "us_m": extract_holdings_payload(res_m, df, pool_m, dates),
        "us_l": extract_holdings_payload(res_l, df, pool_l, dates),
        "us_s": extract_holdings_payload(res_s, df, pool_a, dates),
    }

    html = (
        HTML_TEMPLATE.replace("__START_DATE__", dates[0].strftime("%Y-%m-%d"))
        .replace("__END_DATE__", dates[-1].strftime("%Y-%m-%d"))
        .replace("__DAY_COUNT__", f"{len(dates):,}")
        .replace("__EQUITY_JSON__", json.dumps(equity_payload, separators=(",", ":")))
        .replace("__HOLDINGS_JSON__", json.dumps(holdings_payload, separators=(",", ":")))
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html, encoding="utf-8")
    print(f"[OK] Generated US interactive HTML: {output_path} ({len(dates)} NYSE days, {output_path.stat().st_size / 1024:.1f} KB)")
    return output_path


if __name__ == "__main__":
    build_interactive_html(OUT_HTML)
