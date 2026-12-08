#!/usr/bin/env python3
"""Albuminator sorter: file loose photos/videos in a trip folder by DATE TAKEN
and WHERE they were taken (GPS).

Layouts (setting "organize" in <trip folder>/.albuminator_settings.json):
  location_date (default)  <NN - Place>/<YYYY-MM-DD>   videos: <NN - Place>/Videos/<date>
  location                 <NN - Place>                videos: <NN - Place>/Videos
  date                     <YYYY-MM-DD>                videos: Videos/<date>

Usage: python3 sort_photos.py <trip folder> [--dry-run]
Only loose files directly in the trip folder are moved. Exact duplicates of
already-sorted files go to "Duplicates - already sorted". Files with no date go
to "Unsorted". Files whose place is unknown wait in "Needs location - <date>".
Needs: pip install pillow pillow-heif  (optional, for place names offline: reverse_geocoder)
"""
import os, re, shutil, struct, sys, hashlib, json
from datetime import datetime, timedelta, timezone

from PIL import Image
try:
    import pillow_heif
    pillow_heif.register_heif_opener()
except ImportError:
    pass

IMAGE = {'.heic', '.heif', '.jpg', '.jpeg', '.png', '.tif', '.tiff', '.webp', '.dng'}
VIDEO = {'.mov', '.mp4', '.m4v'}
SETTINGS = {}


def load_settings(folder):
    p = os.path.join(folder, '.albuminator_settings.json')
    try:
        return json.load(open(p))
    except Exception:
        return {}


def local_tz():
    """Trip time zone (setting "timezone", e.g. "Asia/Bangkok"); used for videos stored in UTC."""
    name = SETTINGS.get('timezone')
    if name:
        try:
            from zoneinfo import ZoneInfo
            return ZoneInfo(name)
        except Exception:
            pass
    return datetime.now().astimezone().tzinfo
EXIF_RE = re.compile(r'(\d{4}):(\d{2}):(\d{2})')
ISO_RE = re.compile(rb'(20\d{2})-(\d{2})-(\d{2})T\d{2}:\d{2}:\d{2}(?:[+-]\d{2}:?\d{2}|Z)')
XMP_RE = re.compile(r'(?:DateCreated|DateTimeOriginal|CreateDate)[^0-9]{1,5}(\d{4})-(\d{2})-(\d{2})')


def _ymd(m):
    y, mo, d = (int(x) for x in m.groups()[:3])
    if y < 1990:
        return None
    try:
        return datetime(y, mo, d).date()
    except ValueError:
        return None


def image_date(path):
    try:
        with Image.open(path) as im:
            exif = im.getexif()
            sub = exif.get_ifd(0x8769) if exif else {}
            for v in (sub.get(36867), sub.get(36868), exif.get(306) if exif else None):
                if isinstance(v, bytes):
                    v = v.decode('ascii', 'ignore')
                if isinstance(v, str):
                    m = EXIF_RE.match(v.strip())
                    if m and _ymd(m):
                        return _ymd(m)
            xmp = im.info.get('XML:com.adobe.xmp') or im.info.get('xmp')
            if isinstance(xmp, bytes):
                xmp = xmp.decode('utf-8', 'ignore')
            if isinstance(xmp, str):
                m = XMP_RE.search(xmp)
                if m and _ymd(m):
                    return _ymd(m)
    except Exception:
        pass
    return None


def _find_box(f, end, name):
    """Scan boxes from current position to end; return (start, size) of box `name`."""
    while f.tell() + 8 <= end:
        start = f.tell()
        hdr = f.read(8)
        if len(hdr) < 8:
            return None
        size, typ = struct.unpack('>I4s', hdr)
        if size == 1:
            size = struct.unpack('>Q', f.read(8))[0]
        elif size == 0:
            size = end - start
        if size < 8:
            return None
        if typ == name:
            return start, size
        f.seek(start + size)
    return None


