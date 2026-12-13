#!/usr/bin/env python3
"""Build the offline PNG library and merged airline catalog from pinned sources.

This is a maintenance tool; the Telegram bot only reads the generated files.
Required Python packages are the application's Pillow and PyMuPDF dependencies.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from pathlib import Path

import pymupdf
from PIL import Image, ImageChops

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from airline_logos import normalize_name  # noqa: E402


JXCK_COMMIT = "e0b218991caef4832e0db911136173e8eead942a"
SOARING_COMMIT = "7e38683048e27fc73751cd669cf1b83b512008fc"
AVIATION_CODES_VERSION = "0.1.0"
IMGMONGELLI_COMMIT = "7b001fb8d5d0a2f875d57b2b5a8a8056b2fbc63a"

ICAO_RE = re.compile(r"^[A-Z]{3}$")
IATA_RE = re.compile(r"^(?=.*[A-Z])[A-Z0-9]{2}$")
RASTER_SOURCES = (
    "avcodes_banners",
    "fr24_banners",
    "radarbox_banners",
)

# Current/regional carriers missing from older catalogs. "replace" is used only
# where an ICAO designator was reassigned and the selected image was verified to
# show the new carrier, not the former assignee.
MANUAL_AIRLINES = [
    {"name": "Air Astana", "icao": "KZR", "iata": ["KC"], "aliases": ["Air Astana JSC"], "active": True},
    {"name": "Air Cairo", "icao": "MSC", "iata": ["SM"], "aliases": ["AirCairo"], "active": True},
    {"name": "FlyArystan", "icao": "AYN", "iata": ["FS"], "aliases": ["Fly Arystan", "FlyArystan JSC", "Arystan"], "active": True, "replace": True},
    {"name": "Silk Avia", "icao": "USA", "iata": ["US"], "aliases": ["Silkavia", "Silk Avia LLC"], "active": True, "replace": True},
    {"name": "Air Samarkand", "icao": "UZS", "iata": ["9S"], "aliases": [], "active": True, "replace": True},
    {"name": "FlyOne Asia", "icao": "AUV", "iata": ["7Q"], "aliases": [], "active": True, "replace": True},
    {"name": "SpaceBee Airlines", "icao": "UZU", "iata": ["Y3"], "aliases": ["Space Bee Airlines"], "active": True, "replace": True},
    {"name": "Humo Air", "icao": "USW", "iata": ["HJ"], "aliases": ["HumoAir"], "active": False, "replace": True},
    {"name": "Fly Khiva", "icao": "FKH", "iata": ["2U"], "aliases": ["FlyKhiva", "Fly Khiva Group"], "active": True, "replace": True},
    {"name": "Qanot Sharq", "icao": "QNT", "iata": ["HH"], "aliases": ["Qanot Sharq Airlines"], "active": True},
    {"name": "My Freighter", "icao": "MFX", "iata": ["C6"], "aliases": ["My Freighter Airlines"], "active": True},
    {"name": "Panorama Airways", "icao": "UZP", "iata": ["5P"], "aliases": [], "active": True},
    {"name": "Somon Air", "icao": "SMR", "iata": ["SZ"], "aliases": [], "active": True},
    {"name": "Tajik Air", "icao": "TJK", "iata": ["7J"], "aliases": ["Tajikair"], "active": True},
    {"name": "SCAT Airlines", "icao": "VSV", "iata": ["DV"], "aliases": ["SCAT", "Scat Air"], "active": True},
    {"name": "Qazaq Air", "icao": "QAZ", "iata": ["IQ"], "aliases": ["QazaqAir"], "active": True},
    {"name": "Tez Jet Airlines", "icao": "TEZ", "iata": [], "aliases": ["Tez Jet"], "active": True},
]


def clean_code(value, pattern) -> str:
    code = (value or "").strip().upper()
    return code if pattern.fullmatch(code) else ""


def clean_names(values) -> list[str]:
    result = []
    seen = set()
    for value in values:
        if not isinstance(value, str):
            continue
        value = " ".join(value.strip().split())
        key = normalize_name(value)
        if len(key) < 2 or key in {"n a", "unknown", "private flight", "none"}:
            continue
        if key not in seen:
            seen.add(key)
            result.append(value)
    return result


def upsert(records, item, rank: int):
    icao = clean_code(item.get("icao"), ICAO_RE)
    names = clean_names([item.get("name", "")])
    if not icao or not names:
        return

    iata_values = item.get("iata", [])
    if isinstance(iata_values, str):
        iata_values = [iata_values]
    iata = sorted({code for value in iata_values if (code := clean_code(value, IATA_RE))})
    aliases = clean_names(item.get("aliases", []))
    active = bool(item.get("active", False))
    brand_score = (
        active,
        not item.get("cargo", False),
        not item.get("parent"),
        not item.get("marks"),
    )

    if icao not in records or item.get("replace"):
        records[icao] = {
            "icao": icao,
            "name": names[0],
            "iata": iata,
            "aliases": aliases,
            "active": active,
            "rank": rank,
            "_brand_score": brand_score,
        }
        return

    record = records[icao]
    old_name = record["name"]
    replace_brand = rank > record["rank"] or (
        rank == record["rank"] and brand_score > record["_brand_score"]
    )
    if replace_brand:
        record["aliases"] = clean_names([*record["aliases"], old_name, *aliases])
        record["name"] = names[0]
        record["active"] = active
        record["rank"] = rank
        record["_brand_score"] = brand_score
    else:
        # Cargo brands, subsidiaries and former airlines can share one ICAO
        # designator. Keep the main/current passenger brand as the canonical
        # record while retaining every other name as a searchable alias.
        record["aliases"] = clean_names([*record["aliases"], names[0], *aliases])
    record["iata"] = sorted(set(record["iata"]) | set(iata))


def visible_on_white(image: Image.Image) -> bool:
    rgba = image.convert("RGBA")
    if rgba.width < 2 or rgba.height < 2:
        return False
    white = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
    composited = Image.alpha_composite(white, rgba).convert("RGB")
    diff = ImageChops.difference(composited, Image.new("RGB", rgba.size, "white"))
    r, g, b = diff.split()
    strongest = ImageChops.lighter(ImageChops.lighter(r, g), b)
    mask = strongest.point(lambda value: 255 if value > 12 else 0)
    if not mask.getbbox():
        return False
    visible_pixels = mask.histogram()[255]
    return visible_pixels >= max(8, int(rgba.width * rgba.height * 0.0002))


def render_svg(path: Path) -> Image.Image:
    with pymupdf.open(str(path)) as document:
        page = document[0]
        # Soaring Symbols uses a 64x64 logo viewBox; 10x gives crisp assets for PDF.
        scale = 640 / max(page.rect.width, 1)
        pixmap = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=True)
        image = Image.frombytes("RGBA", (pixmap.width, pixmap.height), pixmap.samples)
    bbox = image.getchannel("A").getbbox()
    if not bbox:
        raise ValueError(f"Blank SVG: {path}")
    return image.crop(bbox)


def save_checked_image(image: Image.Image, destination: Path, max_size=(600, 300)):
    if not visible_on_white(image):
        raise ValueError("Image is blank or invisible on a white ticket")
    image = image.copy()
    image.thumbnail(max_size, Image.Resampling.LANCZOS)
    image.save(destination, format="PNG", optimize=True)


def build_logo_files(jxck_dir: Path, soaring_dir: Path, output_dir: Path):
    output_dir.mkdir(parents=True, exist_ok=True)
    soaring_airlines = json.loads((soaring_dir / "airlines.json").read_text(encoding="utf-8"))

    svg_assets = {}
    icon_assets = {}
    svg_scores = {}
    icon_scores = {}
    for airline in soaring_airlines:
        icao = clean_code(airline.get("icao"), ICAO_RE)
        if not icao:
            continue
        shared = bool(airline.get("marks"))
        slug = airline["marks"] if shared else airline["slug"]
        active = not airline.get("defunct", False) and not airline.get("ceased")
        score = (
            active,
            not shared,
            not airline.get("cargo", False),
            not airline.get("parent"),
        )
        base = soaring_dir / "airlines" / slug
        logo = base / "logo.svg"
        icon = base / "icon.svg"
        if logo.is_file() and (icao not in svg_assets or score > svg_scores[icao]):
            svg_assets[icao] = (slug, logo)
            svg_scores[icao] = score
        if icon.is_file() and (icao not in icon_assets or score > icon_scores[icao]):
            icon_assets[icao] = (slug, icon)
            icon_scores[icao] = score

    raster_codes = {
        path.stem
        for source in RASTER_SOURCES
        for path in (jxck_dir / source).glob("*.png")
        if ICAO_RE.fullmatch(path.stem)
    }
    flightaware = {
        path.stem for path in (jxck_dir / "flightaware_logos").glob("*.png")
    }
    all_codes = sorted(raster_codes | flightaware | set(svg_assets) | set(icon_assets))

    manifest = {}
    failures = []
    for icao in all_codes:
        destination = output_dir / f"{icao}.png"
        saved = False

        if icao in svg_assets:
            slug, source_path = svg_assets[icao]
            try:
                save_checked_image(render_svg(source_path), destination)
                manifest[icao] = f"soaring-symbols/airlines/{slug}/logo.svg"
                saved = True
            except Exception as exc:
                failures.append((icao, str(source_path), str(exc)))

        for source in (() if saved else RASTER_SOURCES):
            source_path = jxck_dir / source / f"{icao}.png"
            if not source_path.is_file():
                continue
            try:
                with Image.open(source_path) as image:
                    image.load()
                    if not visible_on_white(image):
                        raise ValueError("Blank/invisible raster")
                    if image.width > 600 or image.height > 300:
                        save_checked_image(image, destination)
                    else:
                        shutil.copyfile(source_path, destination)
                manifest[icao] = f"Jxck-S/airline-logos/{source}/{icao}.png"
                saved = True
                break
            except Exception as exc:
                failures.append((icao, str(source_path), str(exc)))

        if not saved and icao in icon_assets:
            slug, source_path = icon_assets[icao]
            try:
                save_checked_image(render_svg(source_path), destination, (300, 300))
                manifest[icao] = f"soaring-symbols/airlines/{slug}/icon.svg"
                saved = True
            except Exception as exc:
                failures.append((icao, str(source_path), str(exc)))

        if not saved:
            source_path = jxck_dir / "flightaware_logos" / f"{icao}.png"
            if source_path.is_file():
                try:
                    with Image.open(source_path) as image:
                        image.load()
                        save_checked_image(image, destination, (300, 300))
                    manifest[icao] = f"Jxck-S/airline-logos/flightaware_logos/{icao}.png"
                    saved = True
                except Exception as exc:
                    failures.append((icao, str(source_path), str(exc)))

        if not saved:
            destination.unlink(missing_ok=True)

    # Remove stale generated PNGs while leaving hand-added files untouched.
    previous_path = output_dir / "manifest.json"
    if previous_path.is_file():
        previous = json.loads(previous_path.read_text(encoding="utf-8"))["logos"]
        for stale in set(previous) - set(manifest):
            (output_dir / f"{stale}.png").unlink(missing_ok=True)

    (output_dir / "manifest.json").write_text(
        json.dumps(
            {
                "version": 1,
                "logo_count": len(manifest),
                "jxck_commit": JXCK_COMMIT,
                "soaring_commit": SOARING_COMMIT,
                "logos": dict(sorted(manifest.items())),
            },
            ensure_ascii=False,
            separators=(",", ":"),
        )
        + "\n",
        encoding="utf-8",
    )
    return manifest, failures


def build_catalog(aviation_json: Path, fleet_json: Path, soaring_dir: Path, output_dir: Path, manifest):
    records = {}

    # Broad historical/worldwide base catalog.
    for item in json.loads(aviation_json.read_text(encoding="utf-8")):
        upsert(
            records,
            {
                "name": item.get("name"),
                "icao": item.get("icao"),
                "iata": [item.get("iata", "")],
                "aliases": [item.get("callsign", "")],
                "active": item.get("active", False),
            },
            100,
        )

    # Newer fleet-backed names and IATA assignments.
    fleet_data = json.loads(fleet_json.read_text(encoding="utf-8"))["data"]
    for item in fleet_data:
        fleet = max(0, min(int(item.get("num_aircraft") or 0), 99))
        upsert(
            records,
            {
                "name": item.get("name"),
                "icao": item.get("icao_code"),
                "iata": [item.get("iata_code") or ""],
                "active": fleet > 0,
            },
            200 + fleet,
        )

    # Current curated names, short names, former names and callsigns.
    soaring_airlines = json.loads((soaring_dir / "airlines.json").read_text(encoding="utf-8"))
    for item in soaring_airlines:
        aliases = [item.get("callsign", ""), item["slug"].replace("-", " ")]
        aliases.extend(alias.get("name", "") for alias in item.get("aliases", []))
        aliases.extend(former.get("name", "") for former in item.get("former", []))
        upsert(
            records,
            {
                "name": item["name"],
                "icao": item.get("icao"),
                "iata": [item.get("iata", "")],
                "aliases": aliases,
                "active": not item.get("defunct", False) and not item.get("ceased"),
                "cargo": item.get("cargo", False),
                "parent": item.get("parent"),
                "marks": item.get("marks"),
            },
            400,
        )

    for item in MANUAL_AIRLINES:
        upsert(records, item, 500)

    airlines = []
    for icao in sorted(records):
        if icao not in manifest:
            continue
        record = records[icao]
        canonical = normalize_name(record["name"])
        aliases = [
            alias for alias in clean_names(record["aliases"])
            if normalize_name(alias) != canonical
        ]
        airlines.append(
            {
                "icao": icao,
                "iata": record["iata"],
                "name": record["name"],
                "aliases": aliases,
                "active": record["active"],
                "rank": record["rank"],
            }
        )

    payload = {
        "version": 1,
        "airline_count": len(airlines),
        "sources": {
            "aviation_codes": AVIATION_CODES_VERSION,
            "imgmongelli_commit": IMGMONGELLI_COMMIT,
            "soaring_commit": SOARING_COMMIT,
        },
        "airlines": airlines,
    }
    (output_dir / "catalog.json").write_text(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n",
        encoding="utf-8",
    )
    return airlines


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jxck-dir", type=Path, required=True)
    parser.add_argument("--soaring-dir", type=Path, required=True)
    parser.add_argument("--aviation-json", type=Path, required=True)
    parser.add_argument("--fleet-json", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, default=Path(__file__).resolve().parents[1] / "airline_logos")
    args = parser.parse_args()

    manifest, failures = build_logo_files(args.jxck_dir, args.soaring_dir, args.output_dir)
    airlines = build_catalog(args.aviation_json, args.fleet_json, args.soaring_dir, args.output_dir, manifest)
    print(f"Saved {len(manifest)} logo files and {len(airlines)} named airline records.")
    if failures:
        print(f"Skipped {len(failures)} blank, invisible or unsupported source candidates.")
        for failure in failures[:10]:
            print("  ", failure)


if __name__ == "__main__":
    main()
