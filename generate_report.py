#!/usr/bin/env python3
"""每日李大霄数据报告：抓取 jzzglod.site 公开接口，生成简版/详细版/原始版三份静态 HTML。"""
from __future__ import annotations

import html
import json
import os
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE = os.environ.get("JZZ_BASE_URL", "https://jzzglod.site").rstrip("/")
ROOT = Path(__file__).resolve().parent
SITE = ROOT / "site"
ARCHIVE = SITE / "archive"
DATA = SITE / "data"
BJ = timezone(timedelta(hours=8))


def fetch(path: str, tries: int = 3):
    url = BASE + path
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(
                url,
                headers={
                    "User-Agent": "Mozilla/5.0 (daxiao-daily-report)",
                    "Accept": "application/json",
                },
            )
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(2 * (i + 1))
    raise RuntimeError(f"fetch failed {path}: {last}")


def esc(v) -> str:
    return html.escape("—" if v is None else str(v))


def is_num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def num(v, nd: int = 2, dash: str = "—") -> str:
    return f"{v:,.{nd}f}" if is_num(v) else dash


def plain(v, nd: int = 2) -> str:
    return f"{v:.{nd}f}" if is_num(v) else "—"


def signed(v, nd: int = 2) -> str:
    return f"{v:+.{nd}f}" if is_num(v) else "—"


def pct(v, nd: int = 1) -> str:
    return f"{v:.{nd}f}%" if is_num(v) else "—"


def spct(v, nd: int = 2) -> str:
    return f"{v:+.{nd}f}" if is_num(v) else "—"


def clamp(v, lo=0.0, hi=100.0):
    try:
        return max(lo, min(hi, float(v)))
    except (TypeError, ValueError):
        return 0.0


def temp_color(v):
    if not is_num(v):
        return "#93a4bd"
    if v < 20:
        return "#19b37b"
    if v < 40:
        return "#4ed39a"
    if v < 60:
        return "#f2c14e"
    if v < 80:
        return "#ff8c42"
    return "#f05454"


def val_color(v):
    if not is_num(v):
        return "#93a4bd"
    if v < 20:
        return "#19b37b"
    if v < 40:
        return "#8fd16a"
    if v < 60:
        return "#f2c14e"
    if v < 80:
        return "#ff8c42"
    return "#f05454"


def temp_cls(v):
    if not is_num(v):
        return "b"
    if v < 40:
        return "g"
    if v < 60:
        return "y"
    if v < 80:
        return "o"
    return "r"


def val_cls(v):
    if not is_num(v):
        return "b"
    if v < 40:
        return "g"
    if v < 60:
        return "y"
    if v < 80:
        return "o"
    return "r"


def mini_meter(value, color, maxv=100.0):
    w = clamp((value / maxv * 100) if is_num(value) else 0, 0, 100)
    return f'<div class="mini-meter"><i style="width:{w:.1f}%;background:{color}"></i></div>'


def last_macro(ind, n: int = 1):
    ser = ind.get("series") or {}
    items = [(k, v) for k, v in ser.items() if is_num(v)]
    if not items:
        return (None, None) if n == 1 else (None, None, None)
    items.sort(key=lambda kv: kv[0])
    if n == 1:
        return items[-1]
    prev = items[-2] if len(items) >= 2 else (None, None)
    return items[-1][0], items[-1][1], prev[1]


def industry_action(r):
    temp = r.get("temp")
    zone = r.get("zone") or ""
    zc = r.get("zone_cls") or ""
    if zc == "b-sell" or (is_num(temp) and temp >= 80):
        return "高位 · 不追/减仓", "sell"
    if zc == "b-buy" or "钻石底" in zone:
        return "低估 · 分批关注", "buy"
    if is_num(temp) and temp < 20:
        return "低估 · 等回踩分批", "buy"
    if is_num(temp) and temp < 40:
        return "偏冷 · 观察低吸", "watch"
    if is_num(temp) and temp < 60:
        return "合理 · 均衡持有", "hold"
    return "偏热 · 谨慎", "warn"


def industry_comment(r):
    temp = r.get("temp")
    zone = r.get("zone") or "—"
    cent = r.get("centile")
    ret = r.get("ret_1y")
    low = r.get("pct_from_low")
    flow = r.get("flow_yi")
    parts = [
        f"大霄温度 {plain(temp, 1)}（{zone}），估值分位 {plain(cent, 1)}%，"
        f"近1年 {spct(ret, 1)}%，距近1年低点 {spct(low, 1)}%。"
    ]
    sig = []
    if r.get("cap"):
        sig.append(f"产业资本{r.get('cap')}")
    if r.get("huijin"):
        sig.append(f"汇金{r.get('huijin')}")
    if r.get("social"):
        sig.append(f"社保{r.get('social')}")
    if r.get("emo"):
        sig.append(f"情绪{r.get('emo')}")
    if r.get("baby"):
        sig.append(f"形态{r.get('baby')}")
    if sig:
        parts.append("、".join(sig) + "。")
    if is_num(flow):
        if flow > 0:
            parts.append(f"今日行业资金净流入 {num(flow, 2)} 亿元。")
        elif flow < 0:
            parts.append(f"今日行业资金净流出 {num(abs(flow), 2)} 亿元。")
        else:
            parts.append("今日行业资金持平。")
    else:
        parts.append("暂无对应当日行业资金流映射。")
    action, _ = industry_action(r)
    judge = {
        "buy": "处于大霄低估区域，可按纪律分批关注、不一次性重仓。",
        "watch": "位置偏低但未到极端低估，适合观察低吸，不追涨。",
        "hold": "估值位置合理，均衡持有，等更冷或更热再调整。",
        "sell": "处于历史高位区，高股息不等于便宜，不追高、反弹分批兑现。",
        "warn": "位置偏热，控制仓位、谨慎追高。",
    }.get(industry_action(r)[1], "保持观察。")
    parts.append(judge)
    if is_num(ret) and ret > 50:
        parts.append("近一年涨幅较大，短期防追高。")
    elif is_num(ret) and ret < -25:
        parts.append("近一年跌幅较深，左侧分批并控制单批仓位。")
    if zone and "地球顶" in zone:
        parts.append("高位区间不追，关注回撤风险。")
    elif r.get("cap") == "增持" and r.get("huijin") == "入场" and r.get("social") == "入场":
        parts.append("产业资本、汇金、社保信号偏积极，仅作参考，仍需分批。")
    if r.get("emo") == "极度恐惧":
        parts.append("情绪极度恐惧，逆向布局需分批。")
    if is_num(flow) and flow > 0 and is_num(temp) and temp < 20:
        parts.append("今日资金净流入与低温度共振，但单日流入不构成追涨理由。")
    elif is_num(flow) and flow < -20 and is_num(temp) and temp < 40:
        parts.append("今日资金明显流出，短期不逆势抄底。")
    return "".join(parts)


def sparkline(values, color: str = "#4da3ff", w: int = 150, h: int = 38) -> str:
    nums = [float(v) for v in values if is_num(v)]
    if len(nums) < 2:
        return ""
    mn, mx = min(nums), max(nums)
    span = (mx - mn) or 1.0
    pts = []
    for i, v in enumerate(nums):
        x = 2 + i * (w - 4) / (len(nums) - 1)
        y = h - 3 - (v - mn) / span * (h - 6)
        pts.append(f"{x:.1f},{y:.1f}")
    area = f"2,{h - 2} " + " ".join(pts) + f" {w - 2},{h - 2}"
    return (
        f'<svg class="spark" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img">'
        f'<polygon points="{area}" fill="{color}" opacity="0.12"/>'
        f'<polyline points="{" ".join(pts)}" fill="none" stroke="{color}" stroke-width="1.8" '
        f'stroke-linejoin="round" stroke-linecap="round"/></svg>'
    )


def donut(value, label: str, color: str = "#f2c14e") -> str:
    v = clamp(value)
    return (
        f'<div class="donut" style="background:conic-gradient({color} 0% {v:.1f}%, #1e2d47 {v:.1f}% 100%)">'
        f'<div class="donut-in"><b>{plain(value, 1)}</b><small>{esc(label)}</small></div></div>'
    )