def video_date(path):
    try:
        fsize = os.path.getsize(path)
        with open(path, 'rb') as f:
            box = _find_box(f, fsize, b'moov')
            if not box or box[1] > 50_000_000:
                return None
            f.seek(box[0])
            moov = f.read(box[1])
    except Exception:
        return None
    # Capture date with time-zone offset (iPhone creationdate / ©day). It
    # survives exports from Photos, while mvhd then holds the EXPORT time.
    m = ISO_RE.search(moov)
    if m and _ymd(m):
        return _ymd(m)
    i = moov.find(b'mvhd')
    if i < 0:
        return None
    ver = moov[i + 4]
    secs = struct.unpack('>Q', moov[i + 8:i + 16])[0] if ver == 1 else struct.unpack('>I', moov[i + 8:i + 12])[0]
    if secs == 0:
        return None
    dt = datetime(1904, 1, 1) + timedelta(seconds=secs)
    if dt.year < 2000:
        return None
    gopro = b'GoPro' in moov or b'GPMF' in moov or os.path.basename(path).upper().startswith(('GX', 'GH', 'GOPR', 'GP'))
    if not gopro:  # QuickTime spec: UTC -> convert to the trip time zone
        dt = dt.replace(tzinfo=timezone.utc).astimezone(local_tz()).replace(tzinfo=None)
    return dt.date()


def _md5(p):
    m = hashlib.md5()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            m.update(b)
    return m.hexdigest()


def already_sorted(folder, f):
    """True if a byte-identical copy of f (any name) already exists in a subfolder."""
    src = os.path.join(folder, f)
    size = os.path.getsize(src)
    h = None
    for root, dirs, files in os.walk(folder):
        if root == folder:
            dirs[:] = [d for d in dirs if not d.startswith('.') and d != 'Duplicates - already sorted']
            continue
        for g in files:
            q = os.path.join(root, g)
            try:
                if os.path.getsize(q) != size:
                    continue
            except OSError:
                continue
            h = h or _md5(src)
            if _md5(q) == h:
                return True
    return False

# Places come from the setting "places": [{"name": "Chiang Mai", "lat": 18.79,
# "lon": 98.99, "radius_km": 150}, ...]. Nearest place in range wins. A point
# outside every place is named offline with the reverse_geocoder package when
# it is installed (nearest town, grouped within "auto_place_radius_km").
def places():
    out = []
    for x in SETTINGS.get('places', []):
        try:
            out.append((x['name'], float(x['lat']), float(x['lon']), float(x.get('radius_km', 25))))
        except Exception:
            pass
    return out


ISO6709_RE = re.compile(rb'([+-]\d{1,2}\.\d{2,})([+-]\d{1,3}\.\d{2,})')


def _km(a, b):
    from math import radians, sin, cos, asin, sqrt
    la1, lo1, la2, lo2 = map(radians, (a[0], a[1], b[0], b[1]))
    h = sin((la2 - la1) / 2) ** 2 + cos(la1) * cos(la2) * sin((lo2 - lo1) / 2) ** 2
    return 6371 * 2 * asin(sqrt(h))


def image_gps(path):
    try:
        with Image.open(path) as im:
            g = im.getexif().get_ifd(0x8825)
        if not g or 2 not in g or 4 not in g:
            return None
        f = lambda v: float(v[0]) + float(v[1]) / 60 + float(v[2]) / 3600
        la = f(g[2]) * (-1 if g.get(1) == 'S' else 1)
        lo = f(g[4]) * (-1 if g.get(3) == 'W' else 1)
        if la != la or lo != lo or not (la or lo):  # NaN or 0,0 = no fix
            return None
        return (la, lo)
    except Exception:
        return None


def video_gps(path):
    try:
        fsize = os.path.getsize(path)
        with open(path, 'rb') as f:
            box = _find_box(f, fsize, b'moov')
            if not box or box[1] > 50_000_000:
                return None
            f.seek(box[0])
            m = ISO6709_RE.search(f.read(box[1]))
        return (float(m.group(1)), float(m.group(2))) if m else None
    except Exception:
        return None


def place_for(gps):
    """Known place name for a GPS point, '' if no GPS, None if unknown place."""
    if not gps:
        return ''
    best = min(((_km(gps, (la, lo)), n) for n, la, lo, r in places() if _km(gps, (la, lo)) <= r), default=None)
    if best:
        return best[1]
    if SETTINGS.get('auto_place_names', True):
        try:
            import reverse_geocoder as rg
            hit = rg.search([gps], mode=1, verbose=False)[0]
            name = hit.get('name') or hit.get('admin1')
            if name:
                # remember it so nearby photos join the same place folder
                SETTINGS.setdefault('places', []).append({'name': name, 'lat': gps[0], 'lon': gps[1],
                                                          'radius_km': SETTINGS.get('auto_place_radius_km', 20)})
                return name
        except Exception:
            pass
    return None


