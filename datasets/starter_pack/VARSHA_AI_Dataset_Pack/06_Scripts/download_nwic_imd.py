"""Download the official NWIC/IMD district-wise daily rainfall CSV."""
from pathlib import Path
import requests

URL = (
    "https://nwdp.nwic.gov.in/dataset/9380580f-9bf0-4708-9773-0cea3cbc595a/"
    "resource/8752174f-1d17-4aaf-8058-2eb396f50157/download/"
    "rainfall_districtwise_daily_imd.csv"
)
OUT = Path(__file__).resolve().parents[1] / "01_IMD_District_Rainfall" / "rainfall_districtwise_daily_imd.csv"
OUT.parent.mkdir(parents=True, exist_ok=True)

r = requests.get(URL, timeout=180, headers={"User-Agent": "VARSHA-AI-dataset-fetch/1.0"})
r.raise_for_status()
content_type = r.headers.get("content-type", "").lower()
if "text/html" in content_type or not r.content[:1000].lower().count(b","):
    raise RuntimeError("The portal did not return a CSV. Open the NWIC dataset page and use its Download link.")
OUT.write_bytes(r.content)
print(f"Saved {len(r.content):,} bytes to: {OUT}")
