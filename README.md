# 6is69 Ports

Personal PortMaster custom source and static catalog page for my own handheld ports
(Socket, Neva, PEPPERED, Kingdom Two Crowns, Spindle).

- **Live site:** <https://6isss.github.io/ports/> — repo: <https://github.com/6isss/ports>
- **Private work, all rights reserved.** There is deliberately **no open-source license** in this
  repository; nothing here is licensed for reuse or redistribution.
- The ports contain only launchers and tooling. No game data or ROMs are included or downloaded.
- The site is a plain static page (`index.html` + `assets/style.css` + `assets/app.js`) that fetches
  `ports.json` and renders one card per port. The PortMaster app consumes the same `ports.json`
  through `010_6is69.source.json` (PortMaster V3 format).

## Ports

| Zip | Title | Porter | Availability | Arch | Runtime | Screenshot |
| --- | --- | --- | --- | --- | --- | --- |
| `kingdomtwocrowns.zip` | Kingdom Two Crowns | — (override; zip says 6is69) | `paid` | `aarch64` | — | `kingdomtwocrowns.screenshot.png` |
| `neva.zip` | Neva | — (override; zip says HungerG) | `paid` | `aarch64` | — | `neva.screenshot.png` |
| `peppered.zip` | PEPPERED | — (see notes) | `paid` | `aarch64` | — | `peppered.screenshot.png` |
| `socket.zip` | Socket | 6is69 | `paid` (override; zip says `full`) | any (`[]`) | `godot_4.7.1.squashfs`, `weston_pkg_0.2.squashfs` | `socket.screenshot.png`, `socket.cover.png` |
| `spindle_portmaster.zip` | Spindle | — (override; zip says Local build) | `paid` (override; absent in port.json) | `aarch64` | — (bundled custom Godot 3.6.1/FRT engine) | `spindle_portmaster.screenshot.png` |

`paid` ports do not include the game: each card's "Before you play" notes say which files you must
supply yourself, and the site renders `availability: "paid"` as the "Paid game · needs your files"
badge. Socket's zip `port.json` declares `full` (`rtr: true`) and Spindle's has no `availability`
field, but neither ships game data (Socket builds its pack from your own APK; Spindle needs your
`spindle.pck`), so the generator overrides them via `ATTR_OVERRIDES` (see "Current gaps / notes").
The same table hides the "Port by ..." byline on Kingdom Two Crowns, Neva and Spindle (empty
`porter`), drops Spindle's "(custom ARM64 build)" title suffix, gives Neva and Socket the
`frontend` genre badge, and clears Socket's `rtr`. Spindle is a manual SD-card package (not a
PortMaster catalog install) and needs the **Steam build for Windows** of Spindle: the port uses
only the `spindle.pck` file from that build, not the Windows executable, Steam DLLs or Steam
client files. The card's "Before you play" text carries that note.

## Folder layout

```text
6is69-ports/
├── index.html                  static catalog page (GitHub Pages root)
├── assets/
│   ├── style.css
│   └── app.js                  fetches ports.json, renders cards, search, placeholder notice
├── ports.json                  generated PortMaster V3 catalog  { "ports": {...}, "utils": {...} }
├── 010_6is69.source.json       generated custom-source file for PortMaster/config/
├── images.zip                  generated: <portid>.<type>.<ext> (screenshot / cover)
├── screenshots/                source images, named <portid>.screenshot.png|jpg, <portid>.cover.png
├── zips/                       release zips, unchanged names: socket.zip, neva.zip, peppered.zip, kingdomtwocrowns.zip, spindle_portmaster.zip
├── ports/<portid>/port.json    read-only copy of each zip's metadata (reference only)
├── tools/
│   ├── build_catalog.py        generator + verifier (stdlib only)
│   └── catalog_state.json      remembered date_added / date_updated per zip
├── .nojekyll                   serve the folder as-is on GitHub Pages
└── README.md
```