CSS = """
:root { --bg:#08101f; --card:#111c30; --line:#22324d; --txt:#e8eef8; --dim:#93a4bd; --gold:#f2c14e;
        --red:#f05454; --green:#19b37b; --blue:#4da3ff; --purple:#a78bfa; }
* { box-sizing:border-box; }
html,body { margin:0; padding:0; background:var(--bg); color:var(--txt);
  font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif; line-height:1.55; }
a { color:var(--blue); text-decoration:none; }
.wrap { max-width:1120px; margin:0 auto; padding:18px 16px 48px; }
.topbar { display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:10px; margin-bottom:14px; }
.brand { font-weight:800; letter-spacing:.4px; }
.brand span { color:var(--gold); }
.nav { display:flex; gap:6px; flex-wrap:wrap; }
.nav a { color:var(--dim); font-size:13px; padding:5px 11px; border-radius:999px; border:1px solid var(--line); }
.nav a.active, .nav a:hover { color:var(--txt); border-color:var(--gold); }
header h1 { margin:0; font-size:25px; }
.date { color:var(--dim); font-size:13px; margin-top:3px; }
.badge { display:inline-block; padding:5px 11px; border-radius:999px; font-size:13px; font-weight:700; border:1px solid var(--line); }
.card { background:var(--card); border:1px solid var(--line); border-radius:14px; padding:16px; }
.card h2 { margin:0 0 11px; font-size:15px; color:var(--dim); font-weight:600; display:flex; align-items:center; gap:6px; }
.ico { font-size:17px; }
.section { margin-top:12px; }
.grid2 { display:grid; grid-template-columns:1fr 1fr; gap:12px; }
.grid3 { display:grid; grid-template-columns:repeat(3,1fr); gap:12px; }
.hero { display:grid; grid-template-columns:repeat(4,1fr); gap:12px; }
.hero-card { display:flex; flex-direction:column; justify-content:space-between; min-height:172px; }
.big { font-size:30px; font-weight:800; line-height:1.15; }
.big small { font-size:13px; font-weight:500; color:var(--dim); margin-left:4px; }
.sub { font-size:13px; color:var(--dim); margin-top:4px; }
.hint { color:var(--dim); font-size:12px; }
.delta-up { color:var(--red); } .delta-down { color:var(--green); }
.pos { color:var(--red); } .neg { color:var(--green); }
.gauge { position:relative; height:12px; border-radius:999px; margin:12px 0 6px;
  background:linear-gradient(90deg,#19b37b 0%,#7bd88f 25%,#f2c14e 50%,#ff8c42 75%,#f05454 100%); }
.gauge .mark { position:absolute; top:-5px; width:4px; height:22px; margin-left:-2px; background:#fff; border-radius:2px; box-shadow:0 0 8px rgba(255,255,255,.8); }
.scale { display:flex; justify-content:space-between; color:var(--dim); font-size:11px; }
.donut { width:124px; height:124px; border-radius:50%; display:grid; place-items:center; margin:2px auto 6px; }
.donut-in { width:92px; height:92px; border-radius:50%; background:var(--card); display:flex; flex-direction:column; align-items:center; justify-content:center; }
.donut-in b { font-size:28px; line-height:1.1; }
.donut-in small { font-size:11px; color:var(--dim); }
.spark { display:block; margin-top:6px; max-width:100%; }
.kv { display:grid; grid-template-columns:repeat(2,1fr); gap:7px 18px; font-size:14px; }
.kv div { display:flex; justify-content:space-between; gap:10px; border-bottom:1px dashed var(--line); padding-bottom:5px; }
.kv span { color:var(--dim); }
.factor { margin-bottom:11px; }
.factor-top { display:flex; justify-content:space-between; font-size:14px; }
.fbar, .flowbar { height:8px; background:#1b2a44; border-radius:999px; overflow:hidden; margin:5px 0 3px; }
.fbar i { display:block; height:100%; background:linear-gradient(90deg,#4da3ff,#f2c14e); border-radius:999px; }
table { width:100%; border-collapse:collapse; font-size:13px; }
th,td { text-align:right; padding:8px 6px; border-bottom:1px solid var(--line); white-space:nowrap; }
th:first-child,td:first-child, th:nth-child(2),td:nth-child(2) { text-align:left; }
th { color:var(--dim); font-weight:600; }
.table-wrap { overflow-x:auto; }
.macro-grid { display:grid; grid-template-columns:repeat(5,1fr); gap:10px; }
.macro-item { background:#0d1729; border:1px solid var(--line); border-radius:10px; padding:10px; }
.m-name { font-size:12px; color:var(--dim); min-height:34px; }
.m-val { font-size:20px; font-weight:800; margin-top:2px; }
.m-val small { font-size:11px; color:var(--dim); font-weight:500; margin-left:3px; }
.flow-row { display:flex; align-items:center; gap:8px; font-size:13px; margin-bottom:7px; }
.flow-name { width:82px; flex:0 0 82px; color:var(--dim); }
.flow-track { flex:1; height:10px; background:#1b2a44; border-radius:999px; overflow:hidden; }
.flow-track i { display:block; height:100%; border-radius:999px; }
.flow-val { width:68px; flex:0 0 68px; text-align:right; font-weight:700; }
.step { display:flex; gap:10px; margin-bottom:10px; }
.step-no { width:26px; height:26px; flex:0 0 26px; border-radius:50%; display:flex; align-items:center; justify-content:center; background:#1b2a44; color:var(--gold); font-weight:700; font-size:13px; }
.step-head { display:flex; gap:8px; align-items:center; flex-wrap:wrap; font-size:14px; }
.chip { font-size:11px; padding:2px 8px; border-radius:999px; display:inline-block; }
.chip.ok { background:rgba(25,179,123,.18); color:#48d69e; }
.chip.part { background:rgba(242,193,78,.18); color:var(--gold); }
ul.news { margin:6px 0 0; padding-left:18px; font-size:13px; color:var(--dim); }
.stance { border-left:4px solid var(--gold); background:#0d1729; padding:12px 14px; border-radius:8px; }
.stance .label { font-size:21px; font-weight:800; color:var(--gold); }
.verdict { margin-top:8px; font-size:14px; }
table.changes td:last-child, table.changes th:last-child { white-space:normal; text-align:left; min-width:150px; }
.para { font-size:14px; margin:0 0 10px; }
.para b { color:var(--gold); }
.sug { background:#0d1729; border:1px solid var(--line); border-radius:10px; padding:11px 13px; margin-bottom:9px; }
.sug b { display:block; margin-bottom:3px; }
.sug p { margin:0; color:var(--dim); font-size:13px; }
ul.clean { margin:6px 0 0; padding-left:18px; }
ul.clean li { margin-bottom:6px; font-size:14px; }
.simple-hero { background:linear-gradient(135deg,#13233d,#0d1729); border:1px solid var(--line); border-radius:16px; padding:22px; }
.simple-hero .label { font-size:28px; font-weight:900; color:var(--gold); line-height:1.25; }
.simple-hero .sub { font-size:14px; color:var(--dim); margin-top:8px; }
.action-card { background:#0d1729; border:1px solid var(--line); border-radius:12px; padding:13px; }
.action-card .n { font-size:12px; color:var(--gold); font-weight:700; }
.action-card h3 { margin:4px 0 4px; font-size:16px; }
.action-card p { margin:0; color:var(--dim); font-size:13px; }
.dont { border-color:rgba(240,84,84,.35); }
.dont h3 { color:#ff8787; }
.watch li { font-size:14px; margin-bottom:6px; }
.hub-grid { display:grid; grid-template-columns:repeat(3,1fr); gap:12px; }
.hub-card { display:block; color:var(--txt); background:var(--card); border:1px solid var(--line); border-radius:16px; padding:20px; transition:border-color .15s; }
.hub-card:hover { border-color:var(--gold); }
.hub-card .emoji { font-size:32px; }
.hub-card h2 { margin:8px 0 5px; font-size:20px; color:var(--txt); }
.hub-card p { margin:0; color:var(--dim); font-size:13px; }
.buttons { display:flex; gap:8px; flex-wrap:wrap; margin-top:12px; }
.btn { display:inline-block; padding:8px 14px; border-radius:999px; font-size:13px; border:1px solid var(--gold); color:var(--gold); }
.btn.primary { background:var(--gold); color:#111c30; font-weight:700; }
footer { margin-top:20px; color:var(--dim); font-size:12px; border-top:1px solid var(--line); padding-top:12px; }
.archives a { display:inline-block; margin:3px 8px 3px 0; font-size:12px; }
.ind-grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(245px,1fr)); gap:10px; }
.ind-card { background:#0d1729; border:1px solid var(--line); border-radius:11px; padding:11px 12px; }
.ind-card.z-buy { border-color:rgba(25,179,123,.45); }
.ind-card.z-sell { border-color:rgba(240,84,84,.45); }
.ind-top { display:flex; justify-content:space-between; align-items:flex-start; gap:8px; }
.ind-name { font-size:15px; font-weight:800; }
.ind-etf { color:var(--dim); font-size:11px; margin-top:2px; }
.ind-temp { font-size:22px; font-weight:900; color:var(--gold); line-height:1; text-align:right; white-space:nowrap; }
.ind-temp small { display:block; font-size:10px; font-weight:500; color:var(--dim); margin-top:2px; }
.ind-chips { display:flex; flex-wrap:wrap; gap:4px; margin:7px 0; }
.tag { font-size:10px; padding:2px 6px; border-radius:999px; background:#1b2a44; color:var(--dim); white-space:nowrap; }
.tag.buy { background:rgba(25,179,123,.18); color:#48d69e; }
.tag.sell { background:rgba(240,84,84,.18); color:#ff8787; }
.tag.gold { background:rgba(242,193,78,.18); color:var(--gold); }
.ind-bar { height:6px; border-radius:999px; background:#1b2a44; overflow:hidden; margin:5px 0 7px; }
.ind-bar i { display:block; height:100%; border-radius:999px; background:linear-gradient(90deg,#19b37b,#f2c14e,#f05454); }
.ind-metrics { display:grid; grid-template-columns:repeat(2,1fr); gap:3px 10px; font-size:12px; color:var(--dim); }
.ind-metrics b { color:var(--txt); }
.ind-comment { font-size:13px; color:var(--dim); margin:8px 0 0; }
.ind-table td, .ind-table th { padding:6px 5px; font-size:12px; }
.ind-grid.detail { grid-template-columns:repeat(auto-fill,minmax(310px,1fr)); }
.legend { display:flex; flex-wrap:wrap; gap:6px 14px; align-items:center; font-size:12px; color:var(--dim); margin:0 0 12px; background:#0d1729; border:1px solid var(--line); border-radius:10px; padding:8px 12px; }
.legend b { color:var(--txt); font-weight:600; }
.dot { display:inline-block; width:9px; height:9px; border-radius:50%; margin-right:4px; vertical-align:middle; }
.dot.g { background:#19b37b; } .dot.y { background:#f2c14e; } .dot.o { background:#ff8c42; } .dot.r { background:#f05454; } .dot.b { background:#4da3ff; }
.mini-meter { position:relative; height:8px; border-radius:999px; background:#1b2a44; overflow:hidden; margin:6px 0 3px; }
.mini-meter i { display:block; height:100%; border-radius:999px; }
.zone-ticks { display:flex; justify-content:space-between; font-size:10px; color:var(--dim); margin-top:1px; }
.zone-stack { display:flex; height:14px; border-radius:999px; overflow:hidden; background:#1b2a44; margin:8px 0 5px; }
.zone-stack i { display:block; height:100%; }
.pill { display:inline-block; padding:2px 8px; border-radius:999px; font-size:11px; background:#1b2a44; color:var(--dim); white-space:nowrap; }
.pill.green { background:rgba(25,179,123,.16); color:#48d69e; }
.pill.red { background:rgba(240,84,84,.16); color:#ff8787; }
.pill.yellow { background:rgba(242,193,78,.16); color:var(--gold); }
.pill.orange { background:rgba(255,140,66,.16); color:#ffab72; }
.stat-grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(205px,1fr)); gap:10px; }
.stat-card { background:#0d1729; border:1px solid var(--line); border-left:3px solid var(--line); border-radius:11px; padding:11px 12px; }
.stat-card.g { border-left-color:#19b37b; } .stat-card.y { border-left-color:#f2c14e; }
.stat-card.o { border-left-color:#ff8c42; } .stat-card.r { border-left-color:#f05454; } .stat-card.b { border-left-color:#4da3ff; }
.stat-top { display:flex; justify-content:space-between; gap:8px; font-size:12px; color:var(--dim); }
.stat-val { font-size:22px; font-weight:900; line-height:1.25; margin-top:2px; }
.stat-val small { font-size:12px; font-weight:500; color:var(--dim); margin-left:3px; }
.stat-sub { font-size:12px; color:var(--dim); margin-top:3px; line-height:1.5; }
.narr-grid { display:grid; grid-template-columns:1fr 1fr; gap:10px; }
.narr-card { background:#0d1729; border:1px solid var(--line); border-radius:11px; padding:12px 13px; }
.narr-card h3 { margin:0 0 8px; font-size:14px; display:flex; align-items:center; gap:6px; }
.narr-card p { margin:6px 0 0; font-size:12px; color:var(--dim); line-height:1.6; }
.narr-big { font-size:22px; font-weight:900; line-height:1.2; }
.narr-row { display:flex; justify-content:space-between; gap:8px; font-size:12px; color:var(--dim); margin-top:5px; }
.narr-row b { color:var(--txt); }
.ind-panel { display:grid; grid-template-columns:repeat(3,1fr); gap:10px; margin-bottom:12px; }
.ind-summary { background:#0d1729; border:1px solid var(--line); border-radius:11px; padding:11px 12px; }
.ind-summary h3 { margin:0 0 4px; font-size:12px; color:var(--dim); font-weight:600; }
.ind-summary .narr-big { font-size:24px; }
.heat-grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(116px,1fr)); gap:8px; }
.heat-tile { display:block; color:var(--txt); border-radius:10px; padding:9px 10px; border:1px solid var(--line); background:#0d1729; border-top:3px solid var(--line); transition:transform .12s, border-color .12s; }
.heat-tile:hover { transform:translateY(-2px); border-color:var(--gold); }
.heat-tile.g { border-top-color:#19b37b; } .heat-tile.y { border-top-color:#f2c14e; }
.heat-tile.o { border-top-color:#ff8c42; } .heat-tile.r { border-top-color:#f05454; }
.heat-name { font-size:12px; color:var(--dim); }
.heat-temp { font-size:23px; font-weight:900; line-height:1.15; }
.heat-temp small { font-size:10px; color:var(--dim); font-weight:500; margin-left:2px; }
.heat-zone { font-size:10px; margin-top:2px; color:var(--dim); }
.heat-chg { font-size:11px; margin-top:2px; }
.details-box { margin-top:10px; border-top:1px dashed var(--line); padding-top:8px; }
details summary { cursor:pointer; color:var(--blue); font-size:12px; }
details p { margin:6px 0 0; }
details.ind-detail { margin-top:7px; }
details.ind-detail summary { font-size:11px; }
.ind-action-line { font-size:12px; margin-top:7px; padding:6px 8px; border-radius:8px; background:rgba(25,179,123,.10); color:#8ce3bd; line-height:1.5; }
.ind-card.z-sell .ind-action-line { background:rgba(240,84,84,.10); color:#ffa3a3; }
.ind-card.z-hold .ind-action-line { background:rgba(242,193,78,.10); color:var(--gold); }
.ind-metrics-3 { display:grid; grid-template-columns:repeat(3,1fr); gap:6px; margin-top:7px; }
.ind-metric-box { background:#111f35; border-radius:8px; padding:6px 7px; font-size:10px; color:var(--dim); line-height:1.4; }
.ind-metric-box b { display:block; font-size:13px; color:var(--txt); margin-top:2px; }
.ind-signals { display:flex; flex-wrap:wrap; gap:4px; margin-top:7px; }
.sug-grid { display:grid; grid-template-columns:1fr 1fr; gap:9px; }
.sug-grid .sug { margin-bottom:0; }
.watch-grid { display:grid; grid-template-columns:1fr 1fr; gap:8px; padding:0; margin:0; list-style:none; }
.watch-grid li { background:#0d1729; border:1px solid var(--line); border-left:3px solid var(--gold); border-radius:9px; padding:9px 11px; font-size:13px; margin:0; }
@media (max-width:900px) { .hero { grid-template-columns:1fr 1fr; } .grid2,.grid3,.hub-grid,.narr-grid,.sug-grid,.watch-grid,.ind-panel { grid-template-columns:1fr; } .macro-grid { grid-template-columns:repeat(2,1fr); } }
@media (max-width:520px) { .hero { grid-template-columns:1fr; } h1 { font-size:21px; } .simple-hero .label { font-size:23px; } }
"""


def page(title: str, body: str, root: str = ".", active: str = "") -> str:
    def nav_link(name: str, label: str, key: str) -> str:
        cls = ' class="active"' if key == active else ""
        return f'<a href="{root}/{name}"{cls}>{label}</a>'

    nav = (
        '<div class="nav">'
        + nav_link("simple.html", "简版", "simple")
        + nav_link("detail.html", "详细版", "detail")
        + nav_link("raw.html", "原始版", "raw")
        + nav_link("index.html", "首页", "index")
        + "</div>"
    )
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{esc(title)}</title>
<style>{CSS}</style>
</head>
<body>
<div class="wrap">
<div class="topbar">
  <div class="brand">李大霄 <span>每日报告</span></div>
  {nav}
