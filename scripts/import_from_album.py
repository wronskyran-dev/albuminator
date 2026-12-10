#!/usr/bin/env python3
"""Bring newly exported photos/videos into the trip folder, skipping anything
already imported before, even files the user has since deleted or edited.

Usage:
  python3 import_from_album.py <trip folder> --init
      Record everything already in the trip folder as imported (run once,
      before the first import, so nothing gets imported twice).
  python3 import_from_album.py <trip folder> <inbox folder> [--since YYYY-MM-DD]
      <inbox folder> holds a fresh export of the whole album (Photos >
      File > Export > Export Unmodified Originals). New files move to the top
      of the trip folder, ready for sort_photos.py. With --since, files taken
      before that date are left out (not imported, not recorded), for when the
      user says the earlier days are already done. Files already imported are
      left in "<inbox>/_already imported" for clean-up.

The record is "<trip folder>/.albuminator/imported.tsv": one line per file with
its content fingerprint (MD5), name, date taken and when it was imported.
A file counts as already imported when its MD5 matches, or when the same file
name with the same date taken was imported (covers re-encoded exports).
"""
import os, sys, shutil
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sort_photos import IMAGE, VIDEO, image_date, video_date, _md5  # noqa: E402

LEDGER = os.path.join('.albuminator', 'imported.tsv')
MEDIA = IMAGE | VIDEO
SKIP_DIRS = {'.albuminator', 'Albuminator report', 'Tilt review', '_to_delete'}


def stem(f):
    s = os.path.splitext(os.path.basename(f))[0]
    for suf in (' (1)', ' (2)', ' (3)', '-edited', ' (best)'):
        s = s.replace(suf, '')
    return s.upper()


def taken(p):
    try:
        d = (video_date if os.path.splitext(p)[1].lower() in VIDEO else image_date)(p)
        return d.isoformat() if d else ''
    except Exception:
        return ''


def load(trip):
    md5s, names = set(), set()
    p = os.path.join(trip, LEDGER)
    if os.path.exists(p):
        for line in open(p):
            c = line.rstrip('\n').split('\t')
            if len(c) >= 3:
                md5s.add(c[0]); names.add((stem(c[1]), c[2]))
    return md5s, names


def record(trip, rows):
    p = os.path.join(trip, LEDGER)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'a') as f:
        for r in rows:
            f.write('\t'.join(r) + '\n')


def walk(folder, skip_inbox=None):
    for root, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith('.')
                   and (skip_inbox is None or os.path.join(root, d) != skip_inbox)]
        for f in files:
            if os.path.splitext(f)[1].lower() in MEDIA and not f.startswith('.'):
                yield os.path.join(root, f)


def main():
    trip = os.path.abspath(sys.argv[1])
    now = datetime.now().strftime('%Y-%m-%d %H:%M')
    md5s, names = load(trip)
    if sys.argv[2] == '--init':
        rows = []
        for p in walk(trip):
            m = _md5(p)
            if m not in md5s:
                md5s.add(m); rows.append((m, os.path.basename(p), taken(p), now + ' (existing)'))
        record(trip, rows)
        print(f'Recorded {len(rows)} existing file(s) as imported.')
        return
    inbox = os.path.abspath(sys.argv[2])
    since = sys.argv[sys.argv.index('--since') + 1] if '--since' in sys.argv else None
    seen = os.path.join(inbox, '_already imported')
    skipped = os.path.join(inbox, '_before start date')
    new, old, early, rows = [], 0, 0, []
    for p in sorted(walk(inbox)):
        if os.path.dirname(p) in (seen, skipped):
            continue
        m, d = _md5(p), taken(p)
        if since and d and d < since:
            os.makedirs(skipped, exist_ok=True)
            shutil.move(p, os.path.join(skipped, os.path.basename(p)))
            early += 1
            continue
        if m in md5s or (d and (stem(p), d) in names):
            os.makedirs(seen, exist_ok=True)
            shutil.move(p, os.path.join(seen, os.path.basename(p)))
            old += 1
            continue
        dest = os.path.join(trip, os.path.basename(p))
        base, ext = os.path.splitext(dest); i = 1
        while os.path.exists(dest):
            dest = f'{base} ({i}){ext}'; i += 1
        shutil.move(p, dest)
        md5s.add(m); names.add((stem(p), d))
        rows.append((m, os.path.basename(p), d, now))
        new.append(os.path.basename(dest))
    record(trip, rows)
    print(f'{len(new)} new file(s) imported, {old} already imported before (skipped)'
          + (f', {early} taken before {since} (left out)' if since else '') + '.')
    for n in new[:20]:
        print('  ' + n)
    if len(new) > 20:
        print(f'  ... and {len(new) - 20} more')


if __name__ == '__main__':
    main()
