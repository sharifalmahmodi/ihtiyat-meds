"""Download the two public openFDA snapshots Ihtiyat scores from.

NDC directory bulk file + drug-shortages endpoint (paginated).
No API key needed at this volume; respect openFDA terms.
"""
import json
import sys
import urllib.request
import zipfile
from pathlib import Path

NDC_URL = "https://download.open.fda.gov/drug/ndc/drug-ndc-0001-of-0001.json.zip"
SHORTAGES_URL = "https://api.fda.gov/drug/shortages.json?limit=1000&skip={skip}"


def main(out_dir="data"):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    print("downloading NDC directory ...")
    zip_path = out / "ndc.zip"
    urllib.request.urlretrieve(NDC_URL, zip_path)
    with zipfile.ZipFile(zip_path) as zf:
        zf.extractall(out)
    print("downloading drug shortages ...")
    skip, page = 0, 0
    while True:
        with urllib.request.urlopen(SHORTAGES_URL.format(skip=skip)) as resp:
            payload = json.loads(resp.read().decode())
        (out / f"shortages-{page}.json").write_text(json.dumps(payload))
        total = payload["meta"]["results"]["total"]
        skip += len(payload["results"])
        page += 1
        if skip >= total:
            break
    print(f"done: {total} shortage records in {out}/")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "data")