</div>
{body}
</div>
</body>
</html>
"""


# ---------- data extraction ----------

def collect(now: datetime):
    today = now.strftime("%Y-%m-%d")
    generated_at = now.strftime("%Y-%m-%d %H:%M:%S")

    pos = fetch("/api/market/position")
    good_api = fetch("/api/market-good-stocks")
    broken = fetch("/api/market/broken-net")
    margin = fetch("/api/market/margin")
    sent = fetch("/api/market/sentiment-heat")
    macro = fetch("/api/market/macro")
    indflow = fetch("/api/market/industry-flow")
    ind_etf = fetch("/api/market/industry-etf")
    obs = fetch("/api/market/observer")
    rescue = fetch("/api/rescue")
    dash = (fetch("/api/dash") or {}).get("data") or {}
    idxpe = fetch("/api/index-pe")
    etf = fetch("/api/market/etf-flow")
    brp = fetch("/api/market/bond-risk-premium")

    # previous snapshot for count changes
    prev_snap = None
    if DATA.exists():
        for p in sorted(DATA.glob("*.json"), reverse=True):
            if p.stem != today:
                try:
                    prev_snap = json.loads(p.read_text(encoding="utf-8"))
                    break
                except Exception:  # noqa: BLE001
                    pass

    temp = pos.get("temp")
    zone = pos.get("zone") or "—"
    hs_close = pos.get("index_close")
    ps = pos.get("series") or {}
    closes = ps.get("close") or []
    temps = ps.get("temp") or []
    hs_prev_close = closes[-2] if len(closes) >= 2 else None
    hs_day_chg = ((hs_close / hs_prev_close - 1) * 100) if (is_num(hs_close) and is_num(hs_prev_close) and hs_prev_close) else None
    temp_prev = pos.get("temp_prev")
    temp_20d_ago = pos.get("temp_20d_ago")
    temp_delta = (temp - temp_prev) if (is_num(temp) and is_num(temp_prev)) else None
    temp_20d_delta = (temp - temp_20d_ago) if (is_num(temp) and is_num(temp_20d_ago)) else None

    # good stocks
    good_all = [g for g in (good_api.get("good") or []) if not g.get("removed")]
    good_temps = [g for g in good_all if is_num(g.get("temp"))]
    low_temp = sorted([g for g in good_temps if g["temp"] <= 25], key=lambda x: (x["temp"], -(x.get("div") or 0)))

    # broken net
    broken_stocks = broken.get("stocks") or []
    steady = [
        s for s in broken_stocks
        if "盈利稳健" in (s.get("status") or "") and "分红稳定" in (s.get("status") or "")
    ]
    steady.sort(key=lambda s: (-(s.get("score") or 0), -(s.get("quality") or 0)))
    deep_broken = [s for s in broken_stocks if (s.get("focus_level") or 0) >= 3]

    # industry flow
    flow_series = [s for s in (indflow.get("series") or []) if is_num(s.get("current"))]
    flow_series.sort(key=lambda s: s["current"], reverse=True)
    inflow = [s for s in flow_series if s["current"] > 0]
    outflow = sorted([s for s in flow_series if s["current"] < 0], key=lambda s: s["current"])
    flow_max_abs = max([abs(s["current"]) for s in flow_series] or [1.0]) or 1.0

    # industry sectors (23 industry ETFs, Daxiao temperature + daily fund flow)
    flow_lookup = {s.get("name"): s.get("current") for s in flow_series if s.get("name")}
    for alias, target in [("通信设备", "通信"), ("化学制药", "医药生物"), ("计算机", "软件")]:
        if target not in flow_lookup and alias in flow_lookup:
            flow_lookup[target] = flow_lookup[alias]
    prev_ind = {}
    for item in (prev_snap or {}).get("industries") or []:
        if item.get("industry"):
            prev_ind[item["industry"]] = item
    industries = []
    for row in ind_etf.get("rows") or []:
        name = row.get("industry") or ""
        p = prev_ind.get(name) or {}
        ptemp = p.get("temp")
        pzone = p.get("zone")
        r = dict(row)
        r["flow_yi"] = flow_lookup.get(name)
        r["prev_temp"] = ptemp
        r["temp_delta"] = (row.get("temp") - ptemp) if (is_num(row.get("temp")) and is_num(ptemp)) else None
        r["prev_zone"] = pzone
        r["zone_changed"] = bool(pzone and row.get("zone") and pzone != row.get("zone"))
        r["action"], r["action_cls"] = industry_action(r)
        r["comment"] = industry_comment(r)
        industries.append(r)
    industries.sort(key=lambda x: (x.get("temp") if is_num(x.get("temp")) else 999, x.get("industry") or ""))
    industry_zones = ind_etf.get("zones") or {}
    industry_meta = {
        "count": ind_etf.get("industry_count") or len(industries),
        "avg_temp": ind_etf.get("avg_temp"),
        "baby_count": ind_etf.get("baby_count"),
        "zones": industry_zones,
        "updated": ind_etf.get("updated"),
        "scale_date": ind_etf.get("scale_date"),
        "total_scale_yi": ind_etf.get("total_scale_yi"),
    }
    ind_low = [r for r in industries if is_num(r.get("temp")) and r.get("action_cls") == "buy"]
    ind_mid = [r for r in industries if r.get("action_cls") in ("watch", "hold", "warn")]
    ind_high = [r for r in industries if r.get("action_cls") == "sell"]
    ind_inflow = [r for r in industries if is_num(r.get("flow_yi")) and r.get("flow_yi") > 0]

    # macro with MoM changes
    want_macro = [
        ("制造业PMI", "🏭"), ("非制造业商务活动指数", "🛎️"), ("GDP当季同比", "📈"),
        ("房地产开发投资累计同比", "🏗️"), ("社零总额同比", "🛒"), ("CPI同比", "🧺"),
        ("PPI同比", "⚙️"), ("固定资产投资累计同比", "🧱"), ("全国城镇调查失业率", "👥"),
    ]
    by_name = {ind.get("name"): ind for ind in (macro.get("indicators") or [])}
    macro_rows = []
    for name, icon in want_macro:
        ind = by_name.get(name)
        if not ind:
            continue
        period, value, prev_value = last_macro(ind, 2)
        unit = "" if ("PMI" in name or "非制造业" in name) else (ind.get("unit") or "")
        delta = (value - prev_value) if (is_num(value) and is_num(prev_value)) else None
        macro_rows.append({
            "name": name, "icon": icon, "value": value, "prev": prev_value,
            "delta": delta, "unit": unit, "period": period or "",
            "bright": ("PMI" in name or "非制造业" in name) and is_num(value),
        })

    # market changes
    sh = obs or {}
    periods = {p.get("key"): p for p in (sh.get("periods") or [])}
    amount_trend = sh.get("amount_trend") or {}
    amt_dates = amount_trend.get("dates") or []
    amt_vals = [v for v in (amount_trend.get("amount") or []) if is_num(v)]
    amount_now_w = amt_vals[-1] if amt_vals else None
    amount_prev_w = amt_vals[-2] if len(amt_vals) >= 2 else None
    amount_chg_pct = ((amount_now_w / amount_prev_w - 1) * 100) if (is_num(amount_now_w) and is_num(amount_prev_w) and amount_prev_w) else None

    m_dates = margin.get("dates") or []
    fin_bal = margin.get("fin_balance") or []
    total_bal = margin.get("total") or []
    margin_prev_total = total_bal[-2] if len(total_bal) >= 2 and is_num(total_bal[-2]) else None
    margin_delta = (margin.get("total_yi") - margin_prev_total) if (is_num(margin.get("total_yi")) and is_num(margin_prev_total)) else None
    fin_year_chg = (fin_bal[-1] - fin_bal[-252]) if (len(fin_bal) >= 252 and is_num(fin_bal[-1]) and is_num(fin_bal[-252])) else None
    fin_prev = fin_bal[-2] if len(fin_bal) >= 2 and is_num(fin_bal[-2]) else None
    fin_delta = (margin.get("fin_balance_yi") - fin_prev) if (is_num(margin.get("fin_balance_yi")) and is_num(fin_prev)) else None

    # sentiment history
    sent_series = {}
    for s in sent.get("series") or []:
        if s.get("key"):
            sent_series[s["key"]] = [v for v in (s.get("values") or []) if is_num(v)]
    sent_hist = sent_series.get("composite") or []
    sent_current = sent.get("current") or {}
    sent_prev = sent_hist[-2] if len(sent_hist) >= 2 else None
    sent_delta = (sent_current.get("value") - sent_prev) if (is_num(sent_current.get("value")) and is_num(sent_prev)) else None
    sent_3m_ago = sent_hist[-4] if len(sent_hist) >= 4 else None
    sent_3m_delta = (sent_current.get("value") - sent_3m_ago) if (is_num(sent_current.get("value")) and is_num(sent_3m_ago)) else None

    # streak of PMI below 50
    pmi_ind = by_name.get("制造业PMI")
    pmi_below_streak = None
    if pmi_ind:
        pmi_vals = [v for _, v in sorted((pmi_ind.get("series") or {}).items()) if is_num(v)]
        pmi_below_streak = 0
        for v in reversed(pmi_vals):
            if v < 50:
                pmi_below_streak += 1
            else:
                break

    prev_good_count = (prev_snap or {}).get("good_count")
    prev_low_count = (prev_snap or {}).get("good_low_count")
    prev_broken_count = (prev_snap or {}).get("broken_count")
    prev_steady_count = (prev_snap or {}).get("broken_steady_count")

    f = {
        "date": today, "generated_at": generated_at,
        "pos": pos, "observer": sh, "dash": dash, "margin": margin, "sent": sent,
        "rescue": rescue, "etf": etf, "brp": brp, "idxpe": idxpe,
        "macro": macro_rows,
        "good_count": len(good_all), "good_low_count": len(low_temp), "good_low": low_temp[:12],
        "good_low_pct": (len(low_temp) / len(good_all) * 100) if good_all else None,
        "broken_count": broken.get("count") or len(broken_stocks),
        "broken_steady_count": len(steady), "broken_steady": steady[:10],
        "broken_steady_pct": (len(steady) / len(broken_stocks) * 100) if broken_stocks else None,
        "deep_broken_count": len(deep_broken),
        "inflow": inflow[:8], "outflow": outflow[:6], "flow_total": len(flow_series),
        "flow_inflow_count": len(inflow), "flow_max_abs": flow_max_abs,
        "industries": industries, "industry_meta": industry_meta,
        "ind_low": ind_low, "ind_mid": ind_mid, "ind_high": ind_high, "ind_inflow": ind_inflow,
        "temp": temp, "zone": zone, "tone": "buy",
        "changes": {
            "temp_delta": temp_delta, "temp_20d_delta": temp_20d_delta, "temp_prev": temp_prev,
            "hs_prev_close": hs_prev_close, "hs_day_chg": hs_day_chg,
            "amount_now_w": amount_now_w, "amount_prev_w": amount_prev_w, "amount_chg_pct": amount_chg_pct,
            "margin_prev_total": margin_prev_total, "margin_delta": margin_delta,
            "fin_delta": fin_delta, "fin_year_chg": fin_year_chg,
            "sent_prev": sent_prev, "sent_delta": sent_delta,
            "sent_3m_ago": sent_3m_ago, "sent_3m_delta": sent_3m_delta,
            "prev_good_count": prev_good_count, "prev_low_count": prev_low_count,
            "prev_broken_count": prev_broken_count, "prev_steady_count": prev_steady_count,
            "good_delta": (len(good_all) - prev_good_count) if (is_num(prev_good_count)) else None,
            "low_delta": (len(low_temp) - prev_low_count) if (is_num(prev_low_count)) else None,
            "broken_delta": ((broken.get("count") or len(broken_stocks)) - prev_broken_count) if is_num(prev_broken_count) else None,
            "steady_delta": (len(steady) - prev_steady_count) if is_num(prev_steady_count) else None,
            "pmi_below_streak": pmi_below_streak,
            "prev_snapshot": bool(prev_snap),
        },
    }

    # stance by temperature
    if is_num(temp):
        if temp < 20:
            f["stance"], f["tone"] = "极度低估区 · 分批布局", "buy"
        elif temp < 40:
            f["stance"], f["tone"] = "偏冷区 · 防守反击、分批", "buy"
        elif temp < 60:
            f["stance"], f["tone"] = "中性区 · 均衡配置", "mid"
        elif temp < 80:
            f["stance"], f["tone"] = "偏热区 · 谨慎控仓", "warn"
        else:
            f["stance"], f["tone"] = "过热区 · 风险优先", "hot"
    else:
        f["stance"], f["tone"] = "数据不足 · 观望", "mid"

    f["summary"] = build_summary(f)
    f["plan"] = build_plan(f)
    f["suggestions"] = build_suggestions(f)
    f["narratives"] = build_narratives(f)
    f["record"] = build_record(f)
    return f


def build_summary(f):
    c = f["changes"]
    temp, zone = f["temp"], f["zone"]
    pos, sh, margin, sent = f["pos"], f["observer"], f["margin"], f["sent"]
    sent_cur = sent.get("current") or {}
    pmi = next((x["value"] for x in f["macro"] if x["name"] == "制造业PMI"), None)
    rescue = f["rescue"]
    return (
        f"大霄温度 {plain(temp, 1)}（{zone}，较前值 {signed(c['temp_delta'], 1)}），"
        f"沪深300 {num(pos.get('index_close'), 2)}（日 {spct(c['hs_day_chg'], 2)}%，20日 {spct(pos.get('index_chg_20d'), 2)}%）；"
        f"上证指数 {num(sh.get('index_close'), 2)}（日 {spct(sh.get('index_chg'), 2)}%），MA850 偏离 {spct(sh.get('dev850'), 1)}%，近10年分位 {plain(sh.get('centile10y'), 1)}%；"
        f"两市成交 {plain((sh.get('amount_yi') or 0) / 10000, 2)} 万亿（较前日 {spct(c['amount_chg_pct'], 2)}%）；"
        f"两融余额 {num(margin.get('total_yi'), 2)} 亿（{'超过' if margin.get('daxiao_exceeded') else '低于'} 2 万亿大霄线，较前日 {signed(c['margin_delta'], 2)} 亿）；"
        f"情绪过热 {plain(sent_cur.get('value'), 1)}（{sent_cur.get('zone') or '—'}，较上月 {signed(c['sent_delta'], 1)}）；"
        f"制造业PMI {plain(pmi, 1)}。"
        f"救市进度处于第{rescue.get('current_step')}步「{rescue.get('current_step_name')}」。"
        f"规则化标签：{f['stance']}。"
    )


def build_plan(f):
    c = f["changes"]
    temp, zone = f["temp"], f["zone"]
    pos, margin, sent, etf = f["pos"], f["margin"], f["sent"], f["etf"]
    sent_cur = sent.get("current") or {}
    hs = pos.get("index_close")
    sh = f["observer"]

    if is_num(temp) and temp < 20:
        headline = "极度低估区间：可按纪律加速分批，但保留现金"
        action1 = f"温度 {plain(temp, 1)} 已进入 20 以下，按计划提高定投/分批额度，仍分 4–6 批执行，不一次性满仓。"
    elif is_num(temp) and temp < 40:
        headline = "偏冷区间：分批不追高，留现金、不加杠杆"
        action1 = f"温度 {plain(temp, 1)}（{zone}）仍在偏冷区，按计划小额定投/分批买入宽基；若继续跌破 30/20 再提高力度。"
    elif is_num(temp) and temp < 60:
        headline = "中性区间：均衡持有，等极端位置再加码"
        action1 = f"温度 {plain(temp, 1)}（{zone}）处于中性区，维持现有仓位与定投节奏，不追涨杀跌。"
    elif is_num(temp) and temp < 80:
        headline = "偏热区间：控制仓位，停止追高"
        action1 = f"温度 {plain(temp, 1)}（{zone}）偏热，暂停加仓/定投减半，反弹分批锁定收益。"
    else:
        headline = "过热区间：防守优先，降低权益敞口"
        action1 = f"温度 {plain(temp, 1)}（{zone}）过热，停止加仓并逐步降低仓位，保留现金。"
    _ = headline  # using local

    action2 = (
        f"选股只做双重过滤：好股票 {f['good_count']} 只中温度≤25 仅 {f['good_low_count']} 只；"
        f"破净 {f['broken_count']} 只中「盈利稳健+分红稳定」仅 {f['broken_steady_count']} 只，优先这两类名单。"
    )
    margin_txt = (
        f"两融余额 {num(margin.get('total_yi'), 0)} 亿（{'超' if margin.get('daxiao_exceeded') else '低于'} 2 万亿线），"
        f"情绪 {plain(sent_cur.get('value'), 1)} 较上月 {signed(c['sent_delta'], 1)}"
    )
    leverage_ok = not margin.get("daxiao_exceeded") and (not is_num(sent_cur.get("value")) or sent_cur.get("value") < 80)
    if leverage_ok:
        action3 = f"杠杆与情绪尚未极端：{margin_txt}，可按计划执行但别追涨。"
    else:
        action3 = f"杠杆/情绪不低：{margin_txt}；不加两融杠杆，反弹不追高。"

    watch = [
        f"大霄温度：当前 {plain(temp, 1)}，向上看 40 分界、向下看 30/20 加码阈值",
        f"量能：当前两市成交 {plain((sh.get('amount_yi') or 0) / 10000, 2)} 万亿（较前日 {spct(c['amount_chg_pct'], 2)}%），能否重回放量",
        f"两融：当前 {num(margin.get('total_yi'), 0)} 亿，是否持续回落还是重新扩张",
        f"行业资金：今日 {f['flow_inflow_count']}/{f['flow_total']} 个行业净流入，看能否扩散到更多板块",
        f"基本面：制造业PMI {plain(next((x['value'] for x in f['macro'] if x['name'] == '制造业PMI'), None), 1)} 能否回到 50 上方；救市第 {f['rescue'].get('current_step')} 步进展",
    ]
    do = [action1, action2, action3]
    dont = [
        "不一次性满仓、不追涨杀跌，分批执行。",
        "不加杠杆、不借钱炒股"
        + ("（两融已超 2 万亿大霄线）" if margin.get("daxiao_exceeded") else "")
        + "。",
        "不因“破净/高股息”单独买入：破净股中仅 "
        f"{f['broken_steady_count']}/{f['broken_count']} 只盈利稳健+分红稳定，防价值陷阱。",
    ]
    return {"headline": headline, "do": do, "dont": dont, "watch": watch, "hs": hs}


def build_suggestions(f):
    c = f["changes"]
    temp, zone = f["temp"], f["zone"]
    pos, margin, sent, sh = f["pos"], f["margin"], f["sent"], f["observer"]
    sent_cur = sent.get("current") or {}
    pmi = next((x["value"] for x in f["macro"] if x["name"] == "制造业PMI"), None)
    pmi_streak = c.get("pmi_below_streak")
    out = []

    # 1 position / temperature
    if is_num(temp):
        if temp < 20:
            t = f"温度 {plain(temp, 1)} 处于 20 以下的极度低估区，按纪律可加速分批，但单批不超过计划额度，保留现金应对继续下跌。"
        elif temp < 40:
            t = f"温度 {plain(temp, 1)}（{zone}）处于 20–40 的偏冷区，适合分批布局而非一次性满仓；温度继续下探可提高定投额，回升到 40 以上则放缓。"
        elif temp < 60:
            t = f"温度 {plain(temp, 1)}（{zone}）处于 40–60 中性区，估值没有极端优势，维持均衡仓位，把加码留给更冷的位置。"
        elif temp < 80:
            t = f"温度 {plain(temp, 1)}（{zone}）处于 60–80 偏热区，建议控制仓位、停止追高，反弹分批兑现部分收益。"
        else:
            t = f"温度 {plain(temp, 1)}（{zone}）高于 80，进入过热区，以防守和降低风险敞口为主。"
        out.append({"icon": "🌡️", "title": "仓位节奏：按温度分批", "text": t})

    # 2 valuation divergence
    dash = f["dash"]
    brp = (f["brp"].get("meta") or {})
    out.append({
        "icon": "🧮", "title": "估值：中性偏结构性高估，别把“便宜”当全面便宜",
        "text": (
            f"沪深300 PE {plain(dash.get('hs300PE'), 2)}，历史分位 {plain(dash.get('peCentile'), 1)}%，股息率 {plain(dash.get('divYield'), 2)}%；"
            f"股债利差 {pct((brp.get('last_spread') or 0) * 100, 2)}。但上证指数近10年分位 {plain(sh.get('centile10y'), 1)}%（{sh.get('centile_zone')}），"
            f"与温度指标出现分化，操作上不追高、只做低吸。"
        ),
    })

    # 3 leverage/sentiment
    sent_text = f"情绪过热 {plain(sent_cur.get('value'), 1)}（{sent_cur.get('zone')}），较上月 {signed(c['sent_delta'], 1)}"
    if is_num(c.get("sent_3m_delta")):
        sent_text += f"，较3个月前 {signed(c['sent_3m_delta'], 1)}"
    fin_year = c.get("fin_year_chg")
    fin_year_txt = f"；近一年融资余额变化 {plain(fin_year, 0)} 亿" if is_num(fin_year) else ""
    lev_text = (
        f"两融余额 {num(margin.get('total_yi'), 2)} 亿（{'已超过' if margin.get('daxiao_exceeded') else '低于'} 2 万亿大霄线），"
        f"融资余额 {num(margin.get('fin_balance_yi'), 2)} 亿，融资净买入 {signed(margin.get('fin_net_buy_yi'), 2)} 亿{fin_year_txt}。{sent_text}。"
        "结论：不用杠杆放大波动，反弹不追高；若两融重新快速扩张且情绪冲高，反而要减仓。"
    )
    out.append({"icon": "⚖️", "title": "杠杆与情绪：不加杠杆，防冲高回落", "text": lev_text})

    # 4 sector flow
    inflow_names = "、".join(x.get("name", "") for x in f["inflow"][:4]) or "无"
    outflow_names = "、".join(x.get("name", "") for x in f["outflow"][:3]) or "无"
    out.append({
        "icon": "🧭", "title": "资金结构：只看持续流入，不逆势抄流出",
        "text": (
            f"今日 {f['flow_inflow_count']}/{f['flow_total']} 个行业资金净流入，集中在 {inflow_names}；"
            f"流出前列为 {outflow_names}。资金集中说明仍是存量博弈，关注流入方向能否连续 2–3 日扩散，"
            "不因单日流入追高，也不逆势抄持续流出板块。"
        ),
    })

    # 5 fundamentals/policy
    try:
        pmi_int = f"{pmi:.1f}"
    except Exception:  # noqa: BLE001
        pmi_int = "—"
    streak_txt = f"已连续 {pmi_streak} 个月低于 50" if is_num(pmi_streak) and pmi_streak > 0 else "在 50 附近"
    out.append({
        "icon": "🏛️", "title": "基本面与政策：等盈利确认，靠政策托底",
        "text": (
            f"制造业PMI {pmi_int}（{streak_txt}），房地产开发投资累计同比 "
            f"{plain(next((x['value'] for x in f['macro'] if x['name'] == '房地产开发投资累计同比'), None), 1)}%。"
            f"救市处于第 {f['rescue'].get('current_step')} 步「{f['rescue'].get('current_step_name')}」，前四步已落地，第5步部分落地。"
            "政策托底降低系统性风险，但市场上行仍需基本面/盈利确认，仓位和节奏都要留有余地。"
        ),
    })

    # 6 industry sectors
    meta = f.get("industry_meta") or {}
    low = f.get("ind_low") or []
    high = f.get("ind_high") or []
    low_names = "、".join(f"{x.get('industry')}（{plain(x.get('temp'), 1)}）" for x in low[:8]) or "无"
    high_names = "、".join(f"{x.get('industry')}（{plain(x.get('temp'), 1)}）" for x in high) or "无"
    out.append({
        "icon": "🏭", "title": "行业板块：低估分批、高位不追",
        "text": (
            f"{meta.get('count', len(f.get('industries') or []))} 个行业 ETF 平均温度 {plain(meta.get('avg_temp'), 1)}，"
            f"钻石底区 {((meta.get('zones') or {}).get('钻石底区', 0))} 个、合理区 {((meta.get('zones') or {}).get('合理区', 0))} 个、地球顶区 {((meta.get('zones') or {}).get('地球顶区', 0))} 个。"
            f"低估操作区集中在 {low_names}；高位区为 {high_names}。"
            "优先从低温度、低估值分位且有资金配合的行业 ETF 中分批配置；高位板块不追高、反弹分批兑现。"
            "单日资金流只作参考，需连续 2–3 日观察扩散，不因单日流入追高。"
        ),
    })

    # 7 stock selection
    out.append({
        "icon": "🔎", "title": "选股池：少而精，避开价值陷阱",
        "text": (
            f"好股票 {f['good_count']} 只，其中温度≤25 仅 {f['good_low_count']} 只（{plain(f['good_low_pct'], 1)}%）；"
            f"破净股 {f['broken_count']} 只，其中「盈利稳健/分红稳定」仅 {f['broken_steady_count']} 只（{plain(f['broken_steady_pct'], 1)}%），"
            f"深度破净 {f['deep_broken_count']} 只。分散配置于名单内标的，避免只因为“破净/高股息”买入基本面差的个股。"
        ),
    })
    return out


def build_narratives(f):
    c = f["changes"]
    temp = f["temp"]
    pos, sh, margin, sent = f["pos"], f["observer"], f["margin"], f["sent"]
    sent_cur = sent.get("current") or {}
    dash = f["dash"]
    brp = f["brp"].get("meta") or {}
    pmi = next((x["value"] for x in f["macro"] if x["name"] == "制造业PMI"), None)

    s1 = (
        f"<p class='para'><b>温度与估值：</b>大霄温度 {plain(temp, 1)}（{f['zone']}），较前值 {signed(c['temp_delta'], 1)}、较20个交易日前 {signed(c['temp_20d_delta'], 1)}；"
        f"沪深300 PE {plain(dash.get('hs300PE'), 2)}，历史分位 {plain(dash.get('peCentile'), 1)}%，股息率 {plain(dash.get('divYield'), 2)}%，"
        f"股债利差 {pct((brp.get('last_spread') or 0) * 100, 2)}。沪深300估值温度偏冷，"
        f"但上证指数近10年分位 {plain(sh.get('centile10y'), 1)}%（{sh.get('centile_zone')}），指数位置并不低，说明结构分化明显，不能简单认为全面便宜。</p>"
    )
    s2 = (
        f"<p class='para'><b>情绪与杠杆：</b>情绪过热 {plain(sent_cur.get('value'), 1)}（{sent_cur.get('zone')}），较上月 {signed(c['sent_delta'], 1)}；"
        f"新开户分位 {plain(sent_cur.get('acct'), 1)}，两融分位 {plain(sent_cur.get('margin'), 1)}（数据月份 {esc(sent.get('as_of'))}）。"
        f"两融余额 {num(margin.get('total_yi'), 2)} 亿，较前日 {signed(c['margin_delta'], 2)} 亿；融资余额 {num(margin.get('fin_balance_yi'), 2)} 亿，"
        f"融资净买入 {signed(margin.get('fin_net_buy_yi'), 2)} 亿；近一年融资余额变化 {plain(c.get('fin_year_chg'), 0)} 亿。"
        f"杠杆总量仍在 2 万亿大霄线上方，但未继续快速扩张。</p>"
    )
    etf = f["etf"]
    s3 = (
        f"<p class='para'><b>量能与资金：</b>两市成交 {num(sh.get('amount_yi'), 0)} 亿（{plain((sh.get('amount_yi') or 0) / 10000, 2)} 万亿），"
        f"较前日 {spct(c['amount_chg_pct'], 2)}%；上证日涨跌 {spct(sh.get('index_chg'), 2)}%，"
        f"周 {spct((sh.get('periods') and next((p.get('chg') for p in sh.get('periods') if p.get('key') == 'week'), None)), 2)}%，"
        f"月 {spct(next((p.get('chg') for p in sh.get('periods') or [] if p.get('key') == 'month'), None), 2)}%。"
        f"ETF 总成交 {num(etf.get('total_amount_yi'), 1)} 亿，净流入估算 {signed(etf.get('total_net_est_yi'), 2)} 亿，"
        f"宽基净流入 {signed(etf.get('wide_net_yi'), 2)} 亿。行业资金 {f['flow_inflow_count']}/{f['flow_total']} 净流入，"
        f"集中在 {'、'.join(x.get('name', '') for x in f['inflow'][:4]) or '无'}，流出居前 {'、'.join(x.get('name', '') for x in f['outflow'][:3]) or '无'}，"
        "属于缩量、结构性存量博弈。</p>"
    )
    s4 = (
        f"<p class='para'><b>选股池：</b>好股票 {f['good_count']} 只，温度≤25 仅 {f['good_low_count']} 只（{plain(f['good_low_pct'], 1)}%）；"
        f"破净 {f['broken_count']} 只，其中盈利稳健+分红稳定仅 {f['broken_steady_count']} 只（{plain(f['broken_steady_pct'], 1)}%），深度破净 {f['deep_broken_count']} 只。"
        "便宜标的很多，但真正“低估值+稳健盈利+稳定分红”的很少，选股要双重过滤，避免价值陷阱。</p>"
    )
    pmi_streak = c.get("pmi_below_streak")
    streak_txt = f"，已连续 {pmi_streak} 个月低于荣枯线" if is_num(pmi_streak) and pmi_streak > 0 else ""
    s5 = (
        f"<p class='para'><b>宏观与政策：</b>制造业PMI {plain(pmi, 1)}{streak_txt}；非制造业 {plain(next((x['value'] for x in f['macro'] if x['name'] == '非制造业商务活动指数'), None), 1)}；"
        f"GDP 当季同比 {plain(next((x['value'] for x in f['macro'] if x['name'] == 'GDP当季同比'), None), 1)}%；"
        f"房地产开发投资累计同比 {plain(next((x['value'] for x in f['macro'] if x['name'] == '房地产开发投资累计同比'), None), 1)}%；"
        f"社零 {plain(next((x['value'] for x in f['macro'] if x['name'] == '社零总额同比'), None), 1)}%。"
        f"救市进度第 {f['rescue'].get('current_step')} 步「{f['rescue'].get('current_step_name')}」：{f['rescue'].get('overall')}</p>"
    )
    return "".join([s1, s2, s3, s4, s5])


def build_record(f):
    c = f["changes"]
    pos, sh = f["pos"], f["observer"]
    sent_cur = f["sent"].get("current") or {}
    pmi = next((x["value"] for x in f["macro"] if x["name"] == "制造业PMI"), None)
    return {
        "date": f["date"], "generated_at": f["generated_at"],
        "temp": f["temp"], "zone": f["zone"], "stance": f["stance"], "summary": f["summary"],
        "hs300_close": pos.get("index_close"), "hs300_day_chg": c.get("hs_day_chg"),
        "sh_close": sh.get("index_close"), "sh_chg": sh.get("index_chg"),
        "amount_yi": sh.get("amount_yi"), "amount_chg_pct": c.get("amount_chg_pct"),
        "margin_total_yi": f["margin"].get("total_yi"), "margin_delta": c.get("margin_delta"),
        "fin_balance_yi": f["margin"].get("fin_balance_yi"), "fin_year_chg": c.get("fin_year_chg"),
        "sentiment_heat": sent_cur.get("value"), "sentiment_zone": sent_cur.get("zone"),
        "sentiment_delta": c.get("sent_delta"), "pmi": pmi,
        "good_count": f["good_count"], "good_low_count": f["good_low_count"],
        "broken_count": f["broken_count"], "broken_steady_count": f["broken_steady_count"],
        "inflow_count": f["flow_inflow_count"], "flow_total": f["flow_total"],
        "industries": [
            {
                "industry": r.get("industry"), "temp": r.get("temp"), "zone": r.get("zone"),
                "flow_yi": r.get("flow_yi"), "ret_1y": r.get("ret_1y"), "centile": r.get("centile"),
                "action_cls": r.get("action_cls"),
            }
            for r in f["industries"]
        ],
        "rescue_step": f["rescue"].get("current_step"), "rescue_step_name": f["rescue"].get("current_step_name"),
        "plan_headline": f["plan"]["headline"], "plan_do": f["plan"]["do"], "plan_dont": f["plan"]["dont"],
    }


# ---------- shared fragments ----------

def delta_cls(v):
    if not is_num(v):
        return ""
    return "delta-up" if v > 0 else ("delta-down" if v < 0 else "")


def flow_bars(items, max_abs, cls):
    out = ""
    for x in items:
        v = x.get("current") or 0
        w = clamp(abs(v) / max_abs * 100, 2, 100)
        color = "#f05454" if v >= 0 else "#19b37b"
        out += (
            f'<div class="flow-row"><div class="flow-name">{esc(x.get("name"))}</div>'
            f'<div class="flow-track"><i style="width:{w:.1f}%;background:{color}"></i></div>'
            f'<div class="flow-val {cls}">{signed(v, 2)}亿</div></div>'
        )
    return out or '<div class="hint">—</div>'


def industry_overview_text(f):
    meta = f.get("industry_meta") or {}
    zones = meta.get("zones") or {}
    low = f.get("ind_low") or []
    high = f.get("ind_high") or []
    low_names = "、".join(f"{x.get('industry')}（{plain(x.get('temp'), 1)}）" for x in low) or "无"
    high_names = "、".join(f"{x.get('industry')}（{plain(x.get('temp'), 1)}）" for x in high) or "无"
    inflow_names = "、".join(x.get("industry") for x in f.get("ind_inflow") or []) or "无"
    return (
        f"共 {meta.get('count')} 个行业 ETF，平均温度 {plain(meta.get('avg_temp'), 1)}；"
        f"钻石底区 {zones.get('钻石底区', 0)} 个、合理区 {zones.get('合理区', 0)} 个、地球顶区 {zones.get('地球顶区', 0)} 个，"
        f"贴合婴儿底 {meta.get('baby_count', 0)} 个。"
        f"温度处于低估操作区：{low_names}；高位区：{high_names}。"
        f"当日有资金流映射且净流入的行业：{inflow_names}。"
    )


def industry_cards(f, show_comment: bool = False):
    short_action = {
        "buy": "低估分批：可按纪律分批关注，回踩加码、不追高",
        "watch": "观察低吸：位置偏低但未到极端，等回踩确认",
        "hold": "均衡持有：估值合理，等更冷或更热再调整",
        "sell": "高位不追：历史高位区，反弹分批兑现、不追高",
        "warn": "偏热控仓：控制仓位，谨慎追高",
    }
    out = ""
    for r in f.get("industries") or []:
        temp = r.get("temp")
        tnow = clamp(temp)
        tcol = temp_color(temp)
        zcls = r.get("zone_cls") or ""
        zone = r.get("zone") or "—"
        acls = r.get("action_cls") or ""
        cls = "z-buy" if acls == "buy" else ("z-sell" if acls == "sell" else ("z-hold" if acls in ("hold", "watch") else ""))
        zone_tag = "buy" if zcls == "b-buy" else ("sell" if zcls == "b-sell" else "gold")
        action_tag = "buy" if acls == "buy" else ("sell" if acls == "sell" else ("gold" if acls in ("hold", "watch") else ""))
        flow = r.get("flow_yi")
        if is_num(flow):
            flow_html = f'<b class="{"pos" if flow > 0 else "neg" if flow < 0 else ""}">{signed(flow, 2)} 亿</b>'
        else:
            flow_html = "<b>—</b>"
        if is_num(r.get("temp_delta")):
            delta_txt = f'<b class="{delta_cls(r.get("temp_delta"))}">{signed(r.get("temp_delta"), 1)}</b>'
        else:
            delta_txt = "<b>—</b>"
        cent = r.get("centile")
        ret = r.get("ret_1y")
        chg = r.get("chg_pct")
        ret_cls = "pos" if is_num(ret) and ret > 0 else ("neg" if is_num(ret) and ret < 0 else "")
        chg_cls = "pos" if is_num(chg) and chg > 0 else ("neg" if is_num(chg) and chg < 0 else "")
        sig_html = []
        def sig_pill(label, val, good_words, bad_words):
            if not val:
                return ""
            pcls = "green" if val in good_words else ("red" if val in bad_words else "")
            return f'<span class="pill {pcls}">{esc(label)} {esc(val)}</span>'
        sig_html.append(sig_pill("产业资本", r.get("cap"), ("增持",), ("减持",)))
        sig_html.append(sig_pill("汇金", r.get("huijin"), ("入场",), ()))
        sig_html.append(sig_pill("社保", r.get("social"), ("入场",), ()))
        sig_html.append(sig_pill("情绪", r.get("emo"), ("极度恐惧", "偏冷"), ("偏热", "极度贪婪")))
        if r.get("baby"):
            bcls = "green" if "贴合" in r.get("baby") else ""
            sig_html.append(f'<span class="pill {bcls}">{esc(r.get("baby"))}</span>')
        comment_html = ""
        if show_comment and r.get("comment"):
            comment_html = (
                f'<details class="ind-detail"><summary>展开完整解读</summary>'
                f'<p class="ind-comment">{esc(r.get("comment"))}</p></details>'
            )
        out += (
            f'<div class="ind-card {cls}" id="ind-{esc(r.get("code") or r.get("industry"))}">'
            f'<div class="ind-top"><div><div class="ind-name">{esc(r.get("industry"))}</div>'
            f'<div class="ind-etf">{esc(r.get("name") or "行业ETF")} {esc(r.get("code") or "")} · 规模 {num(r.get("scale_yi"), 1)} 亿</div></div>'
            f'<div class="ind-temp" style="color:{tcol}">{plain(temp, 1)}<small>温度</small></div></div>'
            f'<div class="ind-chips"><span class="tag {zone_tag}">{esc(zone)}</span>'
            f'<span class="tag {action_tag}">{esc(r.get("action"))}</span>'
            + (f'<span class="tag">{esc(r.get("baby"))}</span>' if r.get("baby") else "")
            + f'</div><div class="ind-bar"><i style="width:{tnow:.1f}%;background:{tcol}"></i></div>'
            f'<div class="ind-metrics-3">'
            f'<div class="ind-metric-box">估值分位<b style="color:{val_color(cent)}">{plain(cent, 1)}%</b></div>'
            f'<div class="ind-metric-box">近1年<b class="{ret_cls}">{spct(ret, 1)}%</b></div>'
            f'<div class="ind-metric-box">距低点<b>{spct(r.get("pct_from_low"), 1)}%</b></div>'
            f'<div class="ind-metric-box">当日涨跌<b class="{chg_cls}">{spct(chg, 2)}%</b></div>'
            f'<div class="ind-metric-box">今日资金{flow_html}</div>'
            f'<div class="ind-metric-box">温度较上日{delta_txt}</div>'
            f'</div>'
            + (f'<div class="ind-signals">{"".join(sig_html)}</div>' if any(sig_html) else "")
            + f'<div class="ind-action-line">{esc(short_action.get(acls, r.get("action") or "保持观察"))}</div>'
            + comment_html
            + '</div>'
        )
    return out or '<div class="hint">暂无行业数据</div>'


def industry_rows(f):
    rows = ""
    for r in f.get("industries") or []:
        flow = r.get("flow_yi")
        flow_txt = f'<span class="{"pos" if flow > 0 else "neg" if flow < 0 else ""}">{signed(flow, 2)} 亿</span>' if is_num(flow) else "—"
        temp = r.get("temp")
        cent = r.get("centile")
        acls = r.get("action_cls") or ""
        atag = "buy" if acls == "buy" else ("sell" if acls == "sell" else "gold")
        rows += (
            f'<tr><td><a href="#ind-{esc(r.get("code") or r.get("industry"))}" style="color:var(--txt)">{esc(r.get("industry"))}</a></td>'
            f'<td><b style="color:{temp_color(temp)}">{plain(temp, 1)}</b></td>'
            f'<td>{esc(r.get("zone"))}</td><td>{spct(r.get("ret_1y"), 1)}%</td>'
            f'<td><span style="color:{val_color(cent)}">{plain(cent, 1)}%</span></td><td>{flow_txt}</td>'
            f'<td><span class="tag {atag}">{esc(r.get("action"))}</span></td></tr>'
        )
    return rows


def macro_cards(f):
    out = ""
    for row in f["macro"]:
        val = row["value"]
        cls = ""
        if row.get("bright") and is_num(val):
            cls = "good" if val >= 50 else "bad"
        delta = row.get("delta")
        dcls = delta_cls(delta)
        dtxt = f'<span class="{dcls}">{signed(delta, 1)}</span>' if is_num(delta) else "—"
        out += (
            f'<div class="macro-item {cls}"><div class="m-name">{row["icon"]} {esc(row["name"])}</div>'
            f'<div class="m-val">{plain(val, 1)}<small>{esc(row["unit"])}</small></div>'
            f'<div class="hint">{esc(row["period"])} · 较前值 {dtxt}</div></div>'
        )
    return out


def index_pe_rows(idxpe):
    rows = ""
    want = ["沪深300", "上证50", "中证500", "创业板指", "科创50", "红利指数", "恒生科技"]
    seen = set()
    for item in (idxpe or {}).get("indices") or []:
        name = item.get("name") or ""
        key = next((w for w in want if w in name and w not in seen), None)
        if not key:
            continue
        seen.add(key)
        div = item.get("dividend") or []
        div_last = div[-1] if div else None
        percentile = item.get("percentile")
        pct_txt = pct(percentile * 100, 1) if is_num(percentile) else "—"
        rows += (
            f"<tr><td>{esc(name)}</td><td>{plain(item.get('pe_now'), 2)}</td>"
            f"<td>{pct_txt}</td><td>{pct(div_last, 2)}</td></tr>"
        )
    return rows


def factors_html(pos):
    out = ""
    for fac in pos.get("factors") or []:
        val = clamp(fac.get("value"))
        out += (
            f'<div class="factor"><div class="factor-top"><span>{esc(fac.get("name"))}</span>'
            f'<b>{plain(fac.get("value"), 1)}</b></div>'
            f'<div class="fbar"><i style="width:{val:.1f}%"></i></div>'
            f'<div class="hint">{esc(fac.get("desc"))} · 权重 {esc(fac.get("weight"))}% · 贡献 {plain(fac.get("contrib"), 1)}</div></div>'
        )
    return out


def rescue_steps_html(rescue):
    names = {1: "高层定调与部委喊话", 2: "货币宽松工具", 3: "交易端堵漏", 4: "国家队托底", 5: "制度化长效机制"}
    out = ""
    for st in rescue.get("steps") or []:
        status = st.get("status") or ""
        cls = "ok" if status == "已落地" else "part"
        no = st.get("step")
        out += (
            f'<div class="step"><div class="step-no">{esc(no)}</div>'
            f'<div class="step-body"><div class="step-head"><b>{esc(st.get("name") or names.get(no, "救市步骤"))}</b>'
            f'<span class="chip {cls}">{esc(status)}</span></div>'
            f'<div class="hint">{esc(st.get("evidence"))}</div></div></div>'
        )
    return out


def footer(extra: str = "") -> str:
    return (
        '<footer><div>数据来源：jzzglod.site 公开接口（无需登录） · 部分为 T+1 或月度数据 · '
        '脚本自动汇总，不构成投资建议。</div>'
        f'<div>{extra}</div></footer>'
    )


# ---------- raw report ----------

def render_raw(f, root="."):
    pos, sh, margin, sent, etf, dash, brp = (
        f["pos"], f["observer"], f["margin"], f["sent"], f["etf"], f["dash"], f["brp"]
    )
    c = f["changes"]
    temp = f["temp"]
    zone = f["zone"]
    ps = pos.get("series") or {}
    temp_spark = sparkline((ps.get("temp") or [])[-40:], "#f2c14e")
    close_spark = sparkline((ps.get("close") or [])[-40:], "#4da3ff")
    amt_spark = sparkline(((sh.get("amount_trend") or {}).get("amount") or [])[-10:], "#a78bfa", 150, 32)
    margin_spark = sparkline((margin.get("total") or [])[-30:], "#4da3ff", 150, 32)
    sent_spark = sparkline((next((s.get("values") for s in sent.get("series") or [] if s.get("key") == "composite"), []) or [])[-24:], "#f2c14e", 220, 40)
    sent_cur = sent.get("current") or {}

    periods = {p.get("key"): p.get("chg") for p in (sh.get("periods") or [])}
    chips = "".join(
        f'<span class="chip" style="margin-right:5px;background:#0d1729;color:var(--dim)">{esc(k)} {spct(v, 2)}%</span>'
        for k, v in [("日", periods.get("day")), ("周", periods.get("week")), ("月", periods.get("month")), ("季", periods.get("quarter")), ("年", periods.get("year"))]
    )

    good_rows = ""
    for g in f["good_low"]:
        good_rows += (
            f"<tr><td>{esc(g.get('code'))}</td><td>{esc(g.get('name'))}</td>"
            f"<td>{num(g.get('price'), 2)}</td><td>{num(g.get('pe'), 1)}</td>"
            f"<td>{num(g.get('pb'), 2)}</td><td>{pct(g.get('div'), 2)}</td>"
            f"<td><b>{num(g.get('temp'), 1)}</b></td><td>{signed(g.get('pct_from_250d_low'), 1)}%</td></tr>"
        )
    broken_rows = ""
    for s in f["broken_steady"]:
        broken_rows += (
            f"<tr><td>{esc(s.get('code'))}</td><td>{esc(s.get('name'))}</td>"
            f"<td>{num(s.get('price'), 2)}</td><td>{num(s.get('pb'), 2)}</td>"
            f"<td>{pct(s.get('div'), 2)}</td><td>{num(s.get('quality'), 1)}</td>"
            f"<td>{num(s.get('score'), 1)}</td></tr>"
        )

    news = "".join(f"<li>{esc(x)}</li>" for x in (f["rescue"].get("key_news") or []))
    sent_color = temp_color(sent_cur.get("value"))

    body = f"""
