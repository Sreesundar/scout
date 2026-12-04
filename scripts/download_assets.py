from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from urllib.error import URLError, HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "assets" / "asset_manifest.json"
USER_AGENT = "SCOUT-Student-Fan-Project/1.0"


def download(url: str, destination: Path, force: bool = False) -> bool:
    if destination.exists() and destination.stat().st_size > 500 and not force:
        print(f"[cached] {destination.relative_to(ROOT)}")
        return True

    destination.parent.mkdir(parents=True, exist_ok=True)
    request = Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(1, 4):
        try:
            with urlopen(request, timeout=25) as response:
                content = response.read()
                content_type = response.headers.get("Content-Type", "")
            if len(content) < 500:
                raise ValueError("The response was unexpectedly small.")
            if not (
                content.startswith(b"\x89PNG\r\n\x1a\n")
                or content.startswith(b"\xff\xd8\xff")
                or content[:4] == b"RIFF"
            ):
                raise ValueError(f"Response is not a PNG/JPEG/WebP image ({content_type}).")
            destination.write_bytes(content)
            print(f"[done]   {destination.relative_to(ROOT)} ({len(content):,} bytes)")
            return True
        except (HTTPError, URLError, TimeoutError, ValueError, OSError) as exc:
            print(f"[retry {attempt}/3] {url}: {exc}")
            if attempt < 3:
                time.sleep(attempt)
    print(f"[missing] {destination.relative_to(ROOT)}")
    return False


def main() -> int:
    parser = argparse.ArgumentParser(description="Install the S.C.O.U.T. visual asset pack.")
    parser.add_argument("--force", action="store_true", help="Redownload existing files.")
    args = parser.parse_args()

    if not MANIFEST.exists():
        print(f"Asset manifest not found: {MANIFEST}")
        return 2

    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    ok = 0
    failed = 0

    for relative_path, upstream_filename in manifest.get("assets", []):
        url = manifest["rawBase"] + upstream_filename
        if download(url, ROOT / "assets" / relative_path, args.force):
            ok += 1
        else:
            failed += 1

    for item in manifest.get("artwork", []):
        if download(item["url"], ROOT / "assets" / item["path"], args.force):
            ok += 1
        else:
            failed += 1

    print()
    print(f"Asset pack: {ok} installed/cached, {failed} missing.")
    print("S.C.O.U.T. can still start without every image; missing images use styled fallbacks.")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
