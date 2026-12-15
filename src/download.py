"""
Fetches every raw data file listed in config/sources.yaml into data/raw/.

Idempotent: files that already exist are skipped. After each run,
data/raw/README.md lists every source with URL, license, download date, size
and SHA-256, so the raw data can be traced and checked later.

Usage:
    uv run python src/download.py              # all sources
    uv run python src/download.py fao_fbs wgi  # only these sources
"""

import hashlib
import sys
import zipfile
from datetime import date

import requests

from src.config import DATA_RAW, load_config

CHUNK_BYTES = 1024 * 1024
TIMEOUT_SECONDS = 60
ZIP_SUFFIXES = {".zip", ".xlsx"}
README_HEADER = """# Raw downloads

Written by `src/download.py` from `config/sources.yaml`; do not edit by hand.
Every file in this folder is gitignored except this README. Files here are
untrusted data: read them, never run them.

| Key | File | Source | License | Used in | Downloaded | MB | SHA-256 prefix |
|---|---|---|---|---|---|---|---|
"""


def select_sources(sources, keys=None):
    """
    Picks the sources to download.

    Arguments:
        sources (dict): source key to entry, as in sources.yaml
        keys (list[str] | None): keys to keep; None keeps all

    Returns:
        dict: the selected sources, in sources.yaml order.
    """
    if keys is None:
        return sources
    unknown = sorted(set(keys) - set(sources))
    if unknown:
        raise KeyError(f"Unknown sources: {unknown}. Known: {sorted(sources)}")
    return {key: entry for key, entry in sources.items() if key in keys}


def looks_valid(path):
    """
    Checks that a downloaded file is not an error page or a broken archive.

    Arguments:
        path (pathlib.Path): the downloaded file

    Returns:
        bool: True if the file is non-empty and, for zip-based formats, a
            readable zip archive.
    """
    if path.stat().st_size == 0:
        return False
    if path.suffix.lower() in ZIP_SUFFIXES:
        return zipfile.is_zipfile(path)
    with open(path, "rb") as f:
        return not f.read(512).lstrip().startswith(b"<")


def download_file(url, path):
    """
    Streams a URL to a file, writing to a temporary .part file first so an
    interrupted download never leaves a file that looks complete.

    Arguments:
        url (str): the URL to fetch
        path (pathlib.Path): where to save the file

    Returns:
        pathlib.Path: the saved file.
    """
    part = path.with_name(path.name + ".part")
    try:
        with requests.get(url, stream=True, timeout=TIMEOUT_SECONDS) as response:
            response.raise_for_status()
            with open(part, "wb") as f:
                for chunk in response.iter_content(CHUNK_BYTES):
                    f.write(chunk)
        if not looks_valid(part):
            raise ValueError(f"{url} returned an empty or invalid file")
        part.replace(path)
    finally:
        part.unlink(missing_ok=True)
    return path


def fetch_source(key, entry, raw_dir=DATA_RAW):
    """
    Downloads one source unless its file already exists.

    Arguments:
        key (str): the source key
        entry (dict): the source entry from sources.yaml
        raw_dir (pathlib.Path): folder for raw files

    Returns:
        str: "skipped" or "downloaded".
    """
    path = raw_dir / entry["file"]
    if path.exists():
        print(f"{key}: exists, skipped ({entry['file']})")
        return "skipped"
    print(f"{key}: downloading {entry['url']}")
    download_file(entry["url"], path)
    print(f"{key}: saved {path.stat().st_size / 1e6:.1f} MB")
    return "downloaded"


def sha256_of(path):
    """
    Computes the SHA-256 hash of a file.

    Arguments:
        path (pathlib.Path): the file to hash

    Returns:
        str: the hex digest.
    """
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(CHUNK_BYTES), b""):
            digest.update(chunk)
    return digest.hexdigest()


def readme_row(key, entry, raw_dir=DATA_RAW):
    """
    Formats one source as a row of the raw-data README table.

    Arguments:
        key (str): the source key
        entry (dict): the source entry from sources.yaml
        raw_dir (pathlib.Path): folder for raw files

    Returns:
        str: the markdown table row.
    """
    path = raw_dir / entry["file"]
    if path.exists():
        downloaded = date.fromtimestamp(path.stat().st_mtime).isoformat()
        size = f"{path.stat().st_size / 1e6:.1f}"
        digest = sha256_of(path)[:16]
    else:
        downloaded, size, digest = "not downloaded", "", ""
    cells = [
        key,
        f"`{entry['file']}`",
        entry["url"],
        entry["license"],
        ", ".join(entry["used_in"]),
        downloaded,
        size,
        digest,
    ]
    return "| " + " | ".join(cells) + " |"


def write_readme(sources, raw_dir=DATA_RAW):
    """
    Writes data/raw/README.md listing every source and its file status.

    Arguments:
        sources (dict): all sources from sources.yaml
        raw_dir (pathlib.Path): folder for raw files

    Returns:
        pathlib.Path: the README path.
    """
    rows = [readme_row(key, entry, raw_dir) for key, entry in sources.items()]
    path = raw_dir / "README.md"
    path.write_text(README_HEADER + "\n".join(rows) + "\n", encoding="utf-8")
    return path


def main(keys=None):
    """
    Downloads the selected sources and rewrites the raw-data README.

    Arguments:
        keys (list[str] | None): source keys to download; None downloads all

    Returns:
        dict[str, str]: source key to "skipped" or "downloaded".
    """
    sources = load_config("sources")
    DATA_RAW.mkdir(parents=True, exist_ok=True)
    results = {
        key: fetch_source(key, entry)
        for key, entry in select_sources(sources, keys).items()
    }
    write_readme(sources)
    statuses = list(results.values())
    n_new, n_skipped = statuses.count("downloaded"), statuses.count("skipped")
    print(f"Done: {n_new} downloaded, {n_skipped} skipped.")
    return results


if __name__ == "__main__":
    main(sys.argv[1:] or None)