<header style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:flex-end;gap:10px;margin-bottom:12px">
  <div>
    <h1>📊 原始版 · 数据看板</h1>
    <div class="date">数据日期 {esc(f['date'])} · 生成于 {esc(f['generated_at'])}（北京时间）</div>
  </div>
  <div><span class="badge" style="color:var(--gold)">{esc(f['zone'])}</span></div>
</header>

<div class="hero">
  <div class="card hero-card">
    <div>
      <h2><span class="ico">🌡️</span>大霄温度</h2>
      {donut(temp, zone, temp_color(temp))}
    </div>
    <div>
      <div class="hint">前值 {plain(c.get('temp_prev'), 1)} · 变化 <span class="{delta_cls(c.get('temp_delta'))}">{signed(c.get('temp_delta'), 1)}</span> · 20日前 {signed(c.get('temp_20d_delta'), 1)}</div>
      {temp_spark}
      <div class="hint">{esc(pos.get('concl'))}</div>
    </div>
  </div>
  <div class="card hero-card">
    <div>
      <h2><span class="ico">📈</span>沪深300</h2>
      <div class="big">{num(pos.get('index_close'), 2)}</div>
      <div class="sub">日 <span class="{delta_cls(c.get('hs_day_chg'))}">{spct(c.get('hs_day_chg'), 2)}%</span> · 20日 {spct(pos.get('index_chg_20d'), 2)}%</div>
    </div>
    {close_spark}
    <div class="hint">PE {plain(dash.get('hs300PE'), 2)} · 分位 {plain(dash.get('peCentile'), 1)}% · 股息率 {plain(dash.get('divYield'), 2)}%</div>
  </div>
  <div class="card hero-card">
    <div>
      <h2><span class="ico">🏛️</span>{esc(sh.get('index_name') or '上证指数')}</h2>
      <div class="big">{num(sh.get('index_close'), 2)}</div>
      <div class="sub">日 <span class="{delta_cls(sh.get('index_chg'))}">{spct(sh.get('index_chg'), 2)}%</span> · MA850 偏离 {spct(sh.get('dev850'), 1)}%</div>
    </div>
    <div>{chips}</div>
    <div class="hint">近10年分位 {plain(sh.get('centile10y'), 1)}%（{esc(sh.get('centile_zone'))}）· {esc(sh.get('dev_desc'))}</div>
  </div>
  <div class="card hero-card">
    <div>
      <h2><span class="ico">💹</span>两市成交</h2>
      <div class="big">{plain((sh.get('amount_yi') or 0) / 10000, 2)}<small>万亿</small></div>
      <div class="sub">较前日 <span class="{delta_cls(c.get('amount_chg_pct'))}">{spct(c.get('amount_chg_pct'), 2)}%</span></div>
    </div>
    {amt_spark}
    <div class="hint">成交额 {num(sh.get('amount_yi'), 0)} 亿 · 两融 {num(margin.get('total_yi'), 0)} 亿</div>
  </div>