def place_folders(folder):
    out = {}
    for d in os.listdir(folder):
        m = re.match(r'(\d+) - (.+)$', d)
        if m and os.path.isdir(os.path.join(folder, d)):
            out[m.group(2).lower()] = (int(m.group(1)), d)
    return out


def get_place_folder(folder, name, dry):
    pf = place_folders(folder)
    for key, (_, d) in pf.items():
        if key == name.lower() or key.endswith(name.lower()):
            return d
    nxt = max([n for n, _ in pf.values()], default=0) + 1
    d = f'{nxt:02d} - {name}'
    if not dry:
        os.makedirs(os.path.join(folder, d), exist_ok=True)
    return d


def existing_date_place(folder, date_s):
    """Place folder that already has this date (photos or videos), else None."""
    for d in sorted(os.listdir(folder)):
        if re.match(r'\d+ - ', d) and (os.path.isdir(os.path.join(folder, d, date_s)) or
                                       os.path.isdir(os.path.join(folder, d, 'Videos', date_s))):
            return d
    return None


def latest_place_before(folder, date_s):
    """Place folder holding the most recent date on or before date_s."""
    best = None
    for d in os.listdir(folder):
        if not re.match(r'\d+ - ', d):
            continue
        for sub in (os.path.join(folder, d), os.path.join(folder, d, 'Videos')):
            if os.path.isdir(sub):
                for x in os.listdir(sub):
                    if re.match(r'\d{4}-\d{2}-\d{2}$', x) and x <= date_s and (best is None or x > best[0]):
                        best = (x, d)
    return best[1] if best else None


HOLD = 'Needs location'
HOLD_RE = re.compile(r'(.+?) - (\d{4}-\d{2}-\d{2})$')


def file_named_holds(folder, dry):
    """Top-level '<Place> - YYYY-MM-DD' folders (a renamed 'Needs location -
    <date>' folder) are moved into <NN - Place>/<date> and <NN - Place>/Videos/<date>."""
    done = {}
    for d in sorted(os.listdir(folder)):
        m = HOLD_RE.match(d)
        src = os.path.join(folder, d)
        if not m or not os.path.isdir(src) or re.match(r'\d+ - ', d):
            continue
        name, ds = m.group(1).strip(), m.group(2)
        if name.lower() == HOLD.lower() or not name:
            continue
        place_dir = get_place_folder(folder, name, dry)
        for f in sorted(os.listdir(src)):
            p = os.path.join(src, f)
            ext = os.path.splitext(f)[1].lower()
            if f.startswith('.') or not os.path.isfile(p) or ext not in IMAGE | VIDEO:
                continue
            dest_dir = os.path.join(folder, place_dir, 'Videos' if ext in VIDEO else '', ds)
            dest = os.path.join(dest_dir, f)
            base, e = os.path.splitext(f)
            n = 1
            while os.path.exists(dest):
                dest = os.path.join(dest_dir, f'{base}_{n}{e}')
                n += 1
            if not dry:
                os.makedirs(dest_dir, exist_ok=True)
                shutil.move(p, dest)
            done[f'{place_dir}/{ds}'] = done.get(f'{place_dir}/{ds}', 0) + 1
    return done


def layout(place_dir, ds, is_vid):
    mode = SETTINGS.get('organize', 'location_date')
    v = ['Videos'] if is_vid else []
    if mode == 'location':
        return [place_dir] + v
    if mode == 'date':
        return v + [ds]
    return [place_dir] + v + [ds]


