"""Tests for src/download.py, using a local HTTP server instead of the web."""

import functools
import hashlib
import http.server
import re
import threading
import zipfile

import pytest
import requests

from src import download
from src.config import load_config


@pytest.fixture
def server(tmp_path):
    """
    Serves files from a temporary folder over HTTP on a free local port.

    Arguments:
        tmp_path (pathlib.Path): pytest's temporary folder

    Returns:
        tuple[str, pathlib.Path]: the base URL and the served folder.
    """
    root = tmp_path / "served"
    root.mkdir()
    handler = functools.partial(
        http.server.SimpleHTTPRequestHandler, directory=str(root)
    )
    handler.log_message = lambda *args: None
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_port}", root
    httpd.shutdown()


def make_zip(path):
    """
    Writes a small valid zip file.

    Arguments:
        path (pathlib.Path): where to write it

    Returns:
        pathlib.Path: the zip path.
    """
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("data.csv", "a,b\n1,2\n")
    return path


def entry(url, file):
    """
    Builds a minimal sources.yaml entry.

    Arguments:
        url (str): the source URL
        file (str): the target file name

    Returns:
        dict: the entry.
    """
    return {"url": url, "file": file, "license": "CC0", "used_in": ["baseline"]}


def test_select_sources_keeps_order_and_rejects_unknown():
    """
    Tests that selection keeps config order and fails on unknown keys.
    """
    sources = {"a": 1, "b": 2, "c": 3}
    assert list(download.select_sources(sources, ["c", "a"])) == ["a", "c"]
    assert download.select_sources(sources) is sources
    with pytest.raises(KeyError, match="'x'"):
        download.select_sources(sources, ["a", "x"])


def test_looks_valid(tmp_path):
    """
    Tests that error pages, empty files and broken zips are rejected.
    """
    good_zip = make_zip(tmp_path / "good.zip")
    html_zip = tmp_path / "html.zip"
    html_zip.write_text("<!DOCTYPE html><html>Not found</html>")
    html_csv = tmp_path / "page.csv"
    html_csv.write_text("  <html>error</html>")
    good_csv = tmp_path / "good.csv"
    good_csv.write_text("a,b\n1,2\n")
    empty = tmp_path / "empty.csv"
    empty.write_text("")
    assert download.looks_valid(good_zip) and download.looks_valid(good_csv)
    assert not any(download.looks_valid(p) for p in (html_zip, html_csv, empty))


def test_download_file_writes_file_without_part(server, tmp_path):
    """
    Tests a successful download leaves the file and no .part file.
    """
    base, root = server
    make_zip(root / "x.zip")
    out = download.download_file(f"{base}/x.zip", tmp_path / "x.zip")
    assert out.read_bytes() == (root / "x.zip").read_bytes()
    assert not (tmp_path / "x.zip.part").exists()


def test_download_file_404_leaves_nothing(server, tmp_path):
    """
    Tests that an HTTP error raises and leaves no file behind.
    """
    base, _ = server
    with pytest.raises(requests.HTTPError):
        download.download_file(f"{base}/missing.zip", tmp_path / "m.zip")
    assert list(tmp_path.glob("m.zip*")) == []


def test_download_file_invalid_content_leaves_nothing(server, tmp_path):
    """
    Tests that an error page served as a zip raises and leaves no file.
    """
    base, root = server
    (root / "bad.zip").write_text("<html>Access denied</html>")
    with pytest.raises(ValueError, match="invalid file"):
        download.download_file(f"{base}/bad.zip", tmp_path / "bad.zip")
    assert list(tmp_path.glob("bad.zip*")) == []


def test_fetch_source_downloads_then_skips(server, tmp_path, capsys):
    """
    Tests that a second run skips a file that already exists.
    """
    base, root = server
    make_zip(root / "x.zip")
    src = entry(f"{base}/x.zip", "x.zip")
    assert download.fetch_source("x", src, tmp_path) == "downloaded"
    assert download.fetch_source("x", src, tmp_path) == "skipped"
    assert "exists, skipped" in capsys.readouterr().out


def test_sha256_of(tmp_path):
    """
    Tests the hash against hashlib on a known string.
    """
    path = tmp_path / "f.txt"
    path.write_bytes(b"food security")
    assert download.sha256_of(path) == hashlib.sha256(b"food security").hexdigest()


def test_write_readme_lists_present_and_missing(tmp_path):
    """
    Tests that the README has one row per source with the right status.
    """
    make_zip(tmp_path / "x.zip")
    sources = {
        "here": entry("https://example.org/x.zip", "x.zip"),
        "gone": entry("https://example.org/y.zip", "y.zip"),
    }
    text = download.write_readme(sources, tmp_path).read_text()
    rows = [line for line in text.splitlines() if line.startswith("| here")]
    assert len(rows) == 1 and re.search(r"\d{4}-\d{2}-\d{2}", rows[0])
    assert "| gone | `y.zip` |" in text and "not downloaded" in text


def test_repo_sources_are_complete():
    """
    Tests that every entry in sources.yaml has all fields and a unique file.
    """
    sources = load_config("sources")
    for key, src in sources.items():
        assert {"url", "file", "description", "license", "used_in"} <= set(src), key
        assert src["url"].startswith("https://"), key
        assert src["used_in"], key
    files = [src["file"] for src in sources.values()]
    assert len(files) == len(set(files))