</div>

<div class="section grid2">
  <div class="card">
    <h2><span class="ico">🧩</span>温度 5 因子</h2>
    {factors_html(pos)}
  </div>
  <div class="card">
    <h2><span class="ico">📌</span>估值与资金信号</h2>
    <div class="kv">
      <div><span>沪深300 PE</span><b>{plain(dash.get('hs300PE'), 2)}</b></div>
      <div><span>PE 历史分位</span><b>{plain(dash.get('peCentile'), 1)}%</b></div>
      <div><span>总市值/GDP</span><b>{plain(dash.get('gdpRatio'), 1)}%</b></div>
      <div><span>沪深300 股息率</span><b>{plain(dash.get('divYield'), 2)}%</b></div>
      <div><span>股债利差</span><b>{pct((brp.get('meta', {}).get('last_spread') or 0) * 100, 2)}</b></div>
      <div><span>利差日期</span><b>{esc(brp.get('meta', {}).get('last_date'))}</b></div>
      <div><span>产业资本</span><b>{esc(dash.get('industryCap'))}</b></div>
      <div><span>汇金</span><b>{esc(dash.get('huijin'))}</b></div>
      <div><span>社保</span><b>{esc(dash.get('social'))}</b></div>
      <div><span>新开户</span><b>{esc(dash.get('newAccount'))}</b></div>
      <div><span>两融</span><b>{esc(dash.get('margin'))}</b></div>
      <div><span>基金发行</span><b>{esc(dash.get('fundIssue'))}</b></div>
      <div><span>成交</span><b>{esc(dash.get('turnover'))}</b></div>
      <div><span>两融日期</span><b>{esc(margin.get('latest_date'))}</b></div>
    </div>
  </div>
</div>

<div class="section grid2">
  <div class="card">
    <h2><span class="ico">💹</span>两融余额</h2>
    <div class="grid2">
      <div><div class="hint">融资余额</div><div class="big" style="font-size:23px">{num(margin.get('fin_balance_yi'), 2)}<small>亿</small></div></div>
      <div><div class="hint">两融合计</div><div class="big" style="font-size:23px">{num(margin.get('total_yi'), 2)}<small>亿</small></div></div>
      <div><div class="hint">融券余额</div><div class="big" style="font-size:19px">{num(margin.get('sg_balance_yi'), 2)}<small>亿</small></div></div>
      <div><div class="hint">融资净买入</div><div class="big" style="font-size:19px">{signed(margin.get('fin_net_buy_yi'), 2)}<small>亿</small></div></div>
    </div>
    {margin_spark}
    <div class="hint" style="margin-top:6px">大霄 2 万亿线：{'已超过' if margin.get('daxiao_exceeded') else '未超过'}（占市值警戒 {plain(margin.get('warn_pct'), 1)}% / 危险 {plain(margin.get('danger_pct'), 1)}%）</div>
  </div>
  <div class="card">
    <h2><span class="ico">🧺</span>ETF 快照</h2>
    <div class="kv">
      <div><span>ETF 总成交</span><b>{num(etf.get('total_amount_yi'), 1)} 亿</b></div>
      <div><span>净流入估算</span><b>{signed(etf.get('total_net_est_yi'), 2)} 亿</b></div>
      <div><span>上涨 / 下跌</span><b>{esc(etf.get('up_count'))} / {esc(etf.get('down_count'))}</b></div>
      <div><span>宽基净流入</span><b>{signed(etf.get('wide_net_yi'), 2)} 亿</b></div>
      <div><span>ETF 数量</span><b>{esc(etf.get('count'))}</b></div>
      <div><span>平均涨跌</span><b>{signed(etf.get('avg_chg'), 2)}%</b></div>
    </div>
    <div class="hint" style="margin-top:8px">数据为收盘快照，净流入为方向性估算。</div>
  </div>
</div>

<div class="section card">
  <h2><span class="ico">🏷️</span>主要指数估值</h2>
  <div class="table-wrap"><table>
    <tr><th>指数</th><th>PE(TTM)</th><th>历史分位</th><th>股息率</th></tr>
    {index_pe_rows(f['idxpe'])}
  </table></div>
</div>