def main():
    global SETTINGS
    folder = sys.argv[1]
    dry = '--dry-run' in sys.argv
    SETTINGS = load_settings(folder)
    files = sorted(f for f in os.listdir(folder)
                   if os.path.isfile(os.path.join(folder, f)) and not f.startswith('.')
                   and os.path.splitext(f)[1].lower() in IMAGE | VIDEO)
    named = file_named_holds(folder, dry)
    if named:
        print('Filed by the location you gave: ' + ', '.join(f'{k}: {v}' for k, v in sorted(named.items())))
    if not files:
        if not named:
            print('No new files to sort.')
        return
    counts, unsorted, need_loc = {}, [], {}
    new_photos = []
    info = []
    for f in files:
        p = os.path.join(folder, f)
        ext = os.path.splitext(f)[1].lower()
        if already_sorted(folder, f):
            dd = os.path.join(folder, 'Duplicates - already sorted')
            if not dry:
                os.makedirs(dd, exist_ok=True)
                t = os.path.join(dd, f)
                b, e2 = os.path.splitext(f)
                n = 1
                while os.path.exists(t):
                    t = os.path.join(dd, f'{b}_{n}{e2}')
                    n += 1
                shutil.move(p, t)
            counts['Duplicates - already sorted'] = counts.get('Duplicates - already sorted', 0) + 1
            continue
        is_vid = ext in VIDEO
        d = video_date(p) if is_vid else image_date(p)
        if d and d > datetime.now(local_tz()).date():
            d = None  # camera clock is wrong (date in the future)
        info.append((f, p, is_vid, d, place_for(video_gps(p) if is_vid else image_gps(p))))
    # Places seen by GPS in this batch, per date (for files without GPS)
    batch_place = {}
    for f, p, v, d, pl in info:
        if d and pl:
            batch_place.setdefault(d, {}).setdefault(pl, 0)
            batch_place[d][pl] += 1
    for f, p, is_vid, d, pl in info:
        if not d:
            unsorted.append(f)
            dest_dir = os.path.join(folder, 'Unsorted')
            key = 'Unsorted'
        else:
            ds = d.isoformat()
            if SETTINGS.get('organize') == 'date':
                place_dir = ''
            elif pl:  # GPS says where
                place_dir = get_place_folder(folder, pl, dry)
            elif pl == '' and batch_place.get(d):
                place_dir = get_place_folder(folder, max(batch_place[d], key=batch_place[d].get), dry)
            elif pl == '' and existing_date_place(folder, ds):
                place_dir = existing_date_place(folder, ds)
            else:  # no location data (or a place not in the list): ask, don't guess
                place_dir = None
            if place_dir is None:
                hold = f'{HOLD} - {ds}'
                need_loc[hold] = need_loc.get(hold, 0) + 1
                dest_dir = os.path.join(folder, hold)
                key = hold
            else:
                dest_dir = os.path.join(folder, *layout(place_dir, ds, is_vid))
                key = os.path.relpath(dest_dir, folder)
        dest = os.path.join(dest_dir, f)
        base, e = os.path.splitext(f)
        n = 1
        while os.path.exists(dest):
            dest = os.path.join(dest_dir, f'{base}_{n}{e}')
            n += 1
        counts[key] = counts.get(key, 0) + 1
        if not dry:
            os.makedirs(dest_dir, exist_ok=True)
            shutil.move(p, dest)
            if not is_vid and d:
                new_photos.append(dest)
    if need_loc:
        print('LOCATION NEEDED: ' + ', '.join(f'{v} file(s) in "{k}"' for k, v in sorted(need_loc.items()))
              + ' - their location is missing or not a known place. Where were they taken? Rename the'
              + f' folder to "<Place> - <date>" (e.g. "Koh Samui - {sorted(need_loc)[0][-10:]}")'
              + ' and they will be filed there, or add the place to "places" in the settings.')
    print(('DRY RUN - ' if dry else '') + f'Sorted {len(files)} files:')
    for k in sorted(counts):
        print(f'  {k}: {counts[k]}')
    if unsorted:
        print('No date found:', ', '.join(unsorted))
    # Suggest straightening for tilted new photos (preview only, never applied)
    tc = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tilt_check.py')
    if new_photos and not dry and os.path.exists(tc):
        import subprocess
        r = subprocess.run([sys.executable, tc, folder] + new_photos, capture_output=True, text=True)
        print((r.stdout or '').strip() or ('Tilt check skipped: ' + (r.stderr or '').strip().splitlines()[-1:][0] if r.stderr else 'Tilt check: no output'))


if __name__ == '__main__':
    main()
