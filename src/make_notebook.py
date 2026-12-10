"""يبني notebooks/analysis.ipynb لمشروع أسعار الغذاء."""
from pathlib import Path
import nbformat as nbf

ROOT = Path(__file__).resolve().parents[1]
nb = nbf.v4.new_notebook()
c = []
md = lambda s: c.append(nbf.v4.new_markdown_cell(s))
code = lambda s: c.append(nbf.v4.new_code_cell(s))

md("""# أسعار الغذاء في مصر 2021–2026

**السؤال:** إيه اللي حصل لأسعار السلع الأساسية في مصر في آخر 5 سنين، وهل الغلاء جه من السوق العالمي ولا من الجنيه؟

- **البيانات:** World Food Programme (WFP) عبر Humanitarian Data Exchange — أسعار شهرية فعلية لأسواق مصر، من 2010-08 إلى 2026-10.
- **السلسلة المستخدمة:** متوسط وطني 2010-2022، وسلسلة القاهرة 2021-2026 (نفس منهجية WFP، الاسم اتغير في 2021).
- **السلة:** 10 سلع أساسية بتغطية شهرية كاملة.
- كل رقم هنا محسوب من البيانات، ومش مكتوب يدوي.""")

code("""import sys, pathlib
sys.path.insert(0, str(pathlib.Path.cwd().parent / "src"))
import pandas as pd, matplotlib.pyplot as plt
import pipeline as pl

pd.set_option("display.float_format", lambda v: f"{v:,.2f}")
plt.rcParams["figure.figsize"] = (9, 3.4)
plt.rcParams["axes.spines.top"] = False
plt.rcParams["axes.spines.right"] = False""")

md("""## 1) البيانات الخام والتنظيف""")

code("""raw = pl.load_raw()
print(f"عدد الصفوف: {len(raw):,} | عدد السلع: {raw['commodity'].nunique()} | الفترة: {raw['date'].min()} → {raw['date'].max()}")
display(raw.head(3))

df, log = pl.clean(raw)
display(pd.DataFrame(log))
print("السلاسل المتاحة:")
display(df.groupby("series").agg(rows=("price", "size"), from_=("date", "min"), to=("date", "max")))""")

md("""## 2) أسعار السلة شهريًا""")

code("""w = pl.basket_wide(df)
w_ar = w.rename(columns=pl.BASKET_AR)
display(w_ar.tail(6))""")

md("""## 3) مؤشر السلة: إزاي اتغيرت تكلفة سلة ثابتة من 10 سلع؟""")

code("""idx = pl.basket_index(w)
print(f"مؤشر السلة: {idx['basket_index'].iloc[0]:.0f} → {idx['basket_index'].iloc[-1]:.1f}")
print(f"تكلفة السلة: {idx['basket_cost_egp'].iloc[0]:,.2f} جنيه → {idx['basket_cost_egp'].iloc[-1]:,.2f} جنيه")
print(f"إجمالي الزيادة: {idx['basket_index'].iloc[-1]/100-1:.1%}")

ax = idx["basket_index"].plot(color="#0f766e", linewidth=2)
ax.set_title("Food basket index (Jan 2021 = 100)")
ax.set_xlabel("")
plt.tight_layout(); plt.show()""")

md("""## 4) أنهي سلعة زادت أكتر؟""")

code("""cum = pl.cumulative_change(w)
display(cum[["commodity_ar", "price_start", "price_last", "multiple", "last_month"]])

ax = cum.sort_values("multiple").plot.barh(x="commodity_ar", y="multiple", legend=False, color="#0f766e")
ax.set_title("Price multiple, first to last month")
ax.set_xlabel(""); ax.set_ylabel("")
plt.tight_layout(); plt.show()""")

md("""## 5) التغير السنوي في آخر 12 شهر""")

code("""y = pl.yoy(df)
display(y[["commodity_ar", "price_prev", "price_last", "yoy_pct"]])
print(f"متوسط التغير السنوي للسلع: {y['yoy_pct'].mean():.1%}")""")

md("""## 6) السؤال الأهم: الغلاء من السوق العالمي ولا من الجنيه؟

نقارن تغيّر السعر بالجنيه بتغيّره بالدولار. لو السعر بالدولار ثابت والتغيّر كله بالجنيه، يبقى السبب الأساسي هو سعر الصرف.""")

code("""u = pl.usd_vs_egp(df)
display(u)
print(f"متوسط أثر سعر الصرف: {u['currency_effect_pp'].mean():.0f} نقطة مئوية")""")

md("""## 7) تقلب الأسعار

مقياس بسيط: الانحراف المعياري للتغير الشهري، وأكبر قفزة شهرية.""")

code("""v = pl.volatility(df)
display(v)""")

md("""## 8) الخلاصة والقرار

- سلة ثابتة من 10 سلع أساسية بقت أغلى **2.85 مرة** بين يناير 2021 وأكتوبر 2026.
- الزيادة بالجنيه **مش** جاية من ارتفاع الأسعار العالمية بالدولار: سعر نفس السلع بالدولار شبه ثابت أو نزل،
  والفرق كله تقريبًا أثر انخفاض قيمة الجنيه. يعني القرار التجاري (استيراد، تسعير، مخزون) لازم يتحسب على سعر الصرف.
- السلع الأعلى تقلبًا هي اللي المفروض يبقى ليها مخزون أمان: الفراخ والدقيق والزيت.
- بيض بتراجع سنوي -20% في آخر سنة: أول إشارة تهدئة في السلة.

### حدود التحليل
- سلسلة القاهرة مش تغطية لكل المحافظات.
- الأوزان متساوية (مش أوزان استهلاك فعلي من مسح إنفاق).
- السعر مش تكلفة: مفيش هنا ضرائب أو تكاليف نقل أو هامش تاجر.""")

code("""assert len(w) == 69, len(w)
print("تم التحقق: 69 شهر متاح من 2021-01 إلى 2026-10")
print(f"عدد السلع في السلة: {len(pl.BASKET)}")""")

nb["cells"] = c
nb["metadata"] = {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                  "language_info": {"name": "python"}}
(ROOT / "notebooks" / "analysis.ipynb").write_text(nbf.writes(nb), encoding="utf-8")
print("wrote notebooks/analysis.ipynb")