<div class="section grid2">
  <div class="card">
    <h2><span class="ico">⭐</span>好股票 · 共 {f['good_count']} 只（温度≤25：{f['good_low_count']} 只）</h2>
    <div class="table-wrap"><table>
      <tr><th>代码</th><th>名称</th><th>现价</th><th>PE</th><th>PB</th><th>股息率</th><th>温度</th><th>距250日低点</th></tr>
      {good_rows}
    </table></div>
    <div class="hint" style="margin-top:8px">按温度升序取前 12 只（同温度按股息率降序）。</div>
  </div>
  <div class="card">
    <h2><span class="ico">💎</span>破净股 · 共 {f['broken_count']} 只（稳健+分红：{f['broken_steady_count']} 只）</h2>
    <div class="table-wrap"><table>
      <tr><th>代码</th><th>名称</th><th>现价</th><th>PB</th><th>股息率</th><th>质量分</th><th>评分</th></tr>
      {broken_rows}
    </table></div>
    <div class="hint" style="margin-top:8px">仅列“盈利稳健/分红稳定”前 10 只（按评分降序）；深度破净 {f['deep_broken_count']} 只。</div>
  </div>
</div>

<div class="section grid2">
  <div class="card">
    <h2><span class="ico">🌊</span>行业资金净流入（当日 · 亿元）</h2>
    {flow_bars(f['inflow'], f['flow_max_abs'], 'pos')}
    <h2 style="margin-top:12px"><span class="ico">📉</span>净流出前列</h2>
    {flow_bars(f['outflow'], f['flow_max_abs'], 'neg')}
    <div class="hint" style="margin-top:8px">{f['flow_inflow_count']}/{f['flow_total']} 个行业净流入。</div>
  </div>
  <div class="card">
    <h2><span class="ico">🔥</span>情绪过热（月度）</h2>
    {donut(sent_cur.get('value'), sent_cur.get('zone') or '—', sent_color)}
    {sent_spark}
    <div class="kv" style="margin-top:10px">
      <div><span>新开户分位</span><b>{plain(sent_cur.get('acct'), 1)}</b></div>
      <div><span>两融分位</span><b>{plain(sent_cur.get('margin'), 1)}</b></div>
      <div><span>数据月份</span><b>{esc(sent.get('as_of'))}</b></div>
      <div><span>更新</span><b>{esc(sent.get('updated'))}</b></div>
    </div>
    <div class="hint" style="margin-top:8px">近 24 个月情绪过热分位走势；越热越接近 100。</div>
  </div>
</div>

<div class="section card">
  <h2><span class="ico">🏭</span>行业板块 · 大霄温度与资金（{esc(f['industry_meta'].get('count'))} 个行业ETF）</h2>
  <div class="ind-chips">
    <span class="tag gold">平均温度 {plain(f['industry_meta'].get('avg_temp'), 1)}</span>
    <span class="tag buy">钻石底区 {esc((f['industry_meta'].get('zones') or {}).get('钻石底区', 0))}</span>
    <span class="tag gold">合理区 {esc((f['industry_meta'].get('zones') or {}).get('合理区', 0))}</span>
    <span class="tag sell">地球顶区 {esc((f['industry_meta'].get('zones') or {}).get('地球顶区', 0))}</span>
    <span class="tag">贴合婴儿底 {esc(f['industry_meta'].get('baby_count'))}</span>
    <span class="tag">资金净流入 {len(f.get('ind_inflow') or [])} 个（有映射的行业）</span>
  </div>
  <div class="hint" style="margin-bottom:9px">按大霄温度从低到高排列；每张卡片含估值分位、近1年涨跌、距近1年低点、当日涨跌、行业资金与产业资本/汇金/社保/情绪信号。</div>
  <div class="ind-grid">{industry_cards(f, show_comment=False)}</div>
  <div class="hint" style="margin-top:8px">数据来自 /api/market/industry-etf（updated {esc(f['industry_meta'].get('updated'))} · 规模日期 {esc(f['industry_meta'].get('scale_date'))}）；行业资金来自 /api/market/industry-flow；仅作数据汇总，不构成投资建议。</div>
</div>

<div class="section card">
  <h2><span class="ico">🌍</span>宏观指标（最新披露 · 较前值）</h2>
  <div class="macro-grid">{macro_cards(f)}</div>
  <div class="hint" style="margin-top:10px">PMI 以 50 为荣枯线：≥50 标红、&lt;50 标绿（仅颜色区分）。宏观为月度/季度数据。</div>
</div>

<div class="section card">
  <h2><span class="ico">🛡️</span>救市五步 · 第 {esc(f['rescue'].get('current_step'))} 步 {esc(f['rescue'].get('current_step_name'))}</h2>
  {rescue_steps_html(f['rescue'])}
  <div class="hint" style="margin-top:6px">{esc(f['rescue'].get('overall'))}</div>
  <ul class="news">{news}</ul>
</div>

{footer(f'<a href="{root}/data/{esc(f["date"])}.json">下载当日原始 JSON</a> · <a href="{root}/detail.html">看详细解读</a> · <a href="{root}/simple.html">看简版操作</a>')}
"""
    return page(f"原始版 · 李大霄每日报告 {f['date']}", body, root=root, active="raw")


# ---------- detail report ----------

def render_detail(f, root="."):
    pos, sh, margin, sent, etf, dash, brp = (
        f["pos"], f["observer"], f["margin"], f["sent"], f["etf"], f["dash"], f["brp"]
    )
    c = f["changes"]
    sent_cur = sent.get("current") or {}
    periods = {p.get("key"): p.get("chg") for p in (sh.get("periods") or [])}
    pmi_row = next((x for x in f["macro"] if x["name"] == "制造业PMI"), {})
    pmi = pmi_row.get("value")
    pmi_prev = pmi_row.get("prev")
    pmi_delta = pmi_row.get("delta")
    temp = f["temp"]
    tcol = temp_color(temp)
    tcls = temp_cls(temp)
    zone = f["zone"]
    ps = pos.get("series") or {}
    temp_spark = sparkline((ps.get("temp") or [])[-40:], tcol)
    close_spark = sparkline((ps.get("close") or [])[-40:], "#4da3ff")
    amt_spark = sparkline(((sh.get("amount_trend") or {}).get("amount") or [])[-10:], "#a78bfa", 150, 32)
    margin_spark = sparkline((margin.get("total") or [])[-30:], "#4da3ff", 150, 32)
    sent_val = sent_cur.get("value")
    scol = temp_color(sent_val)
    sent_spark = sparkline((next((s.get("values") for s in sent.get("series") or [] if s.get("key") == "composite"), []) or [])[-24:], scol, 200, 36)
    brp_meta = brp.get("meta") or {}
    pe_cent = dash.get("peCentile")
    pe_cent_txt = f"{plain(pe_cent, 1)}%" if is_num(pe_cent) else "—"
    sh_cent = sh.get("centile10y")
    spread_txt = pct((brp_meta.get("last_spread") or 0) * 100, 2) if is_num(brp_meta.get("last_spread")) else "—"
    amount_w = (sh.get("amount_yi") or 0) / 10000
    amount_chg_txt = f"{spct(c.get('amount_chg_pct'), 2)}%" if is_num(c.get("amount_chg_pct")) else "—"
    margin_w = (margin.get("total_yi") or 0) / 10000
    exceeded = bool(margin.get("daxiao_exceeded"))
    margin_line_color = "#f05454" if exceeded else "#19b37b"
    flow_in_names = "、".join(x.get("name", "") for x in f["inflow"][:4]) or "无"
    flow_out_names = "、".join(x.get("name", "") for x in f["outflow"][:3]) or "无"
    macro_pmi_cls = "green" if is_num(pmi) and pmi < 50 else "red"
    meta = f.get("industry_meta") or {}
    zones = meta.get("zones") or {}
    inds = f.get("industries") or []
    ind_n = len(inds) or meta.get("count") or 0
    avg_temp = meta.get("avg_temp")
    avg_col = temp_color(avg_temp)

    # 顶部 4 个仪表卡
    hero_html = f"""
<div class="hero">
  <div class="card hero-card">
    <div>
      <h2><span class="ico">🌡️</span>大霄温度</h2>
      {donut(temp, zone, tcol)}
    </div>
    <div>
      <div class="hint">前值 {plain(c.get('temp_prev'), 1)} · 较前值 <span class="{delta_cls(c.get('temp_delta'))}">{signed(c.get('temp_delta'), 1)}</span> · 20日前 {signed(c.get('temp_20d_delta'), 1)}</div>
      {temp_spark}
      <div class="gauge"><div class="mark" style="left:{clamp(temp):.1f}%"></div></div>
      <div class="scale"><span>0 低估</span><span>50</span><span>100 高估</span></div>
    </div>
  </div>
  <div class="card hero-card">
    <div>
      <h2><span class="ico">📈</span>沪深300</h2>
      <div class="big">{num(pos.get('index_close'), 2)}</div>
      <div class="sub">日 <span class="{delta_cls(c.get('hs_day_chg'))}">{spct(c.get('hs_day_chg'), 2)}%</span> · 20日 {spct(pos.get('index_chg_20d'), 2)}%</div>
    </div>
    {close_spark}
    <div>
      <div class="narr-row"><span>PE分位</span><b style="color:{val_color(pe_cent)}">{pe_cent_txt}</b></div>
      {mini_meter(pe_cent, val_color(pe_cent))}
      <div class="hint">PE {plain(dash.get('hs300PE'), 2)} · 股息率 {plain(dash.get('divYield'), 2)}%</div>
    </div>
  </div>
  <div class="card hero-card">
    <div>
      <h2><span class="ico">🏦</span>两融 / 成交</h2>
      <div class="big" style="color:{margin_line_color}">{plain(margin_w, 2)}<small>万亿</small></div>
      <div class="sub">两融较前日 <span class="{delta_cls(c.get('margin_delta'))}">{signed(c.get('margin_delta'), 2)} 亿</span></div>
    </div>
    {margin_spark}
    <div>
      {mini_meter(min(margin_w * 50, 100), margin_line_color)}
      <div class="zone-ticks"><span>0</span><span>2万亿大霄线</span><span>4万亿</span></div>
      <div class="hint">两市成交 {plain(amount_w, 2)} 万亿（较前日 <span class="{delta_cls(c.get('amount_chg_pct'))}">{amount_chg_txt}</span>）</div>
    </div>
  </div>
  <div class="card hero-card">
    <div>
      <h2><span class="ico">🔥</span>情绪过热</h2>
      {donut(sent_val, sent_cur.get('zone') or '—', scol)}
    </div>
    <div>
      <div class="hint">较上月 <span class="{delta_cls(c.get('sent_delta'))}">{signed(c.get('sent_delta'), 1)}</span> · 较3月前 {signed(c.get('sent_3m_delta'), 1)} · {esc(sent.get('as_of'))}</div>
      {sent_spark}
      <div class="hint">新开户分位 {plain(sent_cur.get('acct'), 1)} · 两融分位 {plain(sent_cur.get('margin'), 1)}（月度）</div>
    </div>
  </div>
</div>
"""

    # 关键数据红绿灯卡片（替代纯文字表）
    def stat_card(icon, label, val, sub, cls="b", meter="", extra=""):
        return (
            f'<div class="stat-card {cls}"><div class="stat-top"><span>{icon} {esc(label)}</span></div>'
            f'<div class="stat-val">{val}</div><div class="stat-sub">{sub}</div>'
            f'{meter}{extra}</div>'
        )

    good_delta = c.get("good_delta")
    steady_delta = c.get("steady_delta")
    stats = [
        stat_card(
            "🌡️", "大霄温度", f'<span style="color:{tcol}">{plain(temp, 1)}</span><small>{esc(zone)}</small>',
            f'前值 {plain(c.get("temp_prev"), 1)} · 较前值 <span class="{delta_cls(c.get("temp_delta"))}">{signed(c.get("temp_delta"), 1)}</span> · 20日前 {signed(c.get("temp_20d_delta"), 1)}',
            tcls, mini_meter(temp, tcol),
        ),
        stat_card(
            "📈", "沪深300", f'{num(pos.get("index_close"), 2)}<small>日 {spct(c.get("hs_day_chg"), 2)}%</small>',
            f'20日 {spct(pos.get("index_chg_20d"), 2)}% · 昨收 {num(c.get("hs_prev_close"), 2)}',
            "b", sparkline((ps.get("close") or [])[-30:], "#4da3ff", 150, 28),
        ),
        stat_card(
            "🏛️", "上证指数", f'{num(sh.get("index_close"), 2)}<small>日 {spct(sh.get("index_chg"), 2)}%</small>',
            f'MA850 偏离 {spct(sh.get("dev850"), 1)}% · 10年分位 <b style="color:{val_color(sh_cent)}">{plain(sh_cent, 1)}%</b>（{esc(sh.get("centile_zone"))}）',
            val_cls(sh_cent), mini_meter(sh_cent, val_color(sh_cent)),
        ),
        stat_card(
            "💹", "两市成交", f'{plain(amount_w, 2)}<small>万亿</small>',
            f'成交额 {num(sh.get("amount_yi"), 0)} 亿 · 较前日 <span class="{delta_cls(c.get("amount_chg_pct"))}">{amount_chg_txt}</span>',
            "b", amt_spark,
        ),
        stat_card(
            "🏦", "两融余额", f'{num(margin.get("total_yi"), 0)}<small>亿</small>',
            f'较前日 <span class="{delta_cls(c.get("margin_delta"))}">{signed(c.get("margin_delta"), 2)} 亿</span> · {"超过" if exceeded else "低于"} 2万亿大霄线 · 融资净买入 {signed(margin.get("fin_net_buy_yi"), 2)} 亿',
            "r" if exceeded else "g", mini_meter(min(margin_w * 50, 100), margin_line_color),
        ),
        stat_card(
            "🔥", "情绪过热", f'<span style="color:{scol}">{plain(sent_val, 1)}</span><small>{esc(sent_cur.get("zone"))}</small>',
            f'较上月 {signed(c.get("sent_delta"), 1)} · 3月前 {plain(c.get("sent_3m_ago"), 1)} · 两融分位 {plain(sent_cur.get("margin"), 1)}',
            val_cls(sent_val), mini_meter(sent_val, scol),
        ),
        stat_card(
            "🧮", "沪深300估值", f'PE {plain(dash.get("hs300PE"), 2)}<small>分位 {pe_cent_txt}</small>',
            f'股息率 {plain(dash.get("divYield"), 2)}% · 股债利差 {spread_txt} · 总市值/GDP {plain(dash.get("gdpRatio"), 1)}%',
            val_cls(pe_cent), mini_meter(pe_cent, val_color(pe_cent)),
        ),
        stat_card(
            "⭐", "好股票", f'{esc(f["good_count"])}<small>只</small>',
            f'温度≤25：<b style="color:#4ed39a">{esc(f["good_low_count"])} 只</b>（{plain(f.get("good_low_pct"), 1)}%）· 数量变化 {signed(good_delta, 0) if is_num(good_delta) else "—（首次记录）"}',
            "g" if is_num(f.get("good_low_pct")) and f.get("good_low_pct", 0) < 20 else "y",
            mini_meter(f.get("good_low_pct"), "#4ed39a"),
        ),
        stat_card(
            "💎", "破净股", f'{esc(f["broken_count"])}<small>只</small>',
            f'盈利稳健+分红稳定：<b style="color:#f2c14e">{esc(f["broken_steady_count"])} 只</b>（{plain(f.get("broken_steady_pct"), 1)}%）· 深度破净 {esc(f.get("deep_broken_count"))} 只',
            "y", mini_meter(f.get("broken_steady_pct"), "#f2c14e"),
        ),
        stat_card(
            "🏭", "行业板块", f'{ind_n}<small>个 · 均温 {plain(avg_temp, 1)}</small>',
            f'钻石底 {zones.get("钻石底区", 0)} / 合理 {zones.get("合理区", 0)} / 地球顶 {zones.get("地球顶区", 0)} · 低估 {len(f.get("ind_low") or [])} 个 / 高位 {len(f.get("ind_high") or [])} 个',
            temp_cls(avg_temp), mini_meter(avg_temp, avg_col),
        ),
        stat_card(
            "🏭", "制造业PMI", f'<span style="color:{"#19b37b" if is_num(pmi) and pmi < 50 else "#f05454"}">{plain(pmi, 1)}</span><small>荣枯线 50</small>',
            f'前值 {plain(pmi_prev, 1)} · 较前值 {signed(pmi_delta, 1)} · 连续 {esc(c.get("pmi_below_streak") or "—")} 个月低于 50',
            "g" if is_num(pmi) and pmi < 50 else "r", mini_meter(pmi, "#19b37b" if is_num(pmi) and pmi < 50 else "#f05454"),
        ),
        stat_card(
            "🏛️", "救市进度", f'第 {esc(f["rescue"].get("current_step"))} 步<small>{esc(f["rescue"].get("current_step_name"))}</small>',
            f'前四步已落地，第 {esc(f["rescue"].get("current_step"))} 步部分落地 · {esc(f["rescue"].get("overall"))}',
            "g", "",
        ),
    ]
    stat_html = "".join(stats)

    # 行业全景
    def zone_pct(cnt):
        return (cnt / ind_n * 100) if ind_n and is_num(cnt) else 0
    zone_stack = ""
    for zname, zcolor in [("钻石底区", "#19b37b"), ("婴儿底区", "#4ed39a"), ("合理区", "#f2c14e"), ("地球顶区", "#f05454")]:
        zcnt = zones.get(zname, 0)
        if zcnt:
            zone_stack += f'<i style="width:{zone_pct(zcnt):.1f}%;background:{zcolor}" title="{zname} {zcnt}"></i>'
    baby_count = meta.get("baby_count", 0)
    inflow_count = len(f.get("ind_inflow") or [])
    heat_html = ""
    for r in inds:
        rt = r.get("temp")
        rtcol = temp_color(rt)
        ret = r.get("ret_1y")
        rcls = "pos" if is_num(ret) and ret > 0 else ("neg" if is_num(ret) and ret < 0 else "")
        flow = r.get("flow_yi")
        flow_line = ""
        if is_num(flow):
            fcls = "pos" if flow > 0 else ("neg" if flow < 0 else "")
            flow_line = f'<div class="heat-chg {fcls}">今日 {signed(flow, 1)}亿</div>'
        heat_html += (
            f'<a class="heat-tile {temp_cls(rt)}" href="#ind-{esc(r.get("code") or r.get("industry"))}" title="{esc(r.get("industry"))} · {esc(r.get("zone"))} · {esc(r.get("action"))}">'
            f'<div class="heat-temp" style="color:{rtcol}">{plain(rt, 1)}<small>°</small></div>'
            f'<div class="heat-name">{esc(r.get("industry"))}</div>'
            f'<div class="heat-zone">{esc(r.get("zone"))}</div>'
            f'<div class="heat-chg {rcls}">近1年 {spct(ret, 1)}%</div>'
            f'{flow_line}</a>'
        )
    heat_html = heat_html or '<div class="hint">暂无行业数据</div>'

    industry_panel = f"""
