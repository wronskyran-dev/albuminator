---
name: albuminator
description: Organize a trip's photos and videos on a Mac into place and date folders, pick the best shot of each burst, straighten horizons, optionally clean strangers out of backgrounds, and build a printed Lupa photo book laid out by the user's own rules. Use when the user wants to sort or prepare trip photos, make a photo album or book, or says "albuminator".
---

# Albuminator

Turns a folder of trip photos and videos into a clean album: sorted by place and
date, one best shot per burst, level horizons, no strangers in the background.
Nothing is ever deleted: set-aside shots and originals are always kept.

Mac only (v1). Works on the user's computer through the device shell
(`mcp__remote-devices__device_bash`), and on Photos (Clean Up) through computer use.
Scripts are in `scripts/` next to this file. **The user never runs Python or any
script.** Claude copies the scripts into the trip folder's `.albuminator/` the first time
and runs them itself through the device shell, installing any missing library there
(`pip install pillow pillow-heif numpy opencv-python-headless reverse_geocoder`) without
asking the user to do anything. Never tell the user to open Terminal or run a command.
The only optional thing the user does by hand is the one double-click that installs the
folder watcher (see Watcher), and only if they want it.

## Telling the user their part

At the first run, and whenever the user asks "what do I need to do?", give them the short
numbered list of their own steps from README.md ("Your steps, simply"), in their language,
only the part that is next for them. At every point where Claude needs them (a question, a
sign-in, picking files, dragging the upload folder, approving), say in one plain sentence
exactly what to do and where; never send them to a command line.

## Start flow (first run on a folder)

Ask these in one go (AskUserQuestion where available), then explain and create:

1. **Which folder?** Suggest the likely one (a recent folder in Pictures, Documents or
   Desktop full of photos), or accept a path. Request folder access if it isn't connected.
2. **How to organize?** Default *location + date* (`NN - Place/YYYY-MM-DD`, videos in
   `NN - Place/Videos/YYYY-MM-DD`). Other choices: *location only*, *date only*.
3. **Remove strangers from the background?** Yes / No (default No; it can be turned on
   later). Before they answer, explain what Yes means while it runs: Claude opens the
   Photos app on their Mac and uses Clean Up on each chosen photo through computer use,
   about one to two minutes per photo; the Claude desktop app must be open with Computer
   use turned on, they approve access to Photos once, the Mac has to stay awake, and they
   shouldn't use Photos at the same time. Every photo is backed up first in
   `Originals before modifications/`, and in *Ask me* mode nothing is cleaned without
   their approval. Save `remove_strangers` (true/false).
   If Yes, ask exactly: "Please provide photo references of anyone who should not be
   removed during background cleanup." (family, friends, guides - anyone). Save the photos
   into `Keep people/` in the trip folder, one file per person, named after them.
   If No, skip the stranger scan (batch step 4) and every cleanup.
4. **Mode?** *Ask me* (default): every pick, straightening and cleanup waits for approval.
   *Run independently*: Claude decides, applies, then gives a summary with an easy undo.
   The user can switch any time ("ask me from now on" / "just do it").

Then, before creating anything, explain the folders in a short list:
- `NN - Place/` - the album, numbered in trip order
- `Unsorted or Almost Identical/` - shots set aside from bursts (never deleted)
- `Originals before modifications/` - untouched copies of every edited photo
- `Needs location - <date>/` - photos without GPS; rename the folder to `<Place> - <date>`
- `Duplicates - already sorted/` - exact copies of files already filed
- `Tilt review/` - before/after previews of suggested straightening
- `Albuminator report/` - end-of-trip summary and per-place video lists

Write `.albuminator_settings.json` (see `albuminator_settings.example.json`): organize,
timezone (ask or infer from the GPS of the first photos), known places if the user names
them, `keep_people`, `mode`. Offer the watcher (`setup/install_watcher.command`, one
double-click) so new files sort themselves.

## Import from a Photos shared album ("get the new photos")

When the user asks to bring in photos from the album (setting `photos_album`, e.g.
"Thailand 2026"; ask for the name the first time and save it), do it without asking
whether it was done before - the record makes repeats harmless:

1. First time only: `python3 scripts/import_from_album.py "<trip>" --init` records every
   file already in the trip folder, so none of it comes in again.
