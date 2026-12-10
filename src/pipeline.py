"""خط معالجة أسعار الغذاء في مصر (WFP / HDX).

المصدر: World Food Programme — Egypt Food Prices (HDX)
https://data.humdata.org/dataset/wfp-food-prices-for-egypt
"""
from __future__ import annotations

import os
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW_CSV = ROOT / "data" / "raw" / "wfp_food_prices_egy.csv"

# سلة الغذاء الأساسية: عشر سلع بتغطية شهرية كاملة من 2021-01 إلى 2026-10
BASKET = [
    "Wheat flour (unpacked, 72%)",
    "Rice",
    "Pasta",
    "Beans (fava, dry)",
    "Lentils",
    "Sugar",
    "Oil (cotton)",
    "Eggs (medium size)",
    "Milk (fresh)",
    "Meat (chicken, farm)",
]

BASKET_AR = {
    "Wheat flour (unpacked, 72%)": "دقيق فاخر (كيلو)",
    "Rice": "أرز (كيلو)",
    "Pasta": "مكرونة (كيلو)",
    "Beans (fava, dry)": "فول ناشف (كيلو)",
    "Lentils": "عدس (كيلو)",
    "Sugar": "سكر (كيلو)",
    "Oil (cotton)": "زيت قطن (800 جرام)",
    "Eggs (medium size)": "بيض (بيضة)",
    "Milk (fresh)": "لبن طازج (كيلو)",
    "Meat (chicken, farm)": "فراخ مزرعة (كيلو)",
}


def load_raw(path: Path | str | None = None) -> pd.DataFrame:
    path = Path(path or os.environ.get("WFP_RAW", RAW_CSV))
    df = pd.read_csv(path)
    df.columns = [c.strip().lower() for c in df.columns]
    return df


def clean(df: pd.DataFrame) -> tuple[pd.DataFrame, list[dict]]:
    """ينظّف ويعيد (الجدول النظيف، سجل القواعد)."""
    log: list[dict] = []

    def step(rule: str, before: int, after: int) -> None:
        log.append({"rule": rule, "rows_removed": before - after, "rows_left": after})

    df = df.copy()
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df["market"] = df["market"].astype(str).str.strip()
    df["commodity"] = df["commodity"].astype(str).str.strip()
    df["unit"] = df["unit"].astype(str).str.strip()

    before = len(df)
    df = df.dropna(subset=["date", "price"])
    step("حذف صفوف بلا تاريخ أو سعر", before, len(df))

    before = len(df)
    df = df[df["price"] > 0]
    step("استبعاد الأسعار الصفرية أو السالبة", before, len(df))

    before = len(df)
    df = df.drop_duplicates(subset=["date", "market", "commodity", "unit", "price"])
    step("حذف الصفوف المكررة", before, len(df))

    df["month"] = df["date"].dt.to_period("M")
    df["series"] = df["market"].map(
        {"National Average": "متوسط وطني 2010-2022", "Cairo (national average)": "القاهرة 2021-2026"}
    ).fillna(df["market"])
    return df, log


def basket_wide(df: pd.DataFrame) -> pd.DataFrame:
    """جدول شهري: سعر كل سلعة من السلة (EGP) من 2021-01."""
    d = df[df["commodity"].isin(BASKET) & (df["date"] >= "2021-01-01")]
    w = d.pivot_table(index="month", columns="commodity", values="price", aggfunc="last")
    w = w[BASKET].dropna(how="all")
    return w


def basket_index(w: pd.DataFrame) -> pd.DataFrame:
    """مؤشر سلة متساوي الأوزان، أساس أول شهر متاح = 100."""
    base = w.iloc[0]
    idx = (w / base * 100).mean(axis=1)
    out = pd.DataFrame({"basket_index": idx.round(1)})
    out["basket_cost_egp"] = w.sum(axis=1).round(2)
    out["items_priced"] = w.notna().sum(axis=1)
    return out


