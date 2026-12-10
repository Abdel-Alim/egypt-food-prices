"""يبني مخرجات مشروع أسعار الغذاء: ملف Excel بلوحة مؤشرات، رسوم PNG، وأرقام JSON.

التشغيل:
    python src/build_outputs.py
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pipeline as pl  # noqa: E402

ROOT = pl.ROOT
IMG = ROOT / "images"
IMG.mkdir(exist_ok=True)
ACCENT = "#0f766e"
ACCENT2 = "#b45309"
GREY = "#64748b"


def _style(ax, title: str) -> None:
    ax.set_title(title, fontsize=12, fontweight="bold", loc="left", color="#0f172a")
    ax.grid(axis="y", alpha=0.25, linewidth=0.8)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.tick_params(labelsize=8, colors="#334155")


def chart_basket(idx: pd.DataFrame) -> Path:
    fig, ax = plt.subplots(figsize=(8.6, 3.3), dpi=160)
    x = [str(p) for p in idx.index]
    ax.plot(range(len(idx)), idx["basket_index"], color=ACCENT, linewidth=2)
    ax.fill_between(range(len(idx)), 100, idx["basket_index"], color=ACCENT, alpha=0.12)
    ax.set_xticks(range(0, len(idx), 6))
    ax.set_xticklabels(x[::6], rotation=45, ha="right")
    _style(ax, "Food basket index (Jan 2021 = 100), EGP")
    fig.tight_layout()
    p = IMG / "basket_index.png"
    fig.savefig(p, facecolor="white")
    plt.close(fig)
    return p


def chart_multiple(cum: pd.DataFrame) -> Path:
    fig, ax = plt.subplots(figsize=(7.6, 3.3), dpi=160)
    s = cum.sort_values("multiple")
    ax.barh(s["commodity"], s["multiple"], color=ACCENT)
    for y, v in enumerate(s["multiple"]):
        ax.text(v, y, f"  {v:.1f}x", va="center", fontsize=8, color="#0f172a")
    _style(ax, "Price multiple, first month to last month")
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", alpha=0.25)
    ax.set_xlim(0, s["multiple"].max() * 1.18)
    fig.tight_layout()
    p = IMG / "multiple.png"
    fig.savefig(p, facecolor="white")
    plt.close(fig)
    return p


def chart_yoy(y: pd.DataFrame) -> Path:
    fig, ax = plt.subplots(figsize=(7.6, 3.3), dpi=160)
    s = y.sort_values("yoy_pct")
    ax.barh(s["commodity"], s["yoy_pct"] * 100, color=ACCENT2)
    for i, v in enumerate(s["yoy_pct"] * 100):
        ax.text(v, i, f"  {v:.0f}%", va="center", fontsize=8, color="#0f172a")
    _style(ax, "Year-on-year change, latest 12 months (%)")
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", alpha=0.25)
    fig.tight_layout()
    p = IMG / "yoy.png"
    fig.savefig(p, facecolor="white")
    plt.close(fig)
    return p


def build_excel(metrics, w, idx, cum, y, usd, vol, clean_log) -> Path:
    out = ROOT / "dashboard.xlsx"
    with pd.ExcelWriter(out, engine="xlsxwriter") as xw:
        wb = xw.book
        ws = wb.add_worksheet("لوحة المؤشرات")
        t = wb.add_format({"bold": True, "font_size": 15, "font_color": "#0f766e"})
        sub = wb.add_format({"font_size": 9, "font_color": "#64748b"})
        lbl = wb.add_format({"font_size": 10, "font_color": "#334155"})
        num = wb.add_format({"bold": True, "font_size": 13, "num_format": "#,##0.0"})
        pct = wb.add_format({"bold": True, "font_size": 13, "num_format": "0.0%"})

        ws.write("A1", "أسعار الغذاء في مصر — لوحة مؤشرات", t)
        ws.write("A2", "WFP/HDX · 10 سلع أساسية · 2021-01 إلى 2026-10", sub)
        ws.set_landscape()
        ws.fit_to_pages(1, 1)
        ws.set_paper(9)

        kpis = [
            ("مؤشر سلة الغذاء (أساس 100)", metrics["basket_index_last"], num),
            ("إجمالي الزيادة في السلة منذ 2021", metrics["basket_cumulative_pct"], pct),
            ("تغيّر السلة آخر 12 شهر", metrics["basket_yoy_pct"], pct),
            ("تكلفة السلة أول شهر (جنيه)", metrics["basket_cost_first_egp"], num),
            ("تكلفة السلة آخر شهر (جنيه)", metrics["basket_cost_last_egp"], num),
            ("سلع زادت أكثر من 20% سنويًا", metrics["items_yoy_above_20"], num),
        ]
        for i, (k, v, f) in enumerate(kpis):
            ws.write(3 + i, 0, k, lbl)
            if v is None:
                ws.write(3 + i, 1, "غير متاح", lbl)
            else:
                ws.write(3 + i, 1, v, f)
        ws.set_column(0, 0, 42)
        ws.set_column(1, 1, 14)
        ws.set_column(2, 2, 3)

        w_out = w.copy()
        w_out.index = w_out.index.astype(str)
        w_out.to_excel(xw, sheet_name="أسعار شهرية", index=True)
        idx_out = idx.copy()
        idx_out.index = idx_out.index.astype(str)
        idx_out.to_excel(xw, sheet_name="مؤشر السلة", index=True)
        cum.to_excel(xw, sheet_name="الزيادة التراكمية", index=False)
        y.to_excel(xw, sheet_name="التغير السنوي", index=False)
        usd.to_excel(xw, sheet_name="جنيه مقابل دولار", index=False)
        vol.to_excel(xw, sheet_name="التقلب", index=False)
        pd.DataFrame(clean_log).to_excel(xw, sheet_name="سجل التنظيف", index=False)

        # رسم مؤشر السلة
        n = len(idx)
        ch = wb.add_chart({"type": "line"})
        ch.add_series({
            "name": "Basket index",
            "categories": ["مؤشر السلة", 1, 0, n, 0],
            "values": ["مؤشر السلة", 1, 1, n, 1],
            "line": {"color": "#0f766e", "width": 2.25},
        })
        ch.set_title({"name": "Food basket index (Jan 2021 = 100)"})
        ch.set_size({"width": 720, "height": 300})
        ws.insert_chart("D3", ch)

        ch2 = wb.add_chart({"type": "bar"})
        ch2.add_series({
            "name": "Multiple",
            "categories": ["الزيادة التراكمية", 1, 7, len(cum), 7],
            "values": ["الزيادة التراكمية", 1, 5, len(cum), 5],
            "fill": {"color": "#b45309"},
        })
        ch2.set_title({"name": "Price multiple 2021 to 2026"})
        ch2.set_size({"width": 720, "height": 320})
        ws.insert_chart("D19", ch2)

        ch3 = wb.add_chart({"type": "bar"})
        ch3.add_series({
            "name": "YoY %",
            "categories": ["التغير السنوي", 1, 1, len(y), 1],
            "values": ["التغير السنوي", 1, 4, len(y), 4],
            "fill": {"color": "#0f766e"},
        })
        ch3.set_title({"name": "Year-on-year change (%)"})
        ch3.set_size({"width": 720, "height": 320})
        ws.insert_chart("D35", ch3)
    return out


def main() -> None:
    raw = pl.load_raw()
    df, clean_log = pl.clean(raw)
    w = pl.basket_wide(df)
    idx = pl.basket_index(w)
    cum = pl.cumulative_change(w)
    y = pl.yoy(df)
    usd = pl.usd_vs_egp(df)
    vol = pl.volatility(df)
    metrics = pl.headline(df)

    chart_basket(idx)
    chart_multiple(cum)
    chart_yoy(y)
    build_excel(metrics, w, idx, cum, y, usd, vol, clean_log)

    (ROOT / "metrics.json").write_text(json.dumps(metrics, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(metrics, indent=2, ensure_ascii=False))
    print(cum.to_string())
    print(y.to_string())


if __name__ == "__main__":
    main()
