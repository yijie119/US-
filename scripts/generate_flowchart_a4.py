#!/usr/bin/env python3
"""
Generate publication-grade A4 high-resolution logic & execution flowchart PNG
for Scheme US-A (US ETF 4+1 All-Weather Dual-Slice Dual Momentum) at 1654 x 2339 px (200 DPI A4 portrait).

Renders crisp HTML/CSS/SVG via headless Google Chrome with Noto Sans CJK SC typography.
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_PNG = ROOT / "docs" / "scheme_us_logic_flowchart_a4.png"

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  html, body {
    width: 827px;
    height: 1170px;
    overflow: hidden;
    background: #f8fafc;
    font-family: "Noto Sans CJK SC", "Microsoft YaHei", "PingFang SC", -apple-system, sans-serif;
    color: #0f172a;
    -webkit-font-smoothing: antialiased;
  }
  .page {
    width: 827px;
    height: 1170px;
    padding: 11px 16px 10px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    background: #f8fafc;
  }

  /* HEADER BANNER */
  .banner {
    background: linear-gradient(135deg, #0b1220 0%, #113b3a 55%, #047857 100%);
    color: #fff;
    border-radius: 10px;
    padding: 10px 14px 9px;
    box-shadow: 0 4px 12px rgba(11,18,32,0.16);
  }
  .banner-top {
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    margin-bottom: 7px;
  }
  .banner h1 {
    font-size: 20px;
    font-weight: 900;
    letter-spacing: 0.4px;
    line-height: 1.2;
  }
  .banner .sub {
    font-size: 9px;
    color: #d1fae5;
    margin-top: 2.5px;
  }
  .banner-badge {
    background: rgba(255,255,255,0.12);
    border: 1px solid rgba(255,255,255,0.24);
    border-radius: 7px;
    padding: 4px 9px;
    text-align: right;
    font-size: 8.5px;
    line-height: 1.35;
    flex-shrink: 0;
  }
  .banner-badge strong { font-size: 9.2px; color: #fff; display: block; }
  .banner-chips {
    display: grid;
    grid-template-columns: 1.22fr 1.28fr 1.10fr 1.04fr;
    gap: 5px;
  }
  .bchip {
    background: rgba(255,255,255,0.11);
    border: 1px solid rgba(255,255,255,0.18);
    border-radius: 6px;
    padding: 3px 6px;
    font-size: 7.65px;
    color: #ecfdf5;
    white-space: nowrap;
  }
  .bchip b { color: #fde68a; }

  /* SECTION HEADERS */
  .sec-hd {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 5px;
  }
  .sec-hd-l {
    display: flex;
    align-items: center;
    gap: 6px;
  }
  .sec-num {
    width: 17px;
    height: 17px;
    border-radius: 50%;
    background: #047857;
    color: #fff;
    font-size: 10px;
    font-weight: 900;
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
  }
  .sec-num.red { background: #dc2626; }
  .sec-num.purple { background: #6d28d9; }
  .sec-title { font-size: 11.8px; font-weight: 900; color: #0f172a; }
  .sec-note { font-size: 8px; color: #64748b; }

  /* SECTION 1: 4 STEP CARDS */
  .step-grid {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 7px;
  }
  .scard {
    background: #fff;
    border-radius: 8px;
    padding: 7px 8px;
    border: 1px solid #cbd5e1;
    border-top-width: 3px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
  }
  .scard.blue { border-top-color: #2563eb; background: #f8fbff; }
  .scard.green { border-top-color: #059669; background: #f5fdf9; }
  .scard.amber { border-top-color: #d97706; background: #fffcf3; }
  .scard.purple { border-top-color: #7c3aed; background: #faf7ff; }
  .stag {
    display: inline-block;
    font-size: 7.4px;
    font-weight: 800;
    color: #fff;
    padding: 1.5px 5px;
    border-radius: 4px;
    margin-right: 4px;
  }
  .scard.blue .stag { background: #2563eb; }
  .scard.green .stag { background: #059669; }
  .scard.amber .stag { background: #d97706; }
  .scard.purple .stag { background: #7c3aed; }
  .stitle { font-size: 9.1px; font-weight: 800; color: #0f172a; }
  .sbody { font-size: 7.65px; color: #334155; line-height: 1.42; margin-top: 4px; }
  .sbody b { color: #0f172a; }
  .sprune {
    margin-top: 5px;
    padding-top: 4px;
    border-top: 1px dashed #cbd5e1;
    font-size: 7.25px;
    color: #b91c1c;
    line-height: 1.35;
  }

  /* SECTION 2: MAIN FLOWCHART + DARK SIDEBAR */
  .s2-wrap {
    display: grid;
    grid-template-columns: 1fr 244px;
    gap: 8px;
    align-items: stretch;
  }
  .flow-col {
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    gap: 0;
  }
  .arrow-down {
    height: 9px;
    display: flex;
    justify-content: center;
    align-items: center;
  }
  .fbox {
    background: #fff;
    border: 1.2px solid #cbd5e1;
    border-radius: 8px;
    padding: 5.5px 8.5px;
  }
  .fbox.navy { border-color: #94a3b8; background: #f8fafc; }
  .fbox.blue { border-color: #93c5fd; background: #f0f7ff; }
  .fbox.teal { border-color: #5eead4; background: #f0fdfa; }
  .fbox.amber { border-color: #fcd34d; background: #fffbeb; }
  .fbox.purple { border-color: #c4b5fd; background: #f5f3ff; }

  .fbox-hd {
    display: flex;
    align-items: center;
    gap: 6px;
    margin-bottom: 4px;
  }
  .fpill {
    background: #0f172a;
    color: #fff;
    font-size: 7.8px;
    font-weight: 800;
    padding: 1.5px 6px;
    border-radius: 4px;
    flex-shrink: 0;
  }
  .fpill.blue { background: #1d4ed8; }
  .fpill.teal { background: #0f766e; }
  .fpill.amber { background: #b45309; }
  .fpill.purple { background: #6d28d9; }
  .fsub { font-size: 7.85px; color: #334155; font-weight: 600; }
  .fsub b { color: #0f172a; }

  .asset-chips {
    display: flex;
    gap: 4px;
    flex-wrap: nowrap;
  }
  .achip {
    flex: 1;
    font-size: 7.25px;
    font-weight: 700;
    padding: 2.5px 3px;
    border-radius: 4px;
    text-align: center;
    border: 1px solid #cbd5e1;
    background: #fff;
    color: #1e293b;
    white-space: nowrap;
  }
  .achip.c1 { border-color: #93c5fd; background: #eff6ff; color: #1e40af; }
  .achip.c2 { border-color: #6ee7b7; background: #ecfdf5; color: #065f46; }
  .achip.c3 { border-color: #fcd34d; background: #fffbeb; color: #92400e; }
  .achip.c4 { border-color: #67e8f9; background: #ecfeff; color: #155e75; }

  .formula-row {
    display: grid;
    grid-template-columns: 1.1fr 1.05fr 1fr;
    gap: 5px;
  }
  .fcard {
    background: #fff;
    border: 1px solid #bfdbfe;
    border-radius: 5px;
    padding: 4px 6px;
    font-size: 7.35px;
    line-height: 1.35;
  }
  .fcard strong { color: #1e3a8a; display: block; font-size: 7.75px; }
  .fcard.hi { background: #eff6ff; border-color: #3b82f6; }

  /* Step 3 branching */
  .s3-grid {
    display: grid;
    grid-template-columns: 102px 68px 1fr;
    gap: 6px;
    align-items: center;
  }
  .rank-box {
    background: #fff;
    border: 1px solid #99f6e4;
    border-radius: 6px;
    padding: 5px 6px;
    font-size: 7.35px;
    line-height: 1.38;
  }
  .rank-box strong { color: #0f766e; display: block; margin-bottom: 2px; font-size: 7.75px; }
  .diamond-wrap {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    text-align: center;
  }
  .diamond {
    width: 65px;
    height: 49px;
    background: #fef3c7;
    border: 1.5px solid #d97706;
    clip-path: polygon(50% 0%, 100% 50%, 50% 100%, 0% 50%);
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 6.8px;
    font-weight: 800;
    color: #92400e;
    line-height: 1.15;
    padding: 5px;
  }
  .branches {
    display: flex;
    flex-direction: column;
    gap: 3.5px;
  }
  .br {
    border-radius: 5px;
    padding: 3.5px 6px;
    font-size: 7.35px;
    display: flex;
    align-items: center;
    gap: 5px;
    border: 1px solid;
  }
  .br.g { background: #ecfdf5; border-color: #34d399; color: #065f46; }
  .br.y { background: #fffbeb; border-color: #fbbf24; color: #92400e; }
  .br.r { background: #fef2f2; border-color: #f87171; color: #991b1b; }
  .br-tag {
    font-weight: 900;
    padding: 1px 4px;
    border-radius: 3px;
    color: #fff;
    font-size: 7px;
    flex-shrink: 0;
  }
  .br.g .br-tag { background: #059669; }
  .br.y .br-tag { background: #d97706; }
  .br.r .br-tag { background: #dc2626; }

  /* Step 4 dual slice */
  .dual-row {
    display: grid;
    grid-template-columns: 1fr 14px 1fr 14px 1.15fr;
    align-items: center;
    gap: 3px;
  }
  .dcard {
    background: #fff;
    border: 1px solid #fcd34d;
    border-radius: 5px;
    padding: 4px 6px;
    font-size: 7.35px;
    line-height: 1.35;
  }
  .dcard strong { color: #92400e; font-size: 7.75px; display: block; }
  .dcard.res { background: #fef3c7; border-color: #d97706; }
  .dop { text-align: center; font-weight: 900; font-size: 11px; color: #b45309; }

  /* Step 5 gateway */
  .s5-grid {
    display: grid;
    grid-template-columns: 118px 1fr;
    gap: 7px;
    align-items: center;
  }
  .gate-l {
    display: flex;
    flex-direction: column;
    gap: 4px;
  }
  .gate-q {
    background: #ede9fe;
    border: 1.3px solid #7c3aed;
    border-radius: 6px;
    padding: 5px 6px;
    text-align: center;
    font-size: 7.35px;
    font-weight: 800;
    color: #4c1d95;
    line-height: 1.3;
  }
  .gate-no {
    background: #f1f5f9;
    border: 1px dashed #94a3b8;
    border-radius: 5px;
    padding: 3.5px 5px;
    text-align: center;
    font-size: 7.05px;
    color: #475569;
  }
  .rules-r {
    display: flex;
    flex-direction: column;
    gap: 3.5px;
  }
  .rline {
    background: #fff;
    border: 1px solid #ddd6fe;
    border-radius: 5px;
    padding: 3.2px 6px;
    font-size: 7.3px;
    color: #1e293b;
    display: flex;
    align-items: center;
    gap: 5px;
  }
  .rbadge {
    font-size: 6.95px;
    font-weight: 800;
    color: #fff;
    padding: 1px 4.5px;
    border-radius: 3px;
    flex-shrink: 0;
  }
  .rbadge.r1 { background: #dc2626; }
  .rbadge.r2 { background: #2563eb; }
  .rbadge.r3 { background: #059669; }

  /* Step 6 execution engine */
  .s6-body {
    font-size: 7.45px;
    color: #1e293b;
    line-height: 1.45;
  }
  .s6-body b { color: #0f172a; }

  /* RIGHT DARK SIDEBAR: WORKED EXAMPLE */
  .example-panel {
    background: linear-gradient(180deg, #0b1220 0%, #113b3a 100%);
    color: #e2e8f0;
    border-radius: 9px;
    padding: 9px 10px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    box-shadow: 0 4px 12px rgba(11,18,32,0.18);
  }
  .ex-pill {
    display: inline-block;
    background: #059669;
    color: #fff;
    font-size: 7.4px;
    font-weight: 800;
    padding: 2px 7px;
    border-radius: 99px;
    margin-bottom: 4px;
  }
  .ex-title { font-size: 11px; font-weight: 900; color: #fff; }
  .ex-sub { font-size: 7.35px; color: #a7f3d0; margin-top: 2px; margin-bottom: 6px; }
  .ex-card {
    background: rgba(255,255,255,0.06);
    border: 1px solid rgba(148,163,184,0.22);
    border-radius: 6px;
    padding: 6px 7px;
    margin-bottom: 5.5px;
  }
  .ex-card:last-child { margin-bottom: 0; }
  .ex-card.green { background: rgba(16,185,129,0.14); border-color: rgba(52,211,153,0.48); }
  .ex-chd { font-size: 7.9px; font-weight: 800; color: #fde68a; margin-bottom: 4px; }
  .ex-card.green .ex-chd { color: #6ee7b7; }
  .ex-tbl {
    width: 100%;
    border-collapse: collapse;
    font-size: 7.1px;
    font-variant-numeric: tabular-nums;
  }
  .ex-tbl th {
    color: #94a3b8;
    font-weight: 600;
    text-align: right;
    padding-bottom: 2px;
    border-bottom: 1px solid rgba(148,163,184,0.2);
  }
  .ex-tbl th:first-child, .ex-tbl td:first-child { text-align: left; }
  .ex-tbl td { padding: 2px 0; text-align: right; color: #f1f5f9; }
  .ex-tbl .ok { color: #34d399; font-weight: 800; }
  .ex-tbl .no { color: #f87171; font-weight: 800; }
  .ex-res {
    margin-top: 4px;
    padding-top: 3.5px;
    border-top: 1px dashed rgba(148,163,184,0.25);
    font-size: 7.3px;
    color: #fde68a;
    font-weight: 700;
  }
  .ex-list {
    font-size: 7.35px;
    line-height: 1.48;
    font-variant-numeric: tabular-nums;
  }
  .ex-list b { color: #fff; }
  .ex-next {
    margin-top: 4px;
    padding-top: 4px;
    border-top: 1px solid rgba(52,211,153,0.3);
    font-size: 7.25px;
    color: #a7f3d0;
    font-weight: 700;
  }

  /* SECTION 3: 5-STEP WORKFLOW + 3-TIER PRIVACY */
  .wf-grid {
    display: grid;
    grid-template-columns: repeat(5, 1fr);
    gap: 6px;
    margin-bottom: 6px;
  }
  .wfcard {
    background: #fff;
    border: 1px solid #cbd5e1;
    border-radius: 7px;
    padding: 6px 7px;
    font-size: 7.35px;
    line-height: 1.38;
  }
  .wf-time {
    display: inline-block;
    font-size: 7.1px;
    font-weight: 800;
    color: #fff;
    padding: 1px 5px;
    border-radius: 3px;
    margin-bottom: 3px;
  }
  .wfcard.t1 { border-top: 2.5px solid #047857; } .wfcard.t1 .wf-time { background: #047857; }
  .wfcard.t2 { border-top: 2.5px solid #2563eb; } .wfcard.t2 .wf-time { background: #2563eb; }
  .wfcard.t3 { border-top: 2.5px solid #dc2626; } .wfcard.t3 .wf-time { background: #dc2626; }
  .wfcard.t4 { border-top: 2.5px solid #0891b2; } .wfcard.t4 .wf-time { background: #0891b2; }
  .wfcard.t5 { border-top: 2.5px solid #d97706; } .wfcard.t5 .wf-time { background: #d97706; }
  .wfcard strong { display: block; font-size: 8.2px; color: #0f172a; margin-bottom: 2px; }

  .arch-box {
    background: #fff;
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    padding: 6px 9px;
  }
  .arch-hd { font-size: 8.4px; font-weight: 800; color: #0f172a; margin-bottom: 4.5px; }
  .arch-grid {
    display: grid;
    grid-template-columns: 1fr 48px 1fr 48px 1fr;
    align-items: center;
    gap: 4px;
  }
  .azone {
    border-radius: 6px;
    padding: 5px 7px;
    font-size: 7.15px;
    line-height: 1.4;
    border: 1px solid;
  }
  .azone.z1 { background: #ecfdf5; border-color: #6ee7b7; }
  .azone.z2 { background: #eff6ff; border-color: #93c5fd; }
  .azone.z3 { background: #fffbeb; border-color: #fcd34d; }
  .azone strong { display: block; font-size: 7.75px; margin-bottom: 2px; }
  .azone.z1 strong { color: #047857; }
  .azone.z2 strong { color: #1d4ed8; }
  .azone.z3 strong { color: #b45309; }
  .aarrow {
    text-align: center;
    font-size: 7px;
    font-weight: 800;
    color: #475569;
    line-height: 1.2;
  }
  .aarrow span { display: block; font-size: 11px; color: #047857; }

  /* SECTION 4: 4 IRON RULES + EXPECTATION ANCHORS */
  .s4-grid {
    display: grid;
    grid-template-columns: 1.26fr 1fr;
    gap: 8px;
  }
  .red-card {
    background: #fff8f8;
    border: 1.2px solid #fca5a5;
    border-radius: 8px;
    padding: 7px 9px;
  }
  .red-card h4 { font-size: 9px; font-weight: 900; color: #b91c1c; margin-bottom: 5px; }
  .rrow {
    display: flex;
    align-items: flex-start;
    gap: 6px;
    font-size: 7.4px;
    line-height: 1.38;
    margin-bottom: 4px;
    color: #334155;
  }
  .rrow:last-child { margin-bottom: 0; }
  .rpill {
    background: #dc2626;
    color: #fff;
    font-size: 6.9px;
    font-weight: 800;
    padding: 1px 5px;
    border-radius: 3px;
    flex-shrink: 0;
    margin-top: 1px;
  }
  .rrow b { color: #0f172a; }

  .metric-card {
    background: #f5fdf9;
    border: 1.2px solid #6ee7b7;
    border-radius: 8px;
    padding: 7px 9px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
  }
  .metric-card h4 { font-size: 9px; font-weight: 900; color: #065f46; margin-bottom: 4px; }
  .mrow {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 4px 0;
    border-bottom: 1px dashed #cbd5e1;
    font-size: 7.55px;
  }
  .mrow:last-child { border-bottom: none; padding-bottom: 0; }
  .mrow .ml b { display: block; color: #0f172a; font-size: 7.95px; }
  .mrow .ml span { font-size: 6.95px; color: #64748b; }
  .mrow .mv { font-size: 10.3px; font-weight: 900; font-variant-numeric: tabular-nums; text-align: right; }
  .mv.blue { color: #1d4ed8; }
  .mv.green { color: #059669; }
  .mv.red { color: #dc2626; }
  .mv.purple { color: #6d28d9; }

  /* FOOTER */
  .footer {
    border-top: 1px solid #cbd5e1;
    padding-top: 4px;
    display: flex;
    justify-content: space-between;
    font-size: 7px;
    color: #64748b;
  }
</style>
</head>
<body>
<div class="page">

  <!-- TOP BANNER -->
  <div class="banner">
    <div class="banner-top">
      <div>
        <h1>方案 US-A · 美股全天候双动量逻辑与券商实盘操作全流程图</h1>
        <div class="sub">从「NYSE 复权收盘价」到「09:45–11:00 ET 先卖后买限价下单 &amp; 三端云同步」的完整决策链条 · Ver 1.0 严格零未来数据封版</div>
      </div>
      <div class="banner-badge">
        <strong>美股架构速查 · A4</strong>
        2026-12-01 封版定稿
      </div>
    </div>
    <div class="banner-chips">
      <div class="bchip"><b>四象限标的:</b> QQQM + PDBC + GLDM + TLT</div>
      <div class="bchip"><b>核心信号:</b> Score = M/max(RV60,5%) + M&gt;TBill</div>
      <div class="bchip"><b>调仓节奏:</b> 双切片错峰 (第 1 &amp; 第 11 美股交易日)</div>
      <div class="bchip"><b>美元底仓:</b> SGOV 0-3M美债 (0.09%费率生息)</div>
    </div>
  </div>

  <!-- SECTION 1 -->
  <div>
    <div class="sec-hd">
      <div class="sec-hd-l"><div class="sec-num">1</div><div class="sec-title">逻辑是怎么形成的？—— 28 组池横评 + 6 轮 19.4 年红队剪枝，只留 4 块硬核积木</div></div>
      <div class="sec-note">100% 真实上市 ETF 穿透 2008 / 2020 / 2022 周期 · Walk-Forward 盲测通过</div>
    </div>
    <div class="step-grid">
      <div class="scard blue">
        <div>
          <div><span class="stag">STEP A</span><span class="stitle">确立 4+1 宏观四象限池</span></div>
          <div class="sbody">
            <b>保留：</b>科技增长(QQQ/QQQM) + 抗通胀商品(DBC/PDBC) + 黄金避险(GLD/GLDM) + 衰退长债(TLT) + 短债现金(SGOV)。<br/>
            实盘映射 PDBC 彻底规避美股商品 K-1 复杂税表，总费率低至 0.10%~0.59%。
          </div>
        </div>
        <div class="sprune">剪枝淘汰：纯股票池(2022双杀痛)、高相关叠加(SPY+QQQ)、REITs(VNQ高回撤)</div>
      </div>
      <div class="scard green">
        <div>
          <div><span class="stag">STEP B</span><span class="stitle">升级「跑赢 T-Bill」超额门槛</span></div>
          <div class="sbody">
            <b>保留：</b>Score = 复合动量 M ÷ max(RV60, 5%)；绝对动量门槛升级为 <b>M &gt; M(T-Bill)</b>。<br/>
            高息周期（如 2022–2026 美债 4%~5%）自动淘汰跑不赢无风险利息的弱势资产。
          </div>
        </div>
        <div class="sprune">剪枝淘汰：M&gt;0 弱门槛(高息期误持弱债) / 原始涨幅排序 / MA200 均线过拟合</div>
      </div>
      <div class="scard amber">
        <div>
          <div><span class="stag">STEP C</span><span class="stitle">确立「双切片」错峰与限仓</span></div>
          <div class="sbody">
            <b>保留：</b>每月第 1 美股交易日(50%) + 第 11 交易日(50%)；10 组日历偏移极差仅 1.22pp。<br/>
            进阶 <b>US-L</b> 可换 <b>QLD 2x</b> 并硬顶 <b>≤50%</b>；稳健 <b>US-S</b> 可选 4 选 3（回撤仅 -16.4%）。
          </div>
        </div>
        <div class="sprune">剪枝淘汰：无上限 2x/3x 杠杆(极端熊市爆仓风险) / 周频 4 切片(高频滑点摩擦)</div>
      </div>
      <div class="scard purple">
        <div>
          <div><span class="stag">STEP D</span><span class="stitle">确立「09:45 ET 限价」执行层</span></div>
          <div class="sbody">
            <b>保留：</b>5% 偏离防抖缓冲（年均仅 ~20 笔成交）、新入金顺买低配、整股向下取整防透支。<br/>
            开盘 15 分钟后（09:45–11:00 ET）先卖后买限价成交，实测 T-Open 年化 13.32%！
          </div>
        </div>
        <div class="sprune">剪枝淘汰：集合竞价市价单(开盘点差大) / 盘中情绪追涨杀跌 / 融资加杠杆</div>
      </div>
    </div>
  </div>

  <!-- SECTION 2 -->
  <div>
    <div class="sec-hd">
      <div class="sec-hd-l"><div class="sec-num">2</div><div class="sec-title">核心算法决策流程图（从 NYSE 复权收盘价 → 权重生成 → 券商限价下单清单）</div></div>
      <div class="sec-note">左侧看通用规则，右侧对照 2026-12-01 真实信号算例</div>
    </div>
    <div class="s2-wrap">
      <!-- LEFT FLOWCHART -->
      <div class="flow-col">
        <!-- Box 1 -->
        <div class="fbox navy">
          <div class="fbox-hd">
            <span class="fpill">① 数据输入</span>
            <span class="fsub">美股收盘后 16:30–19:00 ET 自动拉取 Yahoo 复权收盘价（盘前 08:30 ET 兜底 · <b>严格 &lt; 执行日 绝不用盘中价</b>）</span>
          </div>
          <div class="asset-chips">
            <div class="achip c1">QQQ → QQQM 纳指(0.15%)</div>
            <div class="achip c2">DBC → PDBC 商品(无K-1)</div>
            <div class="achip c3">GLD → GLDM 黄金(0.10%)</div>
            <div class="achip c4">TLT 20+年美债(0.15%)</div>
          </div>
        </div>

        <div class="arrow-down"><svg width="16" height="11"><path d="M8 0 L8 8 M4 5 L8 9 L12 5" stroke="#047857" stroke-width="1.6" fill="none"/></svg></div>

        <!-- Box 2 -->
        <div class="fbox blue">
          <div class="fbox-hd">
            <span class="fpill blue">② 信号打分</span>
            <span class="fsub">基于 <b>t-1 收盘复权全收益净值 (Adj Close)</b>，分别计算 4 大象限趋势强度、波动率与 T-Bill 无风险基准</span>
          </div>
          <div class="formula-row">
            <div class="fcard"><strong>复合动量 M = (3M+6M+12M) ÷ 3</strong>对应 63 / 126 / 252 个 NYSE 交易日均值，同步算 M(T-Bill)</div>
            <div class="fcard"><strong>年化波动率 RV60 = 近60日标准差×√252</strong>衡量近期风险水平（设下限 5% 防低波极端溢出）</div>
            <div class="fcard hi"><strong>风险调整分 Score = M ÷ max(RV60, 5%)</strong>单位波动率的动量效率 · 跨资产公平横向对比</div>
          </div>
        </div>

        <div class="arrow-down"><svg width="16" height="11"><path d="M8 0 L8 8 M4 5 L8 9 L12 5" stroke="#047857" stroke-width="1.6" fill="none"/></svg></div>

        <!-- Box 3 -->
        <div class="fbox teal">
          <div class="fbox-hd">
            <span class="fpill teal">③ 单切片选基与超额熔断</span>
            <span class="fsub">双动量精髓：先按 Score「相对排座次」挑 Top2（US-S 挑 Top3），再看「绝对动量是否跑赢 T-Bill」</span>
          </div>
          <div class="s3-grid">
            <div class="rank-box">
              <strong>第 1 关：相对排名</strong>
              按 Score 降序排列：<br/>
              • #1 → 入选 Top-2<br/>
              • #2 → 入选 Top-2<br/>
              • #3/#4 → 淘汰 (0%)
            </div>
            <div class="diamond-wrap">
              <div class="diamond">第2关 熔断<br/>Top-2 中有<br/>几个 M&gt;TBill?</div>
            </div>
            <div class="branches">
              <div class="br g"><span class="br-tag">2个达标</span><span><b>满仓 100%</b>：按 1/max(RV60, 5%) 反波动率配权（US-L 对 QLD 硬限 ≤50%，余量补搭档）</span></div>
              <div class="br y"><span class="br-tag">仅1个达标</span><span><b>半仓防御 50%</b>：唯一跑赢美债者固定占 50%，另 50% 自动切入 SGOV (0–3M 短债现金)</span></div>
              <div class="br r"><span class="br-tag">0个达标</span><span><b>空仓熔断 0%</b>：高息滞胀或系统熊市全面保护，100% 持 SGOV 坐享无风险美元利息</span></div>
            </div>
          </div>
        </div>

        <div class="arrow-down"><svg width="16" height="11"><path d="M8 0 L8 8 M4 5 L8 9 L12 5" stroke="#047857" stroke-width="1.6" fill="none"/></svg></div>

        <!-- Box 4 -->
        <div class="fbox amber">
          <div class="fbox-hd">
            <span class="fpill amber">④ 双切片错峰合成</span>
            <span class="fsub">将美元资金拆为 A/B 两半，每月错开半个月独立刷新，彻底平滑单日暴涨暴跌运气（10 偏移极差仅 1.22pp）</span>
          </div>
          <div class="dual-row">
            <div class="dcard"><strong>切片 A（占 50% 资金）</strong>每月第 1 美股交易日 按上月末收盘刷新</div>
            <div class="dop">+</div>
            <div class="dcard"><strong>切片 B（占 50% 资金）</strong>每月第 11 美股交易日 按第 10 日收盘刷新</div>
            <div class="dop">=</div>
            <div class="dcard res"><strong>最终目标权重 = 0.5×A + 0.5×B</strong>SGOV 现金底仓 = 100% − Σ(风险资产目标)</div>
          </div>
        </div>

        <div class="arrow-down"><svg width="16" height="11"><path d="M8 0 L8 8 M4 5 L8 9 L12 5" stroke="#047857" stroke-width="1.6" fill="none"/></svg></div>

        <!-- Box 5 -->
        <div class="fbox purple">
          <div class="fbox-hd">
            <span class="fpill purple">⑤ 下单过滤网关 (planOrders)</span>
            <span class="fsub">将理论比例翻译为券商精确整股限价单，避免小幅漂移频繁买卖消耗点差与税务成本</span>
          </div>
          <div class="s5-grid">
            <div class="gate-l">
              <div class="gate-q">今天是第1/11美股交易日<br/>或首次建仓 / 新入金？</div>
              <div class="gate-no"><b>NO → 休战日</b>：无需任何操作<br/>关掉券商 App，拒绝手痒</div>
            </div>
            <div class="rules-r">
              <div class="rline"><span class="rbadge r1">规则1 · 直通门</span><span>目标=0% 且仍有持仓 → 无条件清仓全部股数；目标&gt;0% 且空仓 → 直接建仓（绕开 5% 限制）</span></div>
              <div class="rline"><span class="rbadge r2">规则2 · 5%防抖</span><span>已持有且 |目标% − 当前%| &lt; 5% → 跳过不动（年均仅 ~20 笔成交）；偏离 ≥ 5% 才调仓</span></div>
              <div class="rline"><span class="rbadge r3">规则3 · 增资顺买</span><span>新汇入美元本金（非清仓期）→ 优先只顺买低配 ETF，绝不误卖正在盈利的趋势旧仓</span></div>
            </div>
          </div>
        </div>

        <div class="arrow-down"><svg width="16" height="11"><path d="M8 0 L8 8 M4 5 L8 9 L12 5" stroke="#047857" stroke-width="1.6" fill="none"/></svg></div>

        <!-- Box 6 -->
        <div class="fbox navy">
          <div class="fbox-hd">
            <span class="fpill">⑥ 美股券商整股限价下单引擎（支持 IBKR / 嘉信 / 富途 / 老虎 / Fidelity）</span>
          </div>
          <div class="s6-body">
            <b>① 先卖后买（T+0 即时可用购买力）：</b>先挂卖出限价单（参考价 <b>-0.5%</b>）快速成交回笼美元，再挂买入限价单（参考价 <b>+0.5%</b>）；<br/>
            <b>② 整股防透支 &amp; 闲钱买 SGOV：</b>买单按最新未复权股价 <b>floor 向下取整股</b>绝不触发融资；防御现金统一买入 <b>SGOV</b> 享 ~3.8% 美元短债利息。
          </div>
        </div>
      </div>

      <!-- RIGHT DARK EXAMPLE PANEL -->
      <div class="example-panel">
        <div>
          <span class="ex-pill">实战演练 · 真实算例</span>
          <div class="ex-title">2026-12-01 信号生成过程</div>
          <div class="ex-sub">对照左侧算法一步步推演，$100,000 USD 首次建仓</div>

          <div class="ex-card">
            <div class="ex-chd">1) 切片 A（11/30 收盘刷新 · T-Bill 门槛 +2.13%）</div>
            <table class="ex-tbl">
              <thead><tr><th>ETF</th><th>复合M</th><th>RV60</th><th>Score</th><th>vs TBill</th></tr></thead>
              <tbody>
                <tr><td>DBC 商品</td><td>+8.4%</td><td>18.4%</td><td>+0.45</td><td class="ok">#1 ✓</td></tr>
                <tr><td>QQQ 纳指</td><td>-3.9%</td><td>31.6%</td><td>-0.12</td><td class="no">#2 ✕</td></tr>
                <tr><td>TLT 长债</td><td>-2.9%</td><td>11.4%</td><td>-0.25</td><td class="no">#3 ✕</td></tr>
                <tr><td>GLD 黄金</td><td>-17.1%</td><td>25.4%</td><td>-0.67</td><td class="no">#4 ✕</td></tr>
              </tbody>
            </table>
            <div class="ex-res">Top-2 仅 1 只跑赢 T-Bill (+2.13%)：<br/>→ DBC 占 50.0% | SGOV 现金占 50.0%</div>
          </div>

          <div class="ex-card">
            <div class="ex-chd">2) 切片 B（11/13 收盘锁定 · 占 50%）</div>
            <table class="ex-tbl">
              <thead><tr><th>ETF</th><th>复合M</th><th>RV60</th><th>Score</th><th>vs TBill</th></tr></thead>
              <tbody>
                <tr><td>DBC 商品</td><td>+12.5%</td><td>18.6%</td><td>+0.67</td><td class="ok">#1 ✓</td></tr>
                <tr><td>QQQ 纳指</td><td>-0.2%</td><td>24.0%</td><td>-0.01</td><td class="no">#2 ✕</td></tr>
                <tr><td>TLT 长债</td><td>-4.0%</td><td>10.8%</td><td>-0.37</td><td class="no">#3 ✕</td></tr>
                <tr><td>GLD 黄金</td><td>-11.7%</td><td>24.3%</td><td>-0.48</td><td class="no">#4 ✕</td></tr>
              </tbody>
            </table>
            <div class="ex-res">切片 B 目标：DBC = 50.0% | SGOV = 50.0%</div>
          </div>

          <div class="ex-card">
            <div class="ex-chd">3) 50/50 合成 = 当前目标仓位</div>
            <div class="ex-list">
              • DBC (实盘无K-1 <b>PDBC</b>): 0.5×50 + 0.5×50 = <b>50.0%</b><br/>
              • QQQM / GLDM / TLT = <b>0.0%</b><br/>
              • 美元短债底仓 <b>SGOV</b> = <b>50.0%</b> (半仓防御生息)
            </div>
          </div>
        </div>

        <div class="ex-card green">
          <div class="ex-chd">4) $100,000 首次建仓限价单（09:45–11:00 ET）</div>
          <div class="ex-list">
            • 限价买 <b>PDBC</b>：<b>2,858 股</b>（≈$49,986 | 限价 <b>$17.58</b>）<br/>
            • 限价买 <b>SGOV</b>：<b>496 股</b>（≈$49,952 | 限价 <b>$100.81</b>）<br/>
            • 零头留存美元现金：≈$62 | 严禁使用融资
          </div>
          <div class="ex-next">▸ 下次调仓：12/15(周二) 09:45 ET 刷新切片 B<br/>&nbsp;&nbsp;12/14 美股收盘后 Actions 即自动算出次日清单！</div>
        </div>
      </div>
    </div>
  </div>

  <!-- SECTION 3 -->
  <div>
    <div class="sec-hd">
      <div class="sec-hd-l"><div class="sec-num purple">3</div><div class="sec-title">3 分钟美股实盘操作流 &amp; 三端隐私隔离云同步架构</div></div>
      <div class="sec-note">平时 0 操作，每月仅在第 1 / 第 11 个美股交易日开盘稳定后执行 2 次限价单</div>
    </div>
    <div class="wf-grid">
      <div class="wfcard t1">
        <span class="wf-time">16:30–19:00 ET</span>
        <strong>收盘后自动出信号</strong>
        GitHub Actions 自动拉取 NYSE 收盘价，6/6 齐备即更新（北京时间次晨 07:00 可提前看）。
      </div>
      <div class="wfcard t2">
        <span class="wf-time">次日开盘前 / 09:45 ET</span>
        <strong>打开手机 US PWA</strong>
        核对美元现金与各 ETF 股数（一键切换低费无 K-1 代码 QQQM/PDBC/GLDM/SGOV）。
      </div>
      <div class="wfcard t3">
        <span class="wf-time">09:45 ET · 第一步</span>
        <strong>先挂卖出限价单</strong>
        避开 09:30 开盘剧烈点差，按参考价 -0.5% 先执行全部卖单，瞬间回笼美元购买力。
      </div>
      <div class="wfcard t4">
        <span class="wf-time">09:50 ET · 第二步</span>
        <strong>再挂买入限价单</strong>
        按整股向下取整与参考价 +0.5% 买入目标 ETF；多余现金全部转入 SGOV 生息。
      </div>
      <div class="wfcard t5">
        <span class="wf-time">10:00 ET · 记账</span>
        <strong>一键记账与同步</strong>
        点击「确认成交并记账」更新本地股数与历史流水，一键同步私有 Gist 关掉 App。
      </div>
    </div>

    <div class="arch-box">
      <div class="arch-hd">三端数据隔离与安全架构（公开市场信号 vs 个人美元账户完全物理隔离）</div>
      <div class="arch-grid">
        <div class="azone z1">
          <strong>公开区 · GitHub Pages (yijie119/US-)</strong>
          • 仅存开源算法、静态 PWA、每日公开目标比例<br/>
          • 每日美股盘后 + 盘前 4 档定时自动更新部署<br/>
          • 零持仓、零美元金额、零密钥（公开透明安全）
        </div>
        <div class="aarrow">单向拉取<br/>公开信号<span>━━▶</span></div>
        <div class="azone z2">
          <strong>执行区 · 手机 / Mac / Win 本地浏览器</strong>
          • 你的 ETF 股数、美元现金、成交流水全存本机<br/>
          • 网页纯前端结合公开信号算出专属整股限价单<br/>
          • 无任何第三方服务器经手你的资产数据
        </div>
        <div class="aarrow">双向加密<br/>同步账本<span>◀━━▶</span></div>
        <div class="azone z3">
          <strong>私密区 · Secret Gist + 美股券商</strong>
          • 私有 Gist 实现手机/电脑跨端安全同步持仓<br/>
          • 券商（IBKR/嘉信/富途/老虎）仅下现金限价单<br/>
          • 闲置资金统一停泊 SGOV 享受美元无风险利息
        </div>
      </div>
    </div>
  </div>

  <!-- SECTION 4 -->
  <div>
    <div class="sec-hd">
      <div class="sec-hd-l"><div class="sec-num red">4</div><div class="sec-title">长久跑赢的 4 条美股执行铁律 &amp; 19.4 年严格零未来数据预期锚点</div></div>
      <div class="sec-note">把这张图存手机相册：极端暴跌或 AI/黄金主升浪震荡时对照自查</div>
    </div>
    <div class="s4-grid">
      <div class="red-card">
        <h4>不可逾越的 4 条美股实盘红线（破任何一条都可能让回测失效）</h4>
        <div class="rrow"><span class="rpill">红线 1</span><span><b>严禁开盘前 15 分钟抢跑与市价单：</b>务必在 <b>09:45–11:00 ET</b> 流动性最深时段用限价单（卖-0.5%/买+0.5%）成交，点差仅 1~2 bps。</span></div>
        <div class="rrow"><span class="rpill">红线 2</span><span><b>实盘用 PDBC 避开 K-1 税表，严禁融资：</b>现金账户整股买入防透支；若用进阶版 US-L，QLD 单切片权重绝不可突破 50% 硬顶。</span></div>
        <div class="rrow"><span class="rpill">红线 3</span><span><b>绝不用盘中实时价重算信号：</b>只认前一美股交易日收盘数据（T-1），不因盘中急拉急跌临时更改买卖标的。</span></div>
        <div class="rrow"><span class="rpill">红线 4</span><span><b>机械服从 M &gt; T-Bill 熔断与切换：</b>像 2022 切大宗、2008 切美债、当前半仓 SGOV 一样完全交给规则——超额收益全靠纪律兑现。</span></div>
      </div>

      <div class="metric-card">
        <h4>策略体检卡 · 19.4 年严审零泄露真实预期（$100k USD 起）</h4>
        <div class="mrow">
          <div class="ml"><b>方案 US-A（主推 · 零杠杆 4选2）</b><span>2007~2026 ($10万→$115.7万) · 2008 +27.3% · 2022 -2.6%</span></div>
          <div class="mv green">+13.44% / 夏普0.91</div>
        </div>
        <div class="mrow">
          <div class="ml"><b>真实开盘价验证（严格 T-1 预挂单 @ Open[T]）</b><span>与收盘回测误差仅 0.03% · 2009~2026 17年最大回撤 -15.8%</span></div>
          <div class="mv blue">+13.32% / -22.1%</div>
        </div>
        <div class="mrow">
          <div class="ml"><b>进阶 US-L（QLD≤50%）/ 稳健 US-S（4选3）</b><span>US-L 终值 $177.2万(夏普0.93) · US-S 回撤仅 -16.42%</span></div>
          <div class="mv purple">+15.96% / +10.62%</div>
        </div>
        <div class="mrow">
          <div class="ml"><b>必须接受的现实成本与波动</b><span>非美居民股息税拖累 ~0.15%~0.45%/年 · 常规回撤 -12%~-16%</span></div>
          <div class="mv red">~20笔/年 · 2bps滑点</div>
        </div>
      </div>
    </div>
  </div>

  <div class="footer">
    <span>美股实盘 PWA：https://yijie119.github.io/US-/ &nbsp;|&nbsp; 版本：Scheme US-A Ver 1.0（已通过 4 层零未来数据审计 &amp; 19.4 年 T-Open 实测）</span>
    <span>注：历史回测基于真实上市 ETF 复权净值与严格 T-1 因果模拟，不构成未来收益保证。</span>
  </div>
</div>
</body>
</html>
"""


def main() -> None:
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    if not chrome:
        raise RuntimeError("未找到 google-chrome / chromium，无法渲染高清 A4 PNG。")

    OUT_PNG.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        html_path = Path(td) / "flowchart_us_a4.html"
        html_path.write_text(HTML_TEMPLATE, encoding="utf-8")

        cmd = [
            chrome,
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--hide-scrollbars",
            "--force-device-scale-factor=2",
            "--window-size=827,1170",
            f"--screenshot={OUT_PNG}",
            html_path.as_uri(),
        ]
        subprocess.run(cmd, check=True)

    from PIL import Image

    im = Image.open(OUT_PNG)
    if im.size != (1654, 2339):
        im = im.crop((0, 0, min(im.width, 1654), min(im.height, 2339)))
    im.save(OUT_PNG, dpi=(200, 200), optimize=True)
    print(f"[OK] Generated {OUT_PNG} ({im.size[0]}x{im.size[1]}, {OUT_PNG.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
