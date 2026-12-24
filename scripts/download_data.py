"""Download the six NHANES August 2021 - August 2023 files used by SleepWise into data/raw/.

Usage:  python scripts/download_data.py
"""
from pathlib import Path
import sys
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from sleepwise.data import CDC_URL, FILES  # noqa: E402

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    for name in FILES:
        target = RAW / f"{name}.xpt"
        if target.exists():
            print(f"{name}: already downloaded")
            continue
        url = CDC_URL.format(name=name)
        print(f"{name}: downloading {url}")
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req) as resp, open(target, "wb") as f:
            f.write(resp.read())
    print("done:", sorted(p.name for p in RAW.glob("*.xpt")))


if __name__ == "__main__":
    main()
