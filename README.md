# Albuminator 📸

A Claude skill that turns a messy folder of trip photos into an album-ready one:

- **Sorts** photos and videos by place (GPS) and date: `01 - Chiang Mai/2026-12-01`
- **Picks the best shot of each burst** (eyes open, looking at the camera, smiling, good light) and shows you the alternatives side by side so you can swap
- **Straightens tilted horizons**, especially sea horizons
- **Removes strangers** from the background with Photos' Clean Up, never the people you list
- **Never deletes anything**: set-aside shots and originals are kept
- **End-of-trip report** and per-place video lists for QR codes in a printed album
- **Privacy-first**: everything runs on your Mac

Mac only for now.

**[⬇ Download albuminator.skill](https://github.com/wronskyran-dev/albuminator/raw/main/albuminator.skill)** and add it to Claude as a skill.

## How to use

1. Download `albuminator.skill` (link above) and add it to Claude as a skill, and link Claude to your Mac (Claude desktop app, *Add folder*).
2. Say: **"Run the albuminator on my trip photos."**
3. Claude asks:
   - which folder (it suggests one),
   - how to organize (place + date by default),
   - for photos of anyone who should **not** be removed during background cleanup,
   - whether to **ask you** before each change, or **run independently** and report after.
4. Claude explains the folders it will create, then sorts.
5. Say **"get the new photos from the album"** and Claude exports the Photos shared album and brings in only what you don't already have, so you never need to remember what was exported.
6. For every new batch: sort → best of each burst → tilt check → stranger scan → edits.
   In *Ask me* mode you approve each step; tell Claude "edit now" or "edit tonight".
7. Optional: double-click `setup/install_watcher.command` so new photos sort themselves
   as soon as you copy them in.
8. At the end: "Give me the trip report."

## Files

| Path | What it does |
|---|---|
| `SKILL.md` | Instructions Claude follows |
| `scripts/sort_photos.py` | Sorts loose files by date taken and place |
| `scripts/import_from_album.py` | Brings in only never-imported files from a Photos album export |
| `scripts/burst_groups.py` | Finds bursts and builds the review data |
| `scripts/tilt_check.py` | Suggests straightening, with before/after previews |
| `scripts/trip_report.py` | End-of-trip report and video lists |
| `review/index.html` | Side-by-side burst review page |
| `setup/*.command` | Install / check / uninstall the folder watcher |
| `albuminator_settings.example.json` | All settings with defaults |

## Settings

`.albuminator_settings.json` in the trip folder: `organize` (location_date, location, date),
`timezone`, `places`, `burst_seconds` (15), `tilt_min_percent` (8), `horizon_min_percent` (3),
`tilt_max_percent` (27), `keep_people`, `mode` (ask / auto), `photos_album`.