2. Computer use, Photos: sidebar > Shared Albums > the album > click a photo > Cmd+A >
   File > Export > **Export Unmodified Originals** (File Name: Use File Name) >
   Cmd+Shift+G > `<trip>/.albuminator/inbox` > Export. Wait until the export finishes
   (the count of files in the inbox stops growing).
3. `python3 scripts/import_from_album.py "<trip>" "<trip>/.albuminator/inbox" [--since YYYY-MM-DD]`
   (use --since when the user says earlier days are already done) moves only
   files never imported before to the top of the trip folder (by fingerprint, or same
   name + date taken), and records them. Files deleted or edited later are still
   recognized and skipped.
4. Clear `<trip>/.albuminator/inbox/_already imported` (ask for delete permission on the
   trip folder; if refused, move it to `_to_delete/` and tell the user).
5. Continue with the batch steps below, and tell the user how many were new.

Shared albums keep reduced-size copies (about 2048 px on the long side, lower-quality
video). If the photos are also in the user's own library, exporting from there gives
full size; mention this once.

## Each new batch

Run these in order. In *Ask me* mode, steps 3 and 4 need approval; step 5 runs only when
the user says now or tonight. In *Run independently* mode do everything, then report.

1. **Sort.** `python3 scripts/sort_photos.py "<trip>"`. Only loose files at the top of the
   trip folder move. Never restructure folders the user already has. Report the counts
   and any `Needs location` folders.
2. **Best of each burst.** `python3 scripts/burst_groups.py "<trip>" <workdir> <day folders>`
   finds bursts and makes a first guess. Then **look at every burst yourself** and pick by
   the user's rules (below). Fix `k` and `why` in data.json. Move the non-keepers to
   `Unsorted or Almost Identical/<same relative path>`. Publish the review page
   (`review/index.html` + data.json + `s/` + `b/`) as an artifact so the user sees each
   keeper beside its alternatives, with the reason, and can press *Keep instead*,
   *Keep too* or *Set aside*, then *Copy changes* and paste them back. Apply pasted changes.
3. **Tilt check, keepers only.** `python3 scripts/tilt_check.py "<trip>" --keepers <photos>`
   writes before/after previews to `Tilt review/`, each labelled with what it was
   levelled on: a sea horizon (stricter `horizon_min_percent`), the floor (level tile
   seams, steps, table edges - trusted over verticals), or vertical lines that lean the
   same way on both sides. Converging verticals (phone pointed up at a tree or building,
   or down at a table) are perspective, not tilt, and are ignored. When a far edge
   (pool end, water line, a distant rail) or the longest level line is already level,
   the photo counts as straight even if the near floor slopes - the user prefers the
   far edge level over the floor. Pool edges with
   plants above are not horizons. Open each preview and drop any whose "after" looks
   more crooked than the "before"; selfies and deliberate angles stay as they are.
4. **Stranger scan, keepers only** (only if `remove_strangers` is true). Compare every face/person against `Keep people/`.
   Only those people are protected. Anyone else in the background is a stranger. If
   unsure who someone is (a child near the family, a guide), **ask**; never guess.
   Suggest removal only where the background will not be visibly distorted.
5. **Edits.** Tilt and stranger fixes for the same photo are reviewed and applied together.
   First copy the original to `Originals before modifications/<same relative path>`.
   Stranger removal: Photos > import the file > Edit > Clean Up > brush the person >
   Done > Export (Max JPEG) > replace the file, keeping EXIF and orientation 1.
   Before Done, zoom in on every protected person near a removed area (head, ears,
   hair, hands, shoulders): Clean Up can eat into them. If any part of them changed,
   undo that stroke or leave the photo as it is.
   Straightening: `straighten(im, angle)` from tilt_check.py on the exported file,
   then re-measure to confirm the horizon is level.

## Picking rules (default; learn from the user's swaps)

- A burst = same pose/scene within `burst_seconds` (15 s), even if framing or orientation
  changed. Split it if the subject changes. Action shots are duplicates only if they show
  the same moment.
- Prefer: everyone's eyes open (never keep closed eyes when an open-eyes shot exists) >
  looking at the camera > smiling > best light and exposure > sharpest.