<div class="ind-panel">
  <div class="ind-summary">
    <h3>行业平均温度</h3>
    <div class="narr-big" style="color:{avg_col}">{plain(avg_temp, 1)}<small style="font-size:12px;color:var(--dim)"> / 100</small></div>
    {mini_meter(avg_temp, avg_col)}
    <div class="zone-ticks"><span>0 低估</span><span>50</span><span>100 高估</span></div>
    <div class="hint" style="margin-top:5px">共 {ind_n} 个行业ETF · 总规模 {num(meta.get('total_scale_yi'), 0)} 亿</div>
  </div>
  <div class="ind-summary">
    <h3>温度分区分布</h3>
    <div class="zone-stack">{zone_stack or '<i style="width:100%;background:#1b2a44"></i>'}</div>
    <div class="viz-legend">
      <span class="pill green">钻石底 {zones.get('钻石底区', 0)}</span>
      <span class="pill yellow">合理 {zones.get('合理区', 0)}</span>
      <span class="pill red">地球顶 {zones.get('地球顶区', 0)}</span>
    </div>
    <div class="hint" style="margin-top:5px">绿=低估/偏冷，黄=合理，红=高估/高位</div>
  </div>
  <div class="ind-summary">
    <h3>形态与资金</h3>
    <div class="narr-big" style="color:#4ed39a">{baby_count}<small style="font-size:12px;color:var(--dim)"> / {ind_n} 贴合婴儿底</small></div>
    <div class="viz-legend">
      <span class="pill green">贴合婴儿底 {baby_count}</span>
      <span class="pill red">今日净流入 {inflow_count} 个</span>
      <span class="pill yellow">当前高位 {len(f.get('ind_high') or [])} 个</span>
    </div>
    <div class="hint" style="margin-top:5px">资金流为当日快照，仅作参考</div>
  </div>
</div>
"""

    # 逐项解读视觉卡片
    good_low_pct = f.get("good_low_pct")
    steady_pct = f.get("broken_steady_pct")
    deep_pct = (f.get("deep_broken_count") / f["broken_count"] * 100) if f.get("broken_count") else None
    macro_pills = ""
    for row in f["macro"]:
        val = row.get("value")
        delta = row.get("delta")
        pcls = ""
        if row.get("bright") and is_num(val):
            pcls = "red" if val >= 50 else "green"
        dtxt = f" {signed(delta, 1)}" if is_num(delta) else ""
        macro_pills += f'<span class="pill {pcls}">{row["icon"]} {esc(row["name"])} <b>{plain(val, 1)}{esc(row["unit"])}</b>{dtxt}</span>'
    rescue_pills = ""
    step_names = {1: "高层定调", 2: "货币宽松", 3: "交易端堵漏", 4: "国家队托底", 5: "制度化长效机制"}
    for st in f["rescue"].get("steps") or []:
        status = st.get("status") or ""
        pcls = "green" if status == "已落地" else "yellow"
        rescue_pills += f'<span class="pill {pcls}">{esc(st.get("step"))} {esc(step_names.get(st.get("step"), "步骤"))} · {esc(status)}</span>'
    inflow_pills = "".join(
        f'<span class="pill red">+{num(x.get("current"), 2)}亿 {esc(x.get("name"))}</span>'
        for x in f["inflow"][:4]
    ) or '<span class="pill">无净流入</span>'
    outflow_pills = "".join(
        f'<span class="pill green">{num(x.get("current"), 2)}亿 {esc(x.get("name"))}</span>'
        for x in f["outflow"][:3]
    ) or '<span class="pill">—</span>'

    narr_html = f"""
<div class="narr-grid">
  <div class="narr-card">
    <h3>🧮 温度与估值</h3>
    <div class="narr-row"><span>大霄温度</span><b style="color:{tcol}">{plain(temp, 1)}（{esc(zone)}）</b></div>
    {mini_meter(temp, tcol)}
    <div class="narr-row"><span>沪深300 PE分位</span><b style="color:{val_color(pe_cent)}">{pe_cent_txt}</b></div>
    {mini_meter(pe_cent, val_color(pe_cent))}
    <div class="narr-row"><span>上证10年分位</span><b style="color:{val_color(sh_cent)}">{plain(sh_cent, 1)}%（{esc(sh.get("centile_zone"))}）</b></div>
    {mini_meter(sh_cent, val_color(sh_cent))}
    <div class="narr-row"><span>股债利差</span><b>{spread_txt}</b><span>股息率 {plain(dash.get("divYield"), 2)}%</span></div>
    <p>温度偏冷、沪深300估值中性偏低，但上证指数处近10年高位分位，结构分化明显，不把“便宜”当全面便宜。</p>
  </div>
  <div class="narr-card">
    <h3>⚖️ 情绪与杠杆</h3>
    <div class="narr-row"><span>情绪过热</span><b style="color:{scol}">{plain(sent_val, 1)}（{esc(sent_cur.get("zone"))}）</b></div>
    {mini_meter(sent_val, scol)}
    <div class="narr-row"><span>新开户分位</span><b>{plain(sent_cur.get("acct"), 1)}</b><span>两融分位 {plain(sent_cur.get("margin"), 1)}</span></div>
    <div class="narr-row"><span>两融余额</span><b style="color:{margin_line_color}">{plain(margin_w, 2)} 万亿（{"超" if exceeded else "低于"} 2万亿线）</b></div>
    {mini_meter(min(margin_w * 50, 100), margin_line_color)}
    <div class="hint">较前日 {signed(c.get("margin_delta"), 2)} 亿 · 融资净买入 {signed(margin.get("fin_net_buy_yi"), 2)} 亿 · 近一年融资变化 {plain(c.get("fin_year_chg"), 0)} 亿</div>
    <p>情绪从中性偏升温，两融仍在 2 万亿大霄线上方；不加杠杆、不追高，若两融重新快速扩张反而要减仓。</p>
  </div>
  <div class="narr-card">
    <h3>🌊 量能与资金</h3>
    <div class="narr-row"><span>两市成交</span><b>{plain(amount_w, 2)} 万亿</b><span>较前日 <span class="{delta_cls(c.get("amount_chg_pct"))}">{amount_chg_txt}</span></span></div>
    {amt_spark}
    <div class="narr-row"><span>ETF 净流入估算</span><b class="{"pos" if is_num(etf.get("total_net_est_yi")) and etf.get("total_net_est_yi") > 0 else "neg"}">{signed(etf.get("total_net_est_yi"), 2)} 亿</b><span>宽基 {signed(etf.get("wide_net_yi"), 2)} 亿</span></div>
    <div class="narr-row"><span>行业资金</span><b>{f['flow_inflow_count']}/{f['flow_total']} 净流入</b><span>ETF涨/跌 {esc(etf.get("up_count"))}/{esc(etf.get("down_count"))}</span></div>
    <div class="viz-legend">{inflow_pills}{outflow_pills}</div>
    <p>缩量、资金集中于少数行业，属于存量博弈；只看持续流入，不因单日流入追高，也不逆势抄持续流出板块。</p>
  </div>
  <div class="narr-card">
    <h3>🔎 选股池</h3>
    <div class="narr-row"><span>好股票</span><b>{f['good_count']} 只</b><span>温度≤25：{f['good_low_count']} 只（{plain(good_low_pct, 1)}%）</span></div>
    {mini_meter(good_low_pct, "#19b37b")}
    <div class="narr-row"><span>破净股</span><b>{f['broken_count']} 只</b><span>稳健+分红：{f['broken_steady_count']} 只（{plain(steady_pct, 1)}%）</span></div>
    {mini_meter(steady_pct, "#f2c14e")}
    <div class="narr-row"><span>深度破净</span><b style="color:#ff8c42">{f['deep_broken_count']} 只</b><span>占破净 {plain(deep_pct, 1)}%</span></div>
    {mini_meter(deep_pct, "#ff8c42")}
    <p>便宜标的很多，但“低估值+稳健盈利+稳定分红”的很少；选股要双重过滤，避免价值陷阱。</p>
  </div>
  <div class="narr-card" style="grid-column:1/-1">
    <h3>🏛️ 宏观与政策</h3>
    <div class="viz-legend">{macro_pills}</div>
    <div class="narr-row" style="margin-top:9px"><span>救市进度：第 {esc(f['rescue'].get('current_step'))} 步「{esc(f['rescue'].get('current_step_name'))}」</span><b>前四步已落地 · 第5步部分落地</b></div>
    <div class="viz-legend">{rescue_pills}</div>
    <p>制造业PMI {plain(pmi, 1)}（连续 {esc(c.get("pmi_below_streak") or "—")} 个月低于荣枯线），房地产投资仍偏弱；政策托底降低系统性风险，但上行仍需盈利确认，仓位和节奏留有余地。</p>
  </div>
</div>
"""

    sug_html = "".join(
        f'<div class="sug"><b>{s["icon"]} {esc(s["title"])}</b><p>{esc(s["text"])}</p></div>'
        for s in f["suggestions"]
    )
    watch_html = "".join(f"<li>{esc(x)}</li>" for x in f["plan"]["watch"])

    legend = (
        '<div class="legend">'
        '<b>颜色规则</b>'
        '<span><i class="dot g"></i>绿=低/偏冷/便宜</span>'
        '<span><i class="dot y"></i>黄=中/合理</span>'
        '<span><i class="dot o"></i>橙=偏热</span>'
        '<span><i class="dot r"></i>红=高/偏热/贵</span>'
        '<span style="margin-left:auto">涨跌/资金：<b style="color:var(--red)">红=正向</b>、<b style="color:var(--green)">绿=负向</b></span>'
        '</div>'
    )

    body = f"""
<header style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:flex-end;gap:10px;margin-bottom:10px">
  <div>
    <h1>📖 详细版 · 数据解读与建议</h1>
    <div class="date">数据日期 {esc(f['date'])} · 生成于 {esc(f['generated_at'])}（北京时间）</div>
  </div>
  <div><span class="badge" style="color:{tcol}">{esc(f['stance'])}</span></div>
</header>

{legend}

{hero_html}

<div class="section card">
  <h2><span class="ico">🎯</span>核心结论</h2>
  <div class="stance" style="border-left-color:{tcol}">
    <div class="label" style="color:{tcol}">{esc(f['stance'])}</div>
    <div class="verdict">{esc(f['plan']['headline'])}</div>
    <div class="viz-legend" style="margin-top:8px">
      <span class="pill" style="border:1px solid {tcol};color:{tcol}">🌡️ 温度 {plain(temp, 1)} · {esc(zone)}</span>
      <span class="pill {macro_pmi_cls}">🏭 PMI {plain(pmi, 1)}</span>
      <span class="pill red">🏦 两融 {plain(margin_w, 2)} 万亿（{"超" if exceeded else "低于"} 2万亿线）</span>
      <span class="pill yellow">🏛️ 救市第 {esc(f['rescue'].get('current_step'))} 步</span>
      <span class="pill green">🏭 行业均温 {plain(avg_temp, 1)}</span>
    </div>
    <div class="buttons">
      <a class="btn primary" href="{root}/simple.html">看简版操作 →</a>
      <a class="btn" href="{root}/raw.html">看原始图标版 →</a>
    </div>
    <details class="details-box"><summary>展开完整结论摘要</summary><div class="hint" style="margin-top:6px">{esc(f['summary'])}</div></details>
  </div>
</div>

<div class="section card">
  <h2><span class="ico">🚦</span>关键数据 · 红绿灯看板</h2>
  <div class="stat-grid">{stat_html}</div>
  <div class="hint" style="margin-top:9px">卡片左侧色条：绿=低/偏冷，黄=中，橙=偏热，红=高/偏热；数量变化有历史快照后每日对比，首日为“首次记录”。</div>
</div>

<div class="section card">
  <h2><span class="ico">🔍</span>逐项解读 · 看图说话</h2>
  {narr_html}
  <details class="details-box"><summary>展开完整文字解读（约 5 段）</summary>{f['narratives']}</details>
</div>

<div class="section card">
  <h2><span class="ico">🏭</span>行业板块全景 · 红绿温度图（{ind_n} 个行业ETF）</h2>
  <div class="hint" style="margin-bottom:10px">{esc(industry_overview_text(f))}</div>
  {industry_panel}
  <div class="heat-grid">{heat_html}</div>
  <div class="hint" style="margin-top:8px">点击色块跳到对应行业卡片；卡片左侧绿=低估操作区、黄=合理/观察、红=高位不追。</div>
  <details class="details-box">
    <summary>展开 23 个行业数据表</summary>
    <div class="table-wrap" style="margin-top:8px"><table class="ind-table">
      <tr><th>行业</th><th>温度</th><th>区域</th><th>近1年</th><th>估值分位</th><th>今日资金</th><th>操作</th></tr>
      {industry_rows(f)}
    </table></div>
  </details>
  <div class="ind-grid detail" style="margin-top:12px">{industry_cards(f, show_comment=True)}</div>
  <div class="hint" style="margin-top:8px">行业解读由脚本按大霄温度、估值分位、近1年涨跌、资金流和产业资本/汇金/社保/情绪信号规则化生成；同一行业内 ETF 不能代表全部个股，仅供个人参考。</div>
