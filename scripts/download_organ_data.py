"""Download public datasets for the kidney, liver, lung and heart models.

  heart  → Medical Segmentation Decathlon Task02_Heart (~435 MB tar, 20 MRIs)
  liver  → Medical Segmentation Decathlon Task03_Liver (~29 GB tar, 131 CTs)
  lung   → Medical Segmentation Decathlon Task06_Lung  (~9 GB tar, 63 CTs)
  kidney → KiTS23 (~30 GB, 489 CTs)

Pass ``--cases N`` to fetch only a small sample (N image/label pairs) instead of
the whole dataset. For MSD this reads the uncompressed tar's headers with HTTP
range requests and downloads just the chosen members; for KiTS23 it fetches
individual cases.

Examples:
  python scripts/download_organ_data.py --organ lung --cases 4
  python scripts/download_organ_data.py --organ kidney --cases 3
  python scripts/download_organ_data.py --organ liver          # full dataset
"""

from __future__ import annotations

import argparse
import http.client
import json
import subprocess
import sys
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

from tqdm import tqdm

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from neuro.config import load_config
from neuro.organs import get_organ

MSD_TASKS = {"heart": "Task02_Heart", "liver": "Task03_Liver", "lung": "Task06_Lung"}
KITS_IMAGE_URL = (
    "https://huggingface.co/datasets/neheller/KiTS-Challenge-Imaging/resolve/main/images/"
    "case_{n:05d}.nii.gz"
)
KITS_LABEL_URL = (
    "https://raw.githubusercontent.com/neheller/kits23/main/dataset/"
    "case_{n:05d}/segmentation.nii.gz"
)
CHUNK = 1 << 20


# ---- MSD: full download ------------------------------------------------------


def msd_url(task: str) -> str:
    from monai.apps.datasets import DecathlonDataset

    return DecathlonDataset.resource[task]


def download_msd(task: str, dest: Path) -> None:
    from monai.apps.datasets import DecathlonDataset
    from monai.apps.utils import download_and_extract

    tar = dest / f"{task}.tar"
    download_and_extract(
        url=msd_url(task), filepath=tar, output_dir=dest, hash_val=DecathlonDataset.md5[task]
    )
    tar.unlink(missing_ok=True)


# ---- MSD: sampled download via HTTP range requests ---------------------------


class RangeReader:
    """Keep-alive HTTPS connection that reads byte ranges of one URL."""

    def __init__(self, url: str) -> None:
        parts = urlsplit(url)
        self.host, self.path = parts.netloc, parts.path
        self.conn = http.client.HTTPSConnection(self.host, timeout=60)

    def get(self, start: int, length: int) -> http.client.HTTPResponse:
        for attempt in range(3):
            try:
                self.conn.request(
                    "GET", self.path, headers={"Range": f"bytes={start}-{start + length - 1}"}
                )
                resp = self.conn.getresponse()
                if resp.status != 206:
                    raise OSError(f"range request failed: HTTP {resp.status}")
                return resp
            except (http.client.HTTPException, OSError):
                self.conn.close()
                self.conn = http.client.HTTPSConnection(self.host, timeout=60)
                if attempt == 2:
                    raise
        raise AssertionError("unreachable")

    def read(self, start: int, length: int) -> bytes:
        return self.get(start, length).read()


def _octal(field: bytes) -> int:
    text = field.rstrip(b"\0 ").decode("ascii").strip()
    return int(text, 8) if text else 0


def index_tar(reader: RangeReader) -> list[dict[str, int | str]]:
    """List regular-file members (name, data offset, size) by reading headers only."""
    members: list[dict[str, int | str]] = []
    offset = 0
    long_name: str | None = None
    with tqdm(desc="indexing tar headers", unit=" entries") as bar:
        while True:
            header = reader.read(offset, 512)
            if len(header) < 512 or header == b"\0" * 512:
                break
            size = _octal(header[124:136])
            typeflag = header[156:157]
            name = header[0:100].rstrip(b"\0").decode("utf-8", "replace")
            prefix = header[345:500].rstrip(b"\0").decode("utf-8", "replace")
            if header[257:262] == b"ustar" and prefix:
                name = f"{prefix}/{name}"
            data_offset = offset + 512
            if typeflag == b"L":  # GNU long name for the next entry
                long_name = reader.read(data_offset, size).rstrip(b"\0").decode("utf-8")
            elif typeflag == b"x":  # pax header: may carry path=
                for line in reader.read(data_offset, size).decode("utf-8").splitlines():
                    _, _, kv = line.partition(" ")
                    if kv.startswith("path="):
                        long_name = kv[5:]
            else:
                if typeflag in (b"0", b"\0"):
                    members.append(
                        {"name": long_name or name, "offset": data_offset, "size": size}
                    )
                long_name = None
            offset = data_offset + (size + 511) // 512 * 512
            bar.update(1)
    return members