The files in `screenshots/` (`kingdomtwocrowns.screenshot.png`, `neva.screenshot.png`,
`peppered.screenshot.png`, `socket.screenshot.png`, `socket.cover.png` and
`spindle_portmaster.screenshot.png`) are also what the web page displays; `images.zip` packs the same
files for PortMaster.

## Regenerating the catalog

The generator reads the zips in `zips/` (each zip carries its own `<portid>/port.json`), computes
MD5 and size from the actual zip files, picks up images from `screenshots/`, and rewrites
`ports.json`, `images.zip`, `010_6is69.source.json` and `tools/catalog_state.json`. It then verifies
everything it wrote and prints the list of Release assets to upload. Each run stamps the system's
current date (`YYYY-MM-DD`) into `last_checked` in `010_6is69.source.json`.

```sh
# from the repo root
python3 tools/build_catalog.py --owner 6isss --repo ports
python3 tools/build_catalog.py --check --owner 6isss --repo ports   # verify only
```

- `--owner` defaults to the placeholder `YOUR_GITHUB_USER` (env: `PORTS_GITHUB_OWNER`).
- `--repo` defaults to `ports` (env: `PORTS_GITHUB_REPO`).
- `--tag` defaults to `ports-latest` (env: `PORTS_RELEASE_TAG`).

Every download URL in `ports.json` and `010_6is69.source.json` is built as:

```text
https://github.com/<owner>/<repo>/releases/download/ports-latest/<asset>
```

`ports-latest` is a **Release tag**, not a branch: assets attached to that release keep stable URLs
when you replace them later (`gh release upload ports-latest --clobber ...`).

Preview the site locally:

```sh
python3 -m http.server 8000
# open http://localhost:8000/
```

(`fetch('ports.json')` needs HTTP, not `file://`.)

## Deploy (one-time, already done)

Steps 1–6 below were executed for `6isss/ports` (Pages from `main` / root, Release `ports-latest`
with the eight assets). Kept as a reference for recreating the setup from scratch.

1. **Create a public GitHub repository named `ports`** (empty, no template, no license file).

2. **Point the catalog at it and rebuild** so the URLs contain the real owner:

   ```sh
   python3 tools/build_catalog.py --owner 6isss --repo ports
   ```

3. **Push the folder:**

   ```sh
   cd /Users/6is/Documents/6is69-ports
   git init
   git add .
   git commit -m "Initial 6is69 Ports catalog"
   git branch -M main
   git remote add origin https://github.com/6isss/ports.git
   git push -u origin main
   ```

   `zips/` is tracked so the repo stays self-contained (~148 MB). If you prefer a lean repo, add
   `zips/` to `.gitignore` — the generator still needs the zips locally, and the Release hosts them.

4. **Enable GitHub Pages:** repository **Settings → Pages → Build and deployment**:
   - Source: **Deploy from a branch**
   - Branch: **`main`**, folder **`/ (root)`** → **Save**

   The site appears at `https://6isss.github.io/ports/`.

5. **Create the Release tagged `ports-latest`** and upload the assets printed by the generator:
   `ports.json`, `010_6is69.source.json`, `images.zip`, `socket.zip`, `neva.zip`, `peppered.zip`,
   `kingdomtwocrowns.zip`, `spindle_portmaster.zip`.

   Web UI: **Releases → Draft a new release → Choose a tag → create `ports-latest` → Publish release**,
   then attach the eight files to the release.

   Or with the GitHub CLI:

   ```sh
   gh release create ports-latest \
     ports.json 010_6is69.source.json images.zip \
     zips/socket.zip zips/neva.zip zips/peppered.zip zips/kingdomtwocrowns.zip zips/spindle_portmaster.zip \
     --repo 6isss/ports \
     --title "6is69 Ports catalog" \
     --notes "PortMaster V3 catalog, custom source file, images and port zips."

   # later updates (same URLs, new content):
   gh release upload ports-latest --clobber \
     ports.json 010_6is69.source.json images.zip \
     zips/socket.zip zips/neva.zip zips/peppered.zip zips/kingdomtwocrowns.zip zips/spindle_portmaster.zip \
     --repo 6isss/ports
   ```