- A deliberate funny face (the group pulling a sad face, pouting, sticking out tongues
  together) is its own pose, not a "not ready" shot. Keep the best of those as well as
  the best smiling shot from the same burst.
- When the user swaps a pick, say what you learned and apply it to the next batches.

## Safety rules

- Never delete. On the device shell `rm` is blocked anyway; move to `_to_delete/` if the
  user asks to remove something, and tell them.
- Never edit a photo without a backup in `Originals before modifications/`.
- Never remove anyone in `Keep people/`, and ask when unsure.
- Processing stays on the user's Mac; photos are only staged to Claude's workspace for
  looking at them or building the review page, which stays private to the user.

## Photo book (Lupa)

Goal: a printed lay-flat book that reads like the trip, not Lupa's auto layout.

**Layout rules come from the user.** Before the first layout work on a trip, show the
example list from `album_rules.example.md` and ask the user to keep it, change any line, or
write their own (AskUserQuestion where available: "Use these rules / Edit them / Write my
own"). Save the result as `.albuminator/album_rules.md` in the trip folder and follow it
for every spread. When the user gives a new rule mid-work ("no more than 8 per spread",
"a lone elephant shouldn't fill a page"), add it to that file at once and apply it from
then on. Rules that aren't about layout (never delete, temporary storage) stay fixed:
- Never delete photos: anything taken out goes to Lupa's temporary storage (אחסון זמני).
- Don't touch spreads the user edited by hand.
- Report every place a rule had to bend (e.g. a minute out of order to keep a face off
  the fold) and every photo moved to storage.

**Prepare before upload:** copy the chosen photos into `Lupa album/Upload - <trip>/` with a
`NNN_` prefix in time order, cover first and closing last. Set EXIF DateTimeOriginal on
the cover, QR page and closing copies so Lupa sorts them where they belong (cover = trip
start, QR = last day 23:58, closing = 23:59). Lupa's own layout still ignores the cover
choice and crops freely, so plan on fixing it in the editor afterwards.

**Lupa connector required.** The book is created and managed through the Lupa MCP
connector (tools named like `start_album`, `get_upload_link`, `finish_album`). Before any
book work, check it is connected; if not, find it with SearchMcpRegistry
(["lupa", "photo book"]) and offer it with SuggestConnectors, and tell the user in one
line that they need to connect it with their Lupa account. Don't start the book without it.

**Creating the book (Lupa connector):** match the format of a book the user printed before
if they ask (list_my_albums > get_album; e.g. "פנורמי גדול הולנדי" = panoramic_layflat),
direction RTL, density multiple. Uploads from Claude's side are blocked, so build the
ordered upload folder and the user drags it into Lupa's page; confirm with
wait_for_upload. Themes have no preview outside the app: offer to build and switch theme
later (change_theme keeps photos and layout). finish_album only after one explicit yes to
the whole proposal. The book opens in the browser at online-v3.lupa.co.il/photo-stack/<token>
(that page is the photo pool; the book itself is under "הספרים שלי").

**Videos and the QR page (guide the user step by step; Claude does the uploading):**
1. Ask whether they want the trip videos in the book. If yes, explain the plan in a few
   lines: each video goes to YouTube as *unlisted* (only people with the link can watch),
   one unlisted playlist per day, and the book gets ONE page of QR codes, one per day.
2. What the user does once: have a YouTube channel (create one in YouTube Studio if
   they have none; a separate channel for the trip is fine), verify it by phone in
   YouTube Studio (unverified channels are limited to about 10 uploads a day and 15
   minutes per video; verified, far more), and sign in to YouTube in Claude's built-in
   browser.
3. Claude creates the day playlists in YouTube Studio and opens the upload dialog. The
   Mac file picker can't be operated by Claude, so tell the user exactly which folder and
   files to select (one day at a time, never files already uploaded), wait for "selected",
   then Claude fills every title (Trip – DD.MM – video N), the playlist, "not made for
   kids", Unlisted, and saves. Keep videos separate unless the user asks to merge.
4. If YouTube blocks a video for copyrighted music, offer a muted copy
   (`ffmpeg -an -c:v copy`) and replace it after the user approves.
5. QR page: one code per day's playlist with the date and a short caption the user
   approves (they can drop days), Hebrew/RTL text drawn with Pillow + raqm (no
   python-bidi on top, it reverses twice), every code checked with pyzbar; the page goes
   into the upload folder as the last-day 23:58 photo.
6. Give the user the playlist links as a ready-to-share list. If links don't open from a
   child's Google account ("לא ניתן לגשת לתוכן הזה באמצעות חשבון Google שלך"), that is
   Family Link, not the videos: watch signed out or from a parent's device, or raise the
   YouTube content level in Family Link; marking videos "made for kids" doesn't fix it.

**Choosing what stays (before touching the editor):** read every spread's photo times from
the page panel, map them to the upload files by EXIF time, and build contact sheets per
spread (spread number, file number, time, H/V). Decide removals from the sheets, merge
spreads that hold only 2–3 photos of the same activity, and look in the trip folder by
time for any photo the user says is missing before saying it isn't there.

**Editing in the Lupa web editor** (online-v3.lupa.co.il, works on a Mac; the user signs
in in the built-in browser; decline non-essential cookies). The editor is a React app
with dnd-kit; `lupa/editor_helpers.js` has the working helpers for `browser_repl`:
- Album data: React prop `currentAlbum.images` (imageId, creationDate = EXIF time,
  original size, `facesVision` face boxes). Spread tree: `album.m_treeV5` on the page
  panel thumbnails (`data-testid="sidebar-album-page-N"`, prop `imagesMap`).
- Frames: `data-testid="drop-zone-editor-<frame>-<page>-<n>"`; the photo in each is the
  `draggableData.image_name` found by walking up the fiber from its `<img>`; `crop` is in
  a space where the image's short side is 900 px.
- Work with the viewport emulated at 1400 × 900; set it back to null before the user clicks
  anything in the browser, or their clicks miss.
- Cover: "כריכה" tab > "תמונות לכריכה" panel > drag the chosen photo onto the cover photo.
- Swap two photos on a spread: drag one onto the other (`tab.drag`).
- Remove a photo: hover it, click the X at its top-right; it goes to temporary storage.
- Add a photo to a spread: drag from temporary storage with *step-by-step synthetic
  pointer events* (pointerdown on the thumbnail, ~20 pointermoves, wait); a
  `drop-zone-add-image-editor-*` zone ("הוספת תמונה לעמוד") appears under the spread;
  release on it. A one-step drag only replaces a frame.
- Move a photo between spreads: remove it (to storage), open the other spread, add it.
- Delete a spread: page panel (סידור עמודים) > hover thumbnail > `aria-label=delete_icon`
  > "אוקיי, תמחקו"; its photos go to storage. Add pages: "הוספת עמודים" > before/after.
- Layouts (סידור תמונות) list only layouts for the current photo count; each item's
  `m_containers` gives frame x, y, width, height in spread units (7087 × 2551, fold at
  3543). Score every layout: orientation mismatch (portrait in a frame wider than 1.4 = 4,
  landscape in a portrait frame = 4, square = 1) + a frame crossing the fold in its middle
  60% = 5. Apply the lowest, then sort photos into reading order by swaps, put a family
  photo (3+ faces) in the largest frame away from the fold and keep the rest in order,
  (only when that frame is at least 1.5× the median frame, otherwise all frames are equal
  and order wins), then check faces against the fold (when the user's rules ask for it) with `facesVision` + crop (margin = face width + 10 px)
  and swap the nearest-in-time photo in until no face is on it. Look at every spread.
- Changes save automatically; Undo works only until the panel autosaves.
- Report what was moved to storage and any place chronology bent by a minute or two to
  keep a face off the fold.

## End of trip

`python3 scripts/trip_report.py "<trip>"` writes `Albuminator report/report.md` (counts per
place and day, set aside, edited) and `videos - <place>.txt` lists, ready to become one
QR code page per place in a printed album. Share the summary with the user.

## Watcher

`setup/install_watcher.command` installs a launch agent per trip folder that runs the
sorter about a minute after copying stops, plus every 5 minutes as a safety net, and
leaves `.pending_review` for Claude. `check_watcher.command` writes `setup/status.txt`;
`uninstall_watcher.command` stops all watchers. If notifications show a batch is
waiting, continue from step 2.