def sample_msd(task: str, dest: Path, cases: int) -> None:
    reader = RangeReader(msd_url(task))
    index_path = dest / f"{task}.tar-index.json"
    if index_path.is_file():
        members = json.loads(index_path.read_text())
    else:
        members = index_tar(reader)
        index_path.write_text(json.dumps(members))

    by_name = {str(m["name"]): m for m in members}
    pairs = []
    for name, m in by_name.items():
        parts = name.split("/")
        if len(parts) != 3 or parts[1] != "imagesTr" or parts[2].startswith("."):
            continue
        label = by_name.get(f"{parts[0]}/labelsTr/{parts[2]}")
        if label:
            pairs.append((m, label))
    if not pairs:
        raise RuntimeError(f"No imagesTr/labelsTr pairs found in {task}.tar")

    # Smallest volumes first: fewer slices, quicker to fetch and train on.
    pairs.sort(key=lambda p: int(p[0]["size"]))
    chosen = pairs[:cases]
    total = sum(int(m["size"]) for pair in chosen for m in pair)
    print(f"Fetching {len(chosen)} of {len(pairs)} cases ({total / 1e6:.0f} MB) from {task}.tar")
    with tqdm(total=total, unit="B", unit_scale=True, desc="download") as bar:
        for pair in chosen:
            for m in pair:
                out = dest / str(m["name"])
                if out.is_file() and out.stat().st_size == int(m["size"]):
                    bar.update(int(m["size"]))
                    continue
                out.parent.mkdir(parents=True, exist_ok=True)
                tmp = out.with_name(f".partial.{out.name}")
                resp = reader.get(int(m["offset"]), int(m["size"]))
                with tmp.open("wb") as f:
                    while chunk := resp.read(CHUNK):
                        f.write(chunk)
                        bar.update(len(chunk))
                if tmp.stat().st_size != int(m["size"]):
                    raise OSError(f"Truncated download: {m['name']}")
                tmp.replace(out)


# ---- KiTS23 ------------------------------------------------------------------


def _fetch(url: str, out: Path, bar: tqdm | None = None) -> None:
    if out.is_file():
        return
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(f".partial.{out.name}")
    with urllib.request.urlopen(url, timeout=60) as resp, tmp.open("wb") as f:
        while chunk := resp.read(CHUNK):
            f.write(chunk)
            if bar is not None:
                bar.update(len(chunk))
    tmp.replace(out)


def sample_kits(dest: Path, cases: int) -> None:
    root = dest / "kits23" / "dataset"
    with tqdm(unit="B", unit_scale=True, desc="download") as bar:
        for n in range(cases):
            case = root / f"case_{n:05d}"
            _fetch(KITS_LABEL_URL.format(n=n), case / "segmentation.nii.gz")
            _fetch(KITS_IMAGE_URL.format(n=n), case / "imaging.nii.gz", bar)
            print(f"  case_{n:05d} ok")


def download_kits(dest: Path) -> None:
    repo = dest / "kits23"
    if not repo.is_dir():
        subprocess.run(
            ["git", "clone", "--depth", "1", "https://github.com/neheller/kits23", str(repo)],
            check=True,
        )
    subprocess.run([sys.executable, "-m", "pip", "install", "-e", str(repo)], check=True)
    subprocess.run(["kits23_download_data"], check=True, cwd=repo)


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    p.add_argument("--organ", required=True, choices=["kidney", "liver", "lung", "heart"])
    p.add_argument("--cases", type=int, default=None, help="Fetch only N cases (sample mode)")
    args = p.parse_args()

    organ = get_organ(args.organ)
    dest = ROOT / load_config(organ.config_path)["prepare"]["raw_root"]
    dest.mkdir(parents=True, exist_ok=True)
    scope = f"{args.cases} cases of" if args.cases else "all of"
    print(f"Downloading {scope} {organ.dataset} into {dest}")

    if args.organ in MSD_TASKS:
        if args.cases:
            sample_msd(MSD_TASKS[args.organ], dest, args.cases)
        else:
            download_msd(MSD_TASKS[args.organ], dest)
    elif args.cases:
        sample_kits(dest, args.cases)
    else:
        download_kits(dest)

    print(f"Done. Next: python scripts/prepare_volumes.py --organ {args.organ}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
