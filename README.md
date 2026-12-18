# Albuminator 📸

A Claude skill that turns a messy folder of trip photos into an album-ready one:

- **Sorts** photos and videos by place (GPS) and date: `01 - Chiang Mai/2026-12-01`
- **Picks the best shot of each burst** (eyes open, looking at the camera, smiling, good light) and shows you the alternatives side by side so you can swap
- **Straightens tilted horizons**, especially sea horizons
- **Removes strangers** from the background with Photos' Clean Up, never the people you list
- **Never deletes anything**: set-aside shots and originals are kept
- **Builds the printed photo book** (Lupa): uploads in order, then rearranges every spread in the Lupa web editor by **your own layout rules** (chronology, orientation, faces off the fold, photos per spread…)
- **Videos in the book**: one unlisted YouTube playlist per day and a single QR-code page
- **End-of-trip report** and per-place video lists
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
8. **Photo book:** say **"make a Lupa album"**. Claude first shows the example layout
   rules (`album_rules.example.md`) and asks you to keep them, change any line, or write
   your own; they are saved in your trip folder and followed on every spread. Claude
   creates the book in your Lupa account, you drag in the prepared upload folder, then
   you sign in to Lupa in Claude's built-in browser and Claude fixes the layout spread by
   spread. Nothing is deleted: photos taken out go to Lupa's temporary storage.
9. At the end: "Give me the trip report."

## Your layout rules

The example rules (edit them to taste when Claude asks):

- Chronological by shooting time, reading right to left (RTL book)
- Each photo in a frame of its own orientation (portrait/landscape)
- No face on the center fold of a lay-flat spread
- At most 8 photos per spread
- Only the best shots; follow any count you name ("2 best of each kid")
- Family photos get the big frames; a lone animal never fills a page
- Family cover photo; closing photo alone on the last page
- One QR-code page for the videos, alone on a full page, nothing cut

Add a rule any time while Claude works ("no more than 6 per spread") and it is saved
for the rest of the book.

Needs: Claude desktop app linked to your Mac, a Lupa account (Lupa connector), and
optionally a YouTube channel for the videos.

## Files

| Path | What it does |
|---|---|
| `SKILL.md` | Instructions Claude follows |
| `scripts/sort_photos.py` | Sorts loose files by date taken and place |
| `scripts/import_from_album.py` | Brings in only never-imported files from a Photos album export |
| `scripts/burst_groups.py` | Finds bursts and builds the review data |
| `scripts/tilt_check.py` | Suggests straightening, with before/after previews |
| `scripts/trip_report.py` | End-of-trip report and video lists |
| `lupa/editor_helpers.js` | Helpers Claude uses in the Lupa web editor |
| `album_rules.example.md` | Example photo-book layout rules |
| `review/index.html` | Side-by-side burst review page |
| `setup/*.command` | Install / check / uninstall the folder watcher |
| `albuminator_settings.example.json` | All settings with defaults |

## Settings

`.albuminator_settings.json` in the trip folder: `organize` (location_date, location, date),
`timezone`, `places`, `burst_seconds` (15), `tilt_min_percent` (8), `horizon_min_percent` (3),
`tilt_max_percent` (27), `keep_people`, `mode` (ask / auto), `photos_album`,
`album_rules` (your layout rules file).