</div>

<div class="section card">
  <h2><span class="ico">🧭</span>根据数据给你的建议（规则化，不构成投资建议）</h2>
  <div class="sug-grid">{sug_html}</div>
</div>

<div class="section card">
  <h2><span class="ico">👀</span>接下来盯什么</h2>
  <ul class="watch-grid">{watch_html}</ul>
</div>

{footer(f'<a href="{root}/data/{esc(f["date"])}.json">下载当日原始 JSON</a> · <a href="{root}/simple.html">看简版操作</a> · <a href="{root}/raw.html">看原始图标版</a>')}
"""
    return page(f"详细版 · 李大霄每日报告 {f['date']}", body, root=root, active="detail")

# ---------- simple report ----------

def render_simple(f, root="."):
    pos, margin, sent = f["pos"], f["margin"], f["sent"]
    sent_cur = sent.get("current") or {}
    sh = f["observer"]
    plan = f["plan"]
    do_html = "".join(
        f'<div class="action-card"><div class="n">STEP {i + 1}</div><h3>可以做</h3><p>{esc(x)}</p></div>'
        for i, x in enumerate(plan["do"])
    )
    dont_html = "".join(
        f'<div class="action-card dont"><div class="n">AVOID {i + 1}</div><h3>别做</h3><p>{esc(x)}</p></div>'
        for i, x in enumerate(plan["dont"])
    )
    watch_html = "".join(f"<li>{esc(x)}</li>" for x in plan["watch"])
    low_names = "、".join(f"{x.get('industry')} {plain(x.get('temp'), 1)}" for x in (f.get('ind_low') or [])) or "无"
    mid_names = "、".join(f"{x.get('industry')} {plain(x.get('temp'), 1)}" for x in (f.get('ind_mid') or [])) or "无"
    high_names = "、".join(f"{x.get('industry')} {plain(x.get('temp'), 1)}" for x in (f.get('ind_high') or [])) or "无"
    meta = f.get("industry_meta") or {}
    zones = meta.get("zones") or {}
    tcol = temp_color(f["temp"])

    body = f"""
<header style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:flex-end;gap:10px;margin-bottom:12px">
  <div>
    <h1>⚡ 简版 · 一眼看懂怎么操作</h1>
    <div class="date">数据日期 {esc(f['date'])} · 生成于 {esc(f['generated_at'])}（北京时间）</div>
  </div>
</header>

<div class="simple-hero">
  <div class="label" style="color:{tcol}">{esc(plan['headline'])}</div>
  <div class="sub">{esc(f['summary'])}</div>
  <div class="legend" style="margin-top:10px">
    <span><i class="dot g"></i>低/偏冷（绿）</span><span><i class="dot y"></i>中（黄）</span><span><i class="dot o"></i>偏高（橙）</span><span><i class="dot r"></i>高/偏热（红）</span>
    <span style="margin-left:auto">涨跌/资金：<b style="color:var(--red)">红=正向</b> · <b style="color:var(--green)">绿=负向</b></span>
  </div>
  <div class="buttons">
    <a class="btn primary" href="{root}/detail.html">看详细解读 →</a>
    <a class="btn" href="{root}/raw.html">看原始图标版 →</a>
    <a class="btn" href="{root}/data/{esc(f['date'])}.json">下载 JSON</a>
  </div>
</div>

<div class="section grid3">
  <div class="card" style="text-align:center">
    <h2 style="justify-content:center"><span class="ico">🌡️</span>大霄温度</h2>
    <div class="big" style="color:{tcol}">{plain(f['temp'], 1)}</div>
    <div class="sub">{esc(f['zone'])} · 较前值 <span class="{delta_cls(f['changes'].get('temp_delta'))}">{signed(f['changes'].get('temp_delta'), 1)}</span></div>
  </div>
  <div class="card" style="text-align:center">
    <h2 style="justify-content:center"><span class="ico">📈</span>沪深300</h2>
    <div class="big">{num(pos.get('index_close'), 2)}</div>
    <div class="sub">日 {spct(f['changes'].get('hs_day_chg'), 2)}% · 20日 {spct(pos.get('index_chg_20d'), 2)}%</div>
  </div>
  <div class="card" style="text-align:center">
    <h2 style="justify-content:center"><span class="ico">🏦</span>两融 / 情绪</h2>
    <div class="big">{plain((margin.get('total_yi') or 0) / 10000, 2)}<small>万亿</small></div>
    <div class="sub">情绪 {plain(sent_cur.get('value'), 1)}（{esc(sent_cur.get('zone'))}）· 成交 {plain((sh.get('amount_yi') or 0) / 10000, 2)} 万亿</div>
  </div>
</div>

<div class="section">
  <div class="card">
    <h2><span class="ico">✅</span>今天可以做什么</h2>
    <div class="grid3">{do_html}</div>
  </div>
</div>

<div class="section">
  <div class="card">
    <h2><span class="ico">🚫</span>今天别做什么</h2>
    <div class="grid3">{dont_html}</div>
  </div>
</div>

<div class="section card">
  <h2><span class="ico">🏭</span>行业板块怎么操作（{esc(meta.get('count'))} 个行业ETF）</h2>
  <div class="hint">平均温度 {plain(meta.get('avg_temp'), 1)} · 钻石底区 {esc(zones.get('钻石底区', 0))} 个 / 合理区 {esc(zones.get('合理区', 0))} 个 / 地球顶区 {esc(zones.get('地球顶区', 0))} 个 · 贴合婴儿底 {esc(meta.get('baby_count'))} 个</div>
  <div class="grid3" style="margin-top:10px">
    <div class="action-card">
      <div class="n">LOW TEMP · {len(f.get('ind_low') or [])} 个</div>
      <h3>低估 → 可分批关注</h3>
      <p>{esc(low_names)}。按纪律分批，不一次性重仓。</p>
    </div>
    <div class="action-card">
      <div class="n">FAIR · {len(f.get('ind_mid') or [])} 个</div>
      <h3>合理/偏冷 → 观察或均衡持有</h3>
      <p>{esc(mid_names)}。等更冷或更热再调整。</p>
    </div>
    <div class="action-card dont">
      <div class="n">HIGH · {len(f.get('ind_high') or [])} 个</div>
      <h3>高位 → 不追/反弹减仓</h3>
      <p>{esc(high_names)}。高股息不等于便宜，不追高。</p>
    </div>
  </div>
  <div class="table-wrap" style="margin-top:10px"><table class="ind-table">
    <tr><th>行业</th><th>温度</th><th>区域</th><th>近1年</th><th>估值分位</th><th>今日资金</th><th>操作</th></tr>
    {industry_rows(f)}
  </table></div>
  <div class="hint" style="margin-top:6px">每个行业对应一只行业 ETF；完整逐行业解读见详细版。数据来自 jzzglod.site，不构成投资建议。</div>
</div>

<div class="section grid2">
  <div class="card">
    <h2><span class="ico">👀</span>盯这几个信号</h2>
    <ul class="clean watch">{watch_html}</ul>
  </div>
  <div class="card">
    <h2><span class="ico">💡</span>一句话记住</h2>
    <div class="stance" style="border-left-color:var(--gold)">
      <div class="verdict" style="margin:0;font-size:15px">
        温度 {plain(f['temp'], 1)} 在{esc(f['zone'])}，估值偏冷但指数位置分化；两融超 2 万亿线、情绪升温，<b>只分批、不追高、不加杠杆</b>；
        选股只看低温度好股票与盈利稳健+分红稳定的破净股；行业板块低估分批、高位（{esc('、'.join(x.get('industry') for x in (f.get('ind_high') or [])) or '无')}）不追。便宜不等于买入理由，等温度更冷或基本面确认再加码。
      </div>
    </div>
  </div>
</div>

{footer(f'<a href="{root}/detail.html">详细解读</a> · <a href="{root}/raw.html">原始图标版</a> · <a href="{root}/data/{esc(f["date"])}.json">下载当日原始 JSON</a>')}
"""
    return page(f"简版 · 李大霄每日报告 {f['date']}", body, root=root, active="simple")


# ---------- index hub ----------

def render_index(f, archive_links_by_kind):
    c = f["changes"]
    body = f"""
<header style="margin-bottom:14px">
  <h1>李大霄每日报告 <span style="color:var(--dim);font-size:14px;font-weight:400">· {esc(f['date'])}</span></h1>
  <div class="date">每天北京时间 21:30 自动生成 · 三份报告任意切换 · 生成于 {esc(f['generated_at'])}</div>
</header>

<div class="simple-hero" style="margin-bottom:12px">
  <div class="label">{esc(f['plan']['headline'])}</div>
  <div class="sub">{esc(f['summary'])}</div>
</div>

<div class="hub-grid">
  <a class="hub-card" href="simple.html">
    <div class="emoji">⚡</div>
    <h2>简版 · 一眼操作</h2>
    <p>30 秒看完：今天可以做什么、别做什么、盯哪些信号。适合每天先看这一页。</p>
    <div class="buttons"><span class="btn primary">打开简版 →</span></div>
  </a>
  <a class="hub-card" href="detail.html">
    <div class="emoji">📖</div>
    <h2>详细版 · 解读与建议</h2>
    <p>关键变化一览 + 逐项解读 + 规则化操作建议，包含温度、估值、两融、情绪、资金、宏观，以及 23 个行业板块逐行业解读。</p>
    <div class="buttons"><span class="btn">打开详细版 →</span></div>
  </a>
  <a class="hub-card" href="raw.html">
    <div class="emoji">📊</div>
    <h2>原始版 · 数据看板</h2>
    <p>把网站原始数据做成图标/图表：温度计、走势线、23 个行业板块温度卡、资金流条形图、好股票与破净表、宏观卡片。</p>
    <div class="buttons"><span class="btn">打开原始版 →</span></div>
  </a>
</div>

<div class="section card">
  <h2><span class="ico">📅</span>往期与数据</h2>
  <div class="archives">
    <b style="color:var(--dim)">简版：</b>{archive_links_by_kind.get('simple', '暂无')}<br>
    <b style="color:var(--dim)">详细版：</b>{archive_links_by_kind.get('detail', '暂无')}<br>
    <b style="color:var(--dim)">原始版：</b>{archive_links_by_kind.get('raw', '暂无')}<br>
    <b style="color:var(--dim)">JSON：</b><a href="data/{esc(f['date'])}.json">{esc(f['date'])}.json</a>
  </div>
</div>
{footer('数据来源：jzzglod.site 公开接口 · 仅供个人汇总参考 · 不构成投资建议')}
"""
    return page(f"李大霄每日报告 {f['date']}", body, root=".", active="index")


def build_archive_links(today: str, kind: str, limit: int = 7):
    links = ""
    count = 0
    if ARCHIVE.exists():
        for p in sorted(ARCHIVE.glob(f"{kind}-*.html"), reverse=True):
            if p.stem == f"{kind}-{today}":
                continue
            links += f'<a href="archive/{esc(p.name)}">{esc(p.stem.replace(kind + "-", ""))}</a>'
            count += 1
            if count >= limit:
                break
    return links or "暂无"


def write_wechat_payload(f):
    site_base = os.environ.get("SITE_URL", "").strip().rstrip("/")
    if not site_base:
        repo = os.environ.get("GITHUB_REPOSITORY", "")
        if "/" in repo:
            owner, name = repo.split("/", 1)
            site_base = f"https://{owner}.github.io/{name}"
    tail = ""
    if site_base:
        tail = (
            f"\n\n---\n"
            f"⚡ [简版·一眼操作]({site_base}/simple.html)\n\n"
            f"📖 [详细版·解读与建议]({site_base}/detail.html)\n\n"
            f"📊 [原始版·数据看板]({site_base}/raw.html)\n"
        )
    plan = f["plan"]
    low_sectors = "、".join(x.get("industry", "") for x in (f.get("ind_low") or [])[:5]) or "无"
    high_sectors = "、".join(x.get("industry", "") for x in (f.get("ind_high") or [])) or "无"
    desp = (
        f"## {f['stance']}\n\n"
        f"🌡️ 大霄温度 **{plain(f['temp'], 1)}**（{esc(f['zone'])}）｜📈 沪深300 **{num(f['pos'].get('index_close'), 2)}**（日 {spct(f['changes'].get('hs_day_chg'), 2)}%）\n\n"
        f"🔥 情绪 **{plain((f['sent'].get('current') or {}).get('value'), 1)}**（{esc((f['sent'].get('current') or {}).get('zone'))}）｜🏦 两融 **{num(f['margin'].get('total_yi'), 0)}亿**（{'超2万亿线' if f['margin'].get('daxiao_exceeded') else '低于2万亿线'}）\n\n"
        f"🏭 行业板块（{len(f.get('industries') or [])}个）：低估关注 **{low_sectors}**；高位不追 **{high_sectors}**\n\n"
        f"### ✅ 今天怎么做\n"
        + "".join(f"{i + 1}. {x}\n" for i, x in enumerate(plan["do"]))
        + "\n### 🚫 别做什么\n"
        + "".join(f"- {x}\n" for x in plan["dont"])
        + "\n### 👀 盯什么\n"
        + "".join(f"- {x}\n" for x in plan["watch"][:3])
        + tail
        + "\n> 自动生成，仅供个人参考，不构成投资建议。"
    )
    payload = {
        "date": f["date"],
        "title": f"李大霄日报 {f['date']}｜{f['stance']}（温度 {plain(f['temp'], 1)}）",
        "markdown": desp,
        "site_base": site_base,
    }
    (SITE / "latest.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return payload


def main():
    now = datetime.now(BJ)
    today = now.strftime("%Y-%m-%d")
    f = collect(now)

    ARCHIVE.mkdir(parents=True, exist_ok=True)
    DATA.mkdir(parents=True, exist_ok=True)

    raw_html = render_raw(f)
    detail_html = render_detail(f)
    simple_html = render_simple(f)

    (SITE / "raw.html").write_text(raw_html, encoding="utf-8")
    (SITE / "detail.html").write_text(detail_html, encoding="utf-8")
    (SITE / "simple.html").write_text(simple_html, encoding="utf-8")

    (ARCHIVE / f"raw-{today}.html").write_text(render_raw(f, root=".."), encoding="utf-8")
    (ARCHIVE / f"detail-{today}.html").write_text(render_detail(f, root=".."), encoding="utf-8")
    (ARCHIVE / f"simple-{today}.html").write_text(render_simple(f, root=".."), encoding="utf-8")

    (DATA / f"{today}.json").write_text(json.dumps(f["record"], ensure_ascii=False, indent=2), encoding="utf-8")

    links = {k: build_archive_links(today, k) for k in ["simple", "detail", "raw"]}
    (SITE / "index.html").write_text(render_index(f, links), encoding="utf-8")
    write_wechat_payload(f)

    c = f["changes"]
    print(
        f"OK {today} temp={plain(f['temp'], 1)} zone={f['zone']} stance={f['stance']} "
        f"good={f['good_count']} low={f['good_low_count']} broken={f['broken_count']} steady={f['broken_steady_count']} "
        f"amount_chg={spct(c['amount_chg_pct'], 2)}% margin_delta={signed(c['margin_delta'], 2)} "
        f"industries={len(f['industries'])} zones={f['industry_meta'].get('zones')} low={len(f['ind_low'])} high={len(f['ind_high'])}"
    )


if __name__ == "__main__":
    main()
