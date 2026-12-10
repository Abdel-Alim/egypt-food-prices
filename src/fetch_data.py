"""تحميل بيانات أسعار الغذاء في مصر من HDX (World Food Programme).

المصدر: https://data.humdata.org/dataset/wfp-food-prices-for-egypt
التشغيل: python src/fetch_data.py
"""
from pathlib import Path
import urllib.request

URL = ("https://data.humdata.org/dataset/230e991f-3438-4763-8044-e424b5a67bec/"
       "resource/561cea27-29af-40b8-bf3f-633c734cecb2/download/wfp_food_prices_egy.csv")
OUT = Path(__file__).resolve().parents[1] / "data" / "raw" / "wfp_food_prices_egy.csv"


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    print(f"downloading {URL}")
    with urllib.request.urlopen(URL, timeout=120) as r:
        OUT.write_bytes(r.read())
    print(f"saved {OUT} ({OUT.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
