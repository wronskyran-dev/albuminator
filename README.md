# Albuminator 📸

A Claude skill that turns a messy folder of trip photos into an album-ready one:

- **Sorts** photos and videos by place (GPS) and date: `01 - Chiang Mai/2026-12-01`
- **Picks the best shot of each burst** (eyes open, looking at the camera, smiling, good light) and shows you the alternatives side by side so you can swap
- **Straightens tilted horizons**, especially sea horizons
- **Removes strangers** from the background with Photos' Clean Up (optional), never the people you list
- **Never deletes anything**: set-aside shots and originals are kept
- **Builds the printed photo book** (Lupa): uploads in order, then rearranges every spread in the Lupa web editor by **your own layout rules** (chronology, orientation, faces off the fold, photos per spread…)
- **Videos in the book**: one unlisted YouTube playlist per day and a single QR-code page
- **End-of-trip report** and per-place video lists
- **Privacy-first**: everything runs on your Mac

Mac only for now.

**[⬇ Download albuminator.skill](https://github.com/wronskyran-dev/albuminator/raw/main/albuminator.skill)** and add it to Claude as a skill.

## Your steps, simply

This is everything **you** do. Claude does the rest and tells you when it needs you.

**Before you start (once)**
1. Install the **Claude desktop app** on your Mac and sign in.
2. Download **albuminator.skill** (link above) and add it in Claude as a skill.
3. In the Claude app, press **+ → Add folder** and pick your trip photos folder.
4. Want strangers removed from photos? Turn on **Computer use** in the Claude app settings.
5. Making a printed book? Have a **Lupa account** and connect the **Lupa connector (MCP)**
   in Claude's connectors, signed in with that account. Without it Claude can't create or
   arrange the book.

**Organizing the photos**
6. Type: **"Run the albuminator on my trip photos."**
7. Answer Claude's few questions: which folder, how to organize, remove strangers or not,
   ask you first or just do it. If you chose to remove strangers, add a photo of each
   family member or friend who must stay.
8. Copy new photos into the folder any time and say **"sort the new photos"** (or
   **"get the new photos from the album"** if they're in a Photos shared album).
9. Look at the review page Claude sends you: keep its picks, or swap with one tap.
10. Approve the suggested fixes (straightening, removing strangers) - or let Claude do
   them if you chose "just do it". Your originals are always kept.

**Making the printed book (Lupa)**
11. Type: **"Make a Lupa album."** Look at the example layout rules and keep them,
    change them, or write your own.
12. Pick the cover photo and closing photo when Claude asks, and say yes to the book setup.
13. Drag the upload folder Claude prepared into Lupa's upload page.
14. Sign in to Lupa in the browser inside the Claude app, then let Claude arrange the
    pages. Check the book and tell Claude anything you'd like changed.

**Videos in the book (optional)**
15. Open a YouTube channel and verify it by phone in YouTube Studio (once).
16. Sign in to YouTube in the browser inside the Claude app.
17. When Claude opens the upload window, pick the files it names (one day at a time).
18. Approve the short captions for the QR-code page.

**Finishing**
19. Order the book in Lupa yourself (Claude never pays for anything).
20. Say **"Give me the trip report."**

You never open Terminal or run any script.

## How it works (more detail)

1. Download `albuminator.skill` (link above) and add it to Claude as a skill, and link Claude to your Mac (Claude desktop app, *Add folder*).
2. Say: **"Run the albuminator on my trip photos."**
3. Claude asks:
   - which folder (it suggests one),
   - how to organize (place + date by default),
   - whether to **remove strangers** from backgrounds (optional, off by default). If you
     say yes, Claude works in the Photos app on your Mac (Clean Up), about 1–2 minutes per
     photo: keep the Claude desktop app open with Computer use on, the Mac awake, and
     Photos free while it works. Every photo is backed up first. You then give photos of
     anyone who must **never** be removed.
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

## Videos in the book (YouTube + QR page)

When you make the album, Claude asks if you want your videos in it. If yes, it walks you
through it:

1. **Once:** have a YouTube channel (a new one just for the trip is fine), verify it by
   phone in YouTube Studio (without it YouTube allows only ~10 uploads a day, 15 minutes
   each), and sign in to YouTube in Claude's built-in browser.
2. Claude creates one **unlisted** playlist per day (only people with the link can watch).
3. For each day, Claude opens the upload window and tells you which files to pick (the Mac
   file picker is the one thing you click yourself). Claude fills in titles, playlist and
   visibility, and saves.
4. If a video is blocked for music, Claude offers a muted copy.
5. Claude makes one QR-code page (a code per day, with a short caption you approve) that
   goes into the book, and gives you all the playlist links to share.

## You never run scripts

Everything in `scripts/` is for Claude: it copies them into your trip folder and runs
them itself, installing whatever they need. You never open Terminal or touch Python.
The only optional manual step is one double-click on `setup/install_watcher.command` if
you want new photos to sort themselves.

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

Needs: Claude desktop app linked to your Mac, a Lupa account with the **Lupa connector (MCP)** connected in Claude, and
optionally a YouTube channel for the videos.

## Files

| Path | What it does |
|---|---|
| `SKILL.md` | Instructions Claude follows |
| `scripts/*.py` | Run by Claude, never by you: |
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
`tilt_max_percent` (27), `remove_strangers` (false), `keep_people`, `mode` (ask / auto), `photos_album`,
`album_rules` (your layout rules file).