6. **Check:** open `https://6isss.github.io/ports/` (cards, images, download buttons point at
   `.../releases/download/ports-latest/<zip>`) and confirm the seven asset URLs resolve.

When you change anything under the repo root (`index.html`, `assets/`, `screenshots/`, generated
files), commit and push to `main`; Pages redeploys automatically.

## Installing on the handheld

### Option A — PortMaster autoinstall (one port)

1. Download the port zip from the site (or the Release). Do not unzip.
2. Copy it into the `autoinstall` folder of your CFW's PortMaster installation:

   | CFW | autoinstall folder |
   | --- | --- |
   | muOS | `/mmc/MUOS/PortMaster/autoinstall/` |
   | AmberELEC / ROCKNIX / ArkOS | `/roms/ports/PortMaster/autoinstall/` |
   | Knulli | `/userdata/system/.local/share/PortMaster/autoinstall/` |

3. Start PortMaster. It installs the zip and clears it from `autoinstall`.
4. Follow the port's "Before you play" notes (own game files / APK) and launch it from the Ports menu.

### Option B — add the catalog as a custom source

1. Download [`010_6is69.source.json`](010_6is69.source.json).
2. Copy it into the PortMaster `config` folder, next to `020_portmaster.source.json`:

   | CFW | config folder |
   | --- | --- |
   | muOS | `/mmc/MUOS/PortMaster/config/` |
   | AmberELEC / ROCKNIX / ArkOS | `/roms/ports/PortMaster/config/` |
   | Knulli | `/userdata/system/.local/share/PortMaster/config/` |

3. Restart PortMaster. It fetches `ports.json` from the `ports-latest` release and lists the
   **6is69-Ports** catalog next to the official ports.

`010_6is69.source.json`:

```json
{
    "prefix": "6is69",
    "api": "PortMasterV3",
    "name": "6is69-Ports",
    "url": "https://github.com/6isss/ports/releases/download/ports-latest/ports.json",
    "last_checked": "2026-12-23",
    "version": 1,
    "data": {}
}
```

### Runtimes

Socket declares `godot_4.7.1.squashfs` and `weston_pkg_0.2.squashfs`. Both are **official PortMaster
runtimes**, so this repo does not host or list them in `utils`; PortMaster downloads them from its
own catalog into `PortMaster/libs` (first launch may need Wi-Fi). Neva, PEPPERED and Kingdom Two
Crowns use their own setup tooling (`runtime: []`); Kingdom Two Crowns ships its own Unity Android
player (`ua_host`, mono-arm64 route) and needs a 64-bit (`aarch64`) handheld. Spindle also declares
`runtime: []`: it is a manual SD-card package (copy `ROMS/Ports/Spindle.sh` + `ports/spindle/` to the
card root) that bundles its own custom Godot 3.6.1/FRT ARM64 engine (`ports/spindle/bin/spindle.aarch64`).

## Adding or updating a port

1. Drop the new release zip into `zips/` (keep the asset name clean: letters, digits, `.`, `_`, `-`).
   Every port zip must contain `<portid>/port.json` (PortMaster port metadata, `"version": 4`).
2. Add images to `screenshots/` named `<portid>.screenshot.png` (or `.jpg`) and, optionally,
   `<portid>.cover.png`. Missing screenshots are fine — the generator warns and the site shows a
   placeholder.
3. Run `python3 tools/build_catalog.py --owner <you>` and check the output/warnings.
4. Commit + push the site files, then upload the regenerated assets (see step 5 above).

`tools/catalog_state.json` keeps `date_added` fixed per port and bumps `date_updated` only when a
zip's MD5 changes. Delete a port's entry there if you want to reset its dates.