def cumulative_change(w: pd.DataFrame) -> pd.DataFrame:
    """الزيادة التراكمية لكل سلعة من أول شهر متاح لآخر شهر متاح لها."""
    out = pd.DataFrame({
        "commodity": w.columns,
        "price_start": [w[c].dropna().iloc[0] for c in w.columns],
        "price_last": [w[c].dropna().iloc[-1] for c in w.columns],
        "first_month": [str(w[c].dropna().index[0]) for c in w.columns],
        "last_month": [str(w[c].dropna().index[-1]) for c in w.columns],
    })
    out["multiple"] = out["price_last"] / out["price_start"]
    out["change_pct"] = out["multiple"] - 1
    out["commodity_ar"] = out["commodity"].map(BASKET_AR)
    return out.sort_values("multiple", ascending=False)


def yoy(df: pd.DataFrame) -> pd.DataFrame:
    """التغير السنوي لآخر 12 شهر لكل سلعة في السلة."""
    w = basket_wide(df)
    last = w.index.max()
    prev = last - 12
    if prev not in w.index:
        prev = w.index[w.index <= prev].max()
    rows = []
    for c in BASKET:
        a, b = w.loc[prev, c], w.loc[last, c]
        if pd.notna(a) and pd.notna(b):
            rows.append({"commodity": c, "commodity_ar": BASKET_AR[c],
                         "price_prev": a, "price_last": b, "yoy_pct": b / a - 1})
    return pd.DataFrame(rows).sort_values("yoy_pct", ascending=False)


def usd_vs_egp(df: pd.DataFrame) -> pd.DataFrame:
    """مقارنة تغيّر السعر بالجنيه مقابل تغيّره بالدولار (أثر سعر الصرف)."""
    d = df[df["commodity"].isin(BASKET) & (df["date"] >= "2021-01-01")]
    w_egp = d.pivot_table(index="month", columns="commodity", values="price", aggfunc="last")[BASKET]
    w_usd = d.pivot_table(index="month", columns="commodity", values="usdprice", aggfunc="last")[BASKET]
    out = pd.DataFrame({
        "commodity_ar": [BASKET_AR[c] for c in BASKET],
        "egp_change_pct": [w_egp[c].dropna().iloc[-1] / w_egp[c].dropna().iloc[0] - 1 for c in BASKET],
        "usd_change_pct": [w_usd[c].dropna().iloc[-1] / w_usd[c].dropna().iloc[0] - 1 for c in BASKET],
    })
    out["currency_effect_pp"] = (out["egp_change_pct"] - out["usd_change_pct"]) * 100
    return out.sort_values("egp_change_pct", ascending=False)


def volatility(df: pd.DataFrame) -> pd.DataFrame:
    w = basket_wide(df)
    m = w.pct_change(fill_method=None).dropna()
    out = pd.DataFrame({
        "commodity_ar": [BASKET_AR[c] for c in BASKET],
        "avg_monthly_change_std": [m[c].std() * 100 for c in BASKET],
        "max_monthly_jump": [m[c].max() * 100 for c in BASKET],
    })
    return out.sort_values("avg_monthly_change_std", ascending=False)


def headline(df: pd.DataFrame) -> dict:
    w = basket_wide(df)
    idx = basket_index(w)
    last = idx.index.max()
    first = idx.index.min()
    y = yoy(df)
    basket_yoy = None
    prev = last - 12
    if prev in idx.index:
        basket_yoy = idx.loc[last, "basket_index"] / idx.loc[prev, "basket_index"] - 1
    return {
        "months": int(len(w)),
        "first_month": str(first),
        "last_month": str(last),
        "basket_index_first": float(idx.loc[first, "basket_index"]),
        "basket_index_last": float(idx.loc[last, "basket_index"]),
        "basket_cumulative_pct": float(idx.loc[last, "basket_index"] / idx.loc[first, "basket_index"] - 1),
        "basket_yoy_pct": None if basket_yoy is None else float(basket_yoy),
        "basket_cost_first_egp": float(idx.loc[first, "basket_cost_egp"]),
        "basket_cost_last_egp": float(idx.loc[last, "basket_cost_egp"]),
        "rows_raw": int(len(df)),
        "rows_clean": int(len(df)),
        "commodities_total": int(df["commodity"].nunique()),
        "avg_yoy_items": float(y["yoy_pct"].mean()) if len(y) else None,
        "items_yoy_above_20": int((y["yoy_pct"] > 0.20).sum()),
    }
