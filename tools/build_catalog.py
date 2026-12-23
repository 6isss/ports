#!/usr/bin/env python3
"""Build the PortMaster V3 catalog for the 6is69-Ports custom source.

Reads every release zip in zips/ (each zip carries its own <portid>/port.json),
the images in screenshots/ (named <portid>.<type>.<png|jpg>), and regenerates:

    ports.json              PortMaster V3 catalog  {"ports": {...}, "utils": {...}}
    images.zip              screenshots/covers, named <portid>.<type>.<ext>
    010_6is69.source.json   the file users drop into PortMaster/config/
                            (last_checked is stamped with the system date, YYYY-MM-DD)
    tools/catalog_state.json  remembers date_added/date_updated per zip

It then prints the list of files to upload as assets on the GitHub Release
tagged `ports-latest` (the download URLs in ports.json point there).

Usage:
    python3 tools/build_catalog.py --owner <github-user> [--repo ports]
    python3 tools/build_catalog.py --check     # verify generated files only

The GitHub owner defaults to the clearly-marked placeholder YOUR_GITHUB_USER
(override with --owner or the PORTS_GITHUB_OWNER environment variable).
Only the Python standard library is required.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import zipfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ZIPS_DIR = ROOT / "zips"
IMAGES_DIR = ROOT / "screenshots"
STATE_FILE = ROOT / "tools" / "catalog_state.json"

PORTS_JSON = ROOT / "ports.json"
IMAGES_ZIP = ROOT / "images.zip"
SOURCE_FILE = ROOT / "010_6is69.source.json"

SOURCE_PREFIX = "6is69"
SOURCE_NAME = "6is69-Ports"
SOURCE_API = "PortMasterV3"

DEFAULT_OWNER = "YOUR_GITHUB_USER"  # placeholder: replace with --owner <name>
DEFAULT_REPO = "ports"
DEFAULT_TAG = "ports-latest"

# GitHub release-asset names: only these characters survive upload un-mangled.
ASSET_NAME_RE = re.compile(r"^[A-Za-z0-9._-]+$")
IMAGE_RE = re.compile(r"^(screenshot|cover[^/]*)\.(png|jpg|jpeg)$", re.IGNORECASE)

# Fixed timestamp so identical images always produce identical images.zip bytes.
ZIP_EPOCH = (2020, 1, 1, 0, 0, 0)

# Stable key order for attr (matches the official PortMaster V3 catalog fields).
ATTR_ORDER = [
    "title",
    "porter",
    "desc",
    "desc_md",
    "inst",
    "inst_md",
    "genres",
    "image",
    "rtr",
    "exp",
    "runtime",
    "store",
    "availability",
    "reqs",
    "arch",
    "min_glibc",
]

# Site-side attr overrides, applied after the zip's port.json is read.
# Everything else still comes from the zip; keep it short and explain why per
# entry.
ATTR_OVERRIDES = {
    # No "Port by ..." byline on the card (empty porter list hides it).
    "kingdomtwocrowns": {
        "porter": [],
    },
    # No byline on the card; the genre badges (adventure, platformer) come from the zip.
    "neva": {
        "porter": [],
    },
    # Socket's port.json declares availability "full" (rtr: true), but the port
    # bundles no game data: the first launch builds socket.pck from your own
    # Socket 0.11.1 APK. The catalog marks it "paid" ("Paid game · needs your
    # files" on the site), clears rtr, uses the "frontend" genre badge, and
    # hides the byline.
    "socket": {
        "availability": "paid",
        "rtr": False,
        "genres": ["frontend"],
        "porter": [],
    },
    # The package README (installation step 4) states the port needs the Steam
    # build for Windows because it uses only spindle.pck from it; the zip's
    # port.json "inst" still says "copy your legally acquired spindle.pck".
    # port.json also has no availability field, but the port ships no game data
    # (you supply spindle.pck). Title drops the "(custom ARM64 build)" suffix
    # and the card shows no byline.
    "spindle_portmaster": {
        "availability": "paid",
        "title": "Spindle",
        "porter": [],
        "inst": (
            "Extract this manual SD-card package at the card root. The port needs the Steam build "
            "for Windows: it uses only the spindle.pck file from that build; the Windows executable, "
            "Steam DLLs and Steam client files are not used. Copy spindle.pck (Spindle.pck or other "
            "case variants work; there must be exactly one pack) into ports/spindle/gamedata, then "
            "launch Spindle from Ports and let the first-launch artwork preparation finish. The "
            "original game pack and saves are preserved; later launches skip conversion. Match the "
            "existing ROMS/Ports directory capitalization on case-sensitive cards. This is not an "
            "official PortMaster catalogue submission."
        ),
    },
}


def md5_bytes(data: bytes) -> str:
    return hashlib.md5(data).hexdigest()


def md5_file(path: Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def release_base_url(owner: str, repo: str, tag: str) -> str:
    return f"https://github.com/{owner}/{repo}/releases/download/{tag}"


def norm_ext(ext: str) -> str:
    ext = ext.lower()
    return ".jpg" if ext == ".jpeg" else ext  # PortMaster ignores .jpeg


def find_images(port_id: str) -> tuple[dict, list[tuple[str, Path]]]:
    """Return (attr.image dict, [(images.zip arcname, source path), ...]).

    Files in screenshots/ are named <portid>.<type>.<ext>, e.g.
    socket.screenshot.png, socket.cover.png. The attr.image values keep the
    official catalog form ("screenshot.png", ["cover.png"]) and the
    images.zip entries are the full <portid>.<type>.<ext> names.
    """
    screenshot = None
    covers = []
    entries = []

    if IMAGES_DIR.is_dir():
        for path in sorted(IMAGES_DIR.iterdir()):
            if not path.is_file() or not path.name.startswith(port_id + "."):
                continue
            rest = path.name[len(port_id) + 1 :]
            match = IMAGE_RE.match(rest)
            if not match:
                print(f"WARNING: ignoring {path.name}: expected {port_id}.screenshot.<ext> or {port_id}.cover.<ext>")
                continue
            stem, ext = match.group(1), norm_ext("." + match.group(2))
            arcname = f"{port_id}.{stem}{ext}"
            entries.append((arcname, path))
            if stem.lower() == "screenshot" and screenshot is None:
                screenshot = f"screenshot{ext}"
            elif stem.lower().startswith("cover"):
                covers.append(f"{stem}{ext}")

    # Alphabetical so "cover.png" is listed before "cover.<variant>.png".
    covers.sort(key=lambda name: (name != "cover" + Path(name).suffix, name))
    image = {
        "screenshot": screenshot,
        "covers": covers,
        "thumbnail": None,
        "video": None,
    }
    return image, entries


def read_port_metadata(zip_path: Path, port_id: str) -> dict:
    """Read the port's port.json from inside the release zip (source of truth).

    Standard PortMaster zips carry it at <portid>/port.json. Manual SD-card
    packages (ROMS/ + ports/<name>/ trees) keep it at ports/<name>/port.json,
    so those two layouts are accepted as fallbacks.
    """
    with zipfile.ZipFile(zip_path) as zf:
        names = zf.namelist()
        preferred = f"{port_id}/port.json"
        candidates = [preferred] if preferred in names else []
        candidates += [n for n in names if re.fullmatch(r"ports/[^/]+/port\.json", n)]
        candidates += [n for n in names if re.fullmatch(r"[^/]+/port\.json", n) and n != preferred]
        if not candidates:
            sys.exit(f"ERROR: {zip_path.name} does not contain {port_id}/port.json")
        return json.loads(zf.read(candidates[0]).decode("utf-8"))


def zip_top_level(zip_path: Path) -> set[str]:
    with zipfile.ZipFile(zip_path) as zf:
        return {n.split("/", 1)[0] for n in zf.namelist() if n.split("/", 1)[0]}


def normalize_attr(meta: dict, image: dict) -> dict:
    src = dict(meta.get("attr") or {})

    runtime = src.get("runtime") or []
    if isinstance(runtime, str):
        runtime = [runtime]

    attr = {
        "title": src.get("title") or meta.get("name", ""),
        "porter": list(src.get("porter") or []),
        "desc": src.get("desc"),
        "desc_md": src.get("desc_md"),
        "inst": src.get("inst"),
        "inst_md": src.get("inst_md"),
        "genres": list(src.get("genres") or []),
        "image": image,
        "rtr": bool(src.get("rtr", False)),
        "exp": bool(src.get("exp", False)),
        "runtime": list(runtime),
        "store": list(src.get("store") or []),
        "availability": src.get("availability") or "",
        "reqs": list(src.get("reqs") or []),
        "arch": list(src.get("arch") or []),
        "min_glibc": src.get("min_glibc") or "",
    }
    # Keep any extra metadata fields the port.json carries, after the standard ones.
    for key, value in src.items():
        if key not in attr and key not in ATTR_ORDER:
            attr[key] = value
    return attr


def load_state() -> dict:
    if STATE_FILE.is_file():
        try:
            return json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            pass
    return {"ports": {}}


def resolve_dates(port_id: str, md5: str, zip_path: Path, state: dict) -> tuple[str, str]:
    """date_added is sticky per port; date_updated follows a changed zip."""
    zip_date = date.fromtimestamp(zip_path.stat().st_mtime).isoformat()
    prev = state["ports"].get(port_id)
    if prev is None:
        date_added = date_updated = zip_date
    elif prev.get("md5") != md5:
        date_added = prev.get("date_added", zip_date)
        date_updated = max(zip_date, date_added)
    else:
        date_added = prev.get("date_added", zip_date)
        date_updated = prev.get("date_updated", date_added)
    state["ports"][port_id] = {"md5": md5, "date_added": date_added, "date_updated": date_updated}
    return date_added, date_updated


def build_images_zip(entries: list[tuple[str, Path]], out_path: Path) -> None:
    """Deterministic zip: sorted entries, fixed mtime, fixed permissions."""
    with zipfile.ZipFile(out_path, "w") as zf:
        for arcname, path in sorted(entries):
            info = zipfile.ZipInfo(arcname, date_time=ZIP_EPOCH)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            zf.writestr(info, path.read_bytes(), compresslevel=9)


def write_json(path: Path, data: dict, indent: int = 2) -> None:
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(data, fh, indent=indent, ensure_ascii=False)
        fh.write("\n")


def build(owner: str, repo: str, tag: str) -> None:
    base = release_base_url(owner, repo, tag)

    zip_paths = sorted(ZIPS_DIR.glob("*.zip"))
    if not zip_paths:
        sys.exit(f"ERROR: no zips found in {ZIPS_DIR}")

    state = load_state()
    ports: dict[str, dict] = {}
    image_entries: list[tuple[str, Path]] = []
    declared_runtimes: set[str] = set()
    warnings: list[str] = []

    for zip_path in zip_paths:
        port_id = zip_path.stem
        if not ASSET_NAME_RE.match(zip_path.name):
            sys.exit(f"ERROR: {zip_path.name} has characters GitHub strips from release assets; rename it.")

        md5 = md5_file(zip_path)
        size = zip_path.stat().st_size
        meta = read_port_metadata(zip_path, port_id)

        if meta.get("name") and meta.get("name") != zip_path.name:
            warnings.append(f"{zip_path.name}: port.json name is {meta.get('name')!r}; catalog uses the zip filename")
        if meta.get("version") != 4:
            warnings.append(f"{zip_path.name}: port.json version is {meta.get('version')!r} (expected 4)")

        items = list(meta.get("items") or [])
        top = zip_top_level(zip_path)
        # items may list individual files (ROMS/Ports/Game.sh) or directories
        # (ports/game/); compare their top-level folders with the zip's.
        item_top = {i.split("/", 1)[0] for i in items if i.split("/", 1)[0]}
        if items and item_top != top:
            warnings.append(f"{zip_path.name}: port.json items {items} != zip top-level {sorted(top)}")

        image, entries = find_images(port_id)
        if image["screenshot"] is None:
            warnings.append(f"{port_id}: no screenshot (add screenshots/{port_id}.screenshot.png or .jpg)")
        image_entries.extend(entries)

        attr = normalize_attr(meta, image)
        attr.update(ATTR_OVERRIDES.get(port_id, {}))
        if not attr["porter"]:
            warnings.append(f"{port_id}: porter list is empty; the card shows no byline")
        declared_runtimes.update(attr["runtime"])

        date_added, date_updated = resolve_dates(port_id, md5, zip_path, state)

        ports[zip_path.name] = {
            "version": 4,
            "name": zip_path.name,
            "items": items,
            "items_opt": meta.get("items_opt") or None,
            "attr": attr,
            "source": {
                "date_added": date_added,
                "date_updated": date_updated,
                "md5": md5,
                "release_id": tag,
                "size": size,
                "url": f"{base}/{zip_path.name}",
            },
        }

    # Orphan images (prefix matches no zip) are ignored but reported.
    for _, path in image_entries:
        pid = path.name.split(".", 1)[0]
        if f"{pid}.zip" not in ports:
            warnings.append(f"screenshots/{path.name}: no matching zips/{pid}.zip")

    build_images_zip(image_entries, IMAGES_ZIP)

    catalog = {
        "ports": {name: ports[name] for name in sorted(ports)},
        "utils": {
            "images.zip": {
                "name": "images.zip",
                "md5": md5_file(IMAGES_ZIP),
                "size": IMAGES_ZIP.stat().st_size,
                "url": f"{base}/images.zip",
            }
        },
    }
    write_json(PORTS_JSON, catalog, indent=2)

    source = {
        "prefix": SOURCE_PREFIX,
        "api": SOURCE_API,
        "name": SOURCE_NAME,
        "url": f"{base}/ports.json",
        "last_checked": date.today().isoformat(),  # system date, YYYY-MM-DD
        "version": 1,
        "data": {},
    }
    write_json(SOURCE_FILE, source, indent=4)
    write_json(STATE_FILE, {"ports": {k: state["ports"][k] for k in sorted(state["ports"])}}, indent=2)

    # ---- Report -----------------------------------------------------------
    print(f"ports.json              {len(ports)} ports, images.zip {len(image_entries)} images")
    for w in warnings:
        print(f"WARNING: {w}")
    if declared_runtimes:
        print("Runtimes declared by ports (PortMaster fetches official runtimes from its own catalog):")
        for rt in sorted(declared_runtimes):
            print(f"  - {rt}")

    print("\nRelease assets to upload to the GitHub Release tagged " + f"'{tag}':")
    assets = [PORTS_JSON, SOURCE_FILE, IMAGES_ZIP] + zip_paths
    total = 0
    for asset in assets:
        size = asset.stat().st_size
        total += size
        print(f"  {asset.name:<28} {size:>10} bytes  md5 {md5_file(asset)}")
    print(f"  ({len(assets)} assets, {total} bytes total)")

    print("\nAlso commit & push for the GitHub Pages site: index.html, assets/, screenshots/, ports.json, "
          f"{SOURCE_FILE.name}, .nojekyll (plus zips/ if you keep the zips in git)")

    if owner == DEFAULT_OWNER:
        print(f"\nNOTE: URLs use the placeholder owner '{DEFAULT_OWNER}'. Re-run with "
              "--owner <your-github-username> before publishing.")


def check(owner: str, repo: str, tag: str) -> int:
    """Verify the generated artifacts against the local zips and images."""
    base = release_base_url(owner, repo, tag)
    problems: list[str] = []

    def expect(cond: bool, msg: str) -> None:
        if not cond:
            problems.append(msg)

    try:
        catalog = json.loads(PORTS_JSON.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"FAIL: ports.json unreadable: {exc}")
        return 1

    expect(set(catalog.keys()) == {"ports", "utils"}, f"ports.json top-level keys are {sorted(catalog.keys())}")
    ports = catalog.get("ports", {})
    local_zips = {p.name: p for p in ZIPS_DIR.glob("*.zip")}
    expect(set(ports.keys()) == set(local_zips.keys()),
           f"catalog ports {sorted(ports)} != zips/ {sorted(local_zips)}")

    with zipfile.ZipFile(IMAGES_ZIP) as img_zf:
        image_names = sorted(img_zf.namelist())
        for name in ports:
            port = ports[name]
            zpath = local_zips.get(name)
            if zpath is None:
                continue
            src = port.get("source", {})
            expect(port.get("version") == 4, f"{name}: version != 4")
            expect(port.get("name") == name, f"{name}: name mismatch")
            expect(src.get("md5") == md5_file(zpath), f"{name}: md5 mismatch with zips/{name}")
            expect(src.get("size") == zpath.stat().st_size, f"{name}: size mismatch with zips/{name}")
            expect(src.get("url") == f"{base}/{name}", f"{name}: url is {src.get('url')!r}, expected {base}/{name}")
            expect(src.get("release_id") == tag, f"{name}: release_id != {tag}")
            for key in ("date_added", "date_updated", "md5", "release_id", "size", "url"):
                expect(key in src, f"{name}: source.{key} missing")
            attr = port.get("attr", {})
            for key in ATTR_ORDER:
                expect(key in attr, f"{name}: attr.{key} missing")
            # metadata inside the zip (plus any ATTR_OVERRIDES) matches the catalog
            try:
                meta = read_port_metadata(zpath, zpath.stem)
                expected_attr = dict(meta.get("attr") or {})
                overrides = ATTR_OVERRIDES.get(zpath.stem, {})
                expected_attr.update(overrides)
                expect(attr.get("title") == expected_attr.get("title"),
                       f"{name}: attr.title differs from port.json inside the zip (or ATTR_OVERRIDES)")
                for key, value in overrides.items():
                    expect(attr.get(key) == value, f"{name}: attr.{key} differs from ATTR_OVERRIDES")
                expect(port.get("items") == (meta.get("items") or []),
                       f"{name}: items differ from port.json inside the zip")
            except SystemExit as exc:
                problems.append(str(exc))
            # image references exist in screenshots/ and in images.zip
            image = attr.get("image") or {}
            refs = []
            if image.get("screenshot"):
                refs.append(image["screenshot"])
            refs += list(image.get("covers") or [])
            for ref in refs:
                arc = f"{zpath.stem}.{ref}"
                prow = [p for p in image_names if p == arc]
                expect(bool(prow), f"{name}: {arc} missing from images.zip")
                local = [p for p in sorted(IMAGES_DIR.glob(arc.rsplit('.', 1)[0] + '.*'))] if IMAGES_DIR.is_dir() else []
                expect(bool(local), f"{name}: screenshots/{arc} missing")
                if prow and local:
                    expect(img_zf.read(arc) == local[0].read_bytes(), f"{name}: images.zip entry {arc} differs from {local[0].name}")

        # every images.zip entry belongs to a port and equals its source file
        for arc in image_names:
            pid = arc.split(".", 1)[0]
            expect(f"{pid}.zip" in ports, f"images.zip: {arc} has no matching port")

    util = (catalog.get("utils") or {}).get("images.zip", {})
    expect(util.get("name") == "images.zip", "utils.images.zip.name")
    expect(util.get("md5") == md5_file(IMAGES_ZIP), "utils.images.zip.md5 mismatch with images.zip")
    expect(util.get("size") == IMAGES_ZIP.stat().st_size, "utils.images.zip.size mismatch with images.zip")
    expect(util.get("url") == f"{base}/images.zip", f"utils.images.zip.url is {util.get('url')!r}")

    try:
        source = json.loads(SOURCE_FILE.read_text(encoding="utf-8"))
        expect(source.get("api") == SOURCE_API, "source.json api != PortMasterV3")
        expect(source.get("prefix") == SOURCE_PREFIX, "source.json prefix")
        expect(source.get("url") == f"{base}/ports.json", f"source.json url is {source.get('url')!r}")
        last_checked = source.get("last_checked")
        ok_date = False
        if isinstance(last_checked, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", last_checked):
            try:
                date.fromisoformat(last_checked)
                ok_date = True
            except ValueError:
                pass
        expect(ok_date, f"source.json last_checked is {last_checked!r}, expected YYYY-MM-DD date")
        expect(source.get("version") == 1, "source.json version != 1")
        expect(source.get("data") == {}, "source.json data != {}")
    except (OSError, json.JSONDecodeError) as exc:
        problems.append(f"source.json unreadable: {exc}")

    if problems:
        print("CHECK FAILED:")
        for p in problems:
            print(f"  - {p}")
        return 1
    print(f"CHECK OK: {len(ports)} ports, {len(local_zips)} zips, {len(image_names)} images; "
          "md5/size/urls match local files.")
    if owner == DEFAULT_OWNER:
        print(f"NOTE: URLs still use the placeholder owner '{DEFAULT_OWNER}'.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Build the 6is69-Ports PortMaster V3 catalog.")
    parser.add_argument("--owner", default=os.environ.get("PORTS_GITHUB_OWNER", DEFAULT_OWNER),
                        help=f"GitHub user/org that hosts the repo (default: {DEFAULT_OWNER})")
    parser.add_argument("--repo", default=os.environ.get("PORTS_GITHUB_REPO", DEFAULT_REPO),
                        help=f"GitHub repository name (default: {DEFAULT_REPO})")
    parser.add_argument("--tag", default=os.environ.get("PORTS_RELEASE_TAG", DEFAULT_TAG),
                        help=f"GitHub Release tag holding the assets (default: {DEFAULT_TAG})")
    parser.add_argument("--check", action="store_true",
                        help="only verify the existing ports.json / images.zip / source.json")
    args = parser.parse_args()

    for label, value in (("owner", args.owner), ("repo", args.repo), ("tag", args.tag)):
        if not value or not re.fullmatch(r"[A-Za-z0-9._-]+", value):
            parser.error(f"--{label} must be a single path segment like 'ports' (got {value!r})")

    if args.check:
        return check(args.owner, args.repo, args.tag)
    build(args.owner, args.repo, args.tag)
    return check(args.owner, args.repo, args.tag)


if __name__ == "__main__":
    sys.exit(main())