## Current gaps / notes

- **Kingdom Two Crowns** — `screenshots/kingdomtwocrowns.screenshot.png` is the `shot-6.png` capture
  from the on-device run7 set (1024x768: the title scene with the "KINGDOM Two Crowns" logo and the
  monarch on horseback reflected in the water; `shot-7.png` in the same set is the first gameplay
  frame). The port needs the Steam macOS build of the game (v2.5.3, Unity 6000.3.8f1) copied into
  `ports/kingdomtwocrowns/gamedata/KingdomTwoCrowns.app`; the first launch builds the game on the
  handheld (about an hour, ~8 GB free, no Wi-Fi).
- **Neva** — `screenshots/neva.screenshot.png` is `Neva_00_Title.jpg` (2560x1440 title scene: the
  red-cloaked girl under the glowing tree in a cave) converted to PNG. Its card shows no byline
  (`ATTR_OVERRIDES["neva"]` empties `porter`; the zip `port.json` says HungerG) and its genre badge
  reads `frontend` (override; the zip says adventure, platformer).
- **Kingdom Two Crowns** — its card shows no byline (`ATTR_OVERRIDES["kingdomtwocrowns"]` empties
  `porter`; the zip `port.json` says 6is69).
- **PEPPERED** ships no screenshot in its port folder; `screenshots/peppered.screenshot.png` is the
  clean opening-scene frame from the emulator rehearsal capture
  (`work/peppered/emuroot/shot-4.ppm`, 720x480). Replace it with a real on-device shot when
  available and rebuild.
- **PEPPERED** `port.json` has an empty `porter` list (`[]`); the catalog copies that verbatim, so
  the card shows no byline.
- **Socket** `port.json` has `arch: []` ("any"); the zip still ships aarch64 and x86_64 helpers.
  Its `port.json` also declares `availability: "full"` with `rtr: true` and genre `other`, although
  the port bundles no game data (first launch builds `socket.pck` from your own Socket 0.11.1 APK).
  `ATTR_OVERRIDES["socket"]` sets `availability: "paid"` (card badge "Paid game · needs your
  files"), `rtr: false` (no "Ready to run" chip) and `genres: ["frontend"]`. The byline stays
  "Port by 6is69".
- **Spindle** (`spindle_portmaster.zip`, port id `spindle_portmaster`) is a manual SD-card package
  for muOS on TrimUI Brick, not a PortMaster catalog install: its `port.json` is PortMaster V2
  metadata (`"version": 2`) stored at `ports/spindle/port.json` inside the zip, the generator reads
  it from there (both layouts are accepted), and the catalog entry is emitted as V3 (`version: 4`).
  It carries no `availability` or `store` in `port.json`: `ATTR_OVERRIDES["spindle_portmaster"]`
  sets `availability: "paid"` (card badge "Paid game · needs your files", because you supply
  `spindle.pck`) and `store` stays empty (no store link), shortens `title` to "Spindle" (zip says
  "Spindle (custom ARM64 build)") and empties `porter` (no byline; zip says "Local build").
  **It needs the Steam build for Windows**
  of Spindle: the port uses only the `spindle.pck` file from that build (the Windows executable,
  Steam DLLs and Steam client files are not used); copy `spindle.pck` (any case variant, exactly
  one pack) into `ports/spindle/gamedata/`. The zip's `port.json` `inst` text predates that
  wording, so the same `ATTR_OVERRIDES` table supplies the `inst` copy (matching installation step 4
  of the zip's `ports/spindle/README.txt`); all other card fields still come from the zip. The
  screenshot is `screenshots/scbwf9.jpg` (1920x1080 rainy-night farm scene) converted to PNG.
- Catalog `source` blocks contain `date_added`, `date_updated`, `md5`, `release_id` (`ports-latest`),
  `size`, `url`. No download counts are invented.
