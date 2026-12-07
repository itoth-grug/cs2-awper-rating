s"""
extract_demos.py
Moves new CS2 demo files (.dem) from every .rar in your Downloads folder into
the research folder's 'demos' subfolder, checking archives BEFORE extracting.

How it saves time:
  1. Archives fully processed on an earlier run are skipped instantly
     (logged in demos/_processed_archives.json).
  2. For other archives, 7-Zip lists the contents (name, size, checksum)
     without extracting, and each demo is compared with what you already have.
  3. Only demos that are genuinely new are extracted.

A demo counts as "already have it" only if size AND checksum (CRC32) match a
file in the demos folder. A different demo with the same name (e.g. a rematch
at another event) is kept under a new name tagged with its archive's name.
The .rar files themselves are never changed.

Usage:
    python extract_demos.py
"""
import glob
import json
import os
import shutil
import subprocess
import tempfile
import zlib

DOWNLOADS = os.path.join(os.path.expanduser("~"), "Downloads")
DESTINATION = os.path.join(os.path.dirname(os.path.abspath(__file__)), "demos")PROCESSED_LOG = os.path.join(DESTINATION, "_processed_archives.json")
CRC_INDEX = os.path.join(DESTINATION, "_crc_index.json")

SEVEN_ZIP = next((p for p in (r"C:\Program Files\7-Zip\7z.exe", r"C:\Program Files (x86)\7-Zip\7z.exe")
                  if os.path.exists(p)), None)
if SEVEN_ZIP is None:
    raise SystemExit("Couldn't find 7z.exe. Edit SEVEN_ZIP in this file to point at it.")
os.makedirs(DESTINATION, exist_ok=True)


def load(path):
    return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}


processed, crc_index = load(PROCESSED_LOG), load(CRC_INDEX)


def crc32_of(path):
    """CRC32 of a file on disk, cached by name+size+modified time so each file is read once."""
    st = os.stat(path)
    key = f"{os.path.basename(path)}|{st.st_size}|{int(st.st_mtime)}"
    if key not in crc_index:
        c = 0
        with open(path, "rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                c = zlib.crc32(chunk, c)
        crc_index[key] = f"{c & 0xFFFFFFFF:08X}"
    return crc_index[key]


def have_already(name, size, crc):
    """Is a byte-identical demo (same size and CRC) already in the destination?"""
    for f in os.listdir(DESTINATION):
        p = os.path.join(DESTINATION, f)
        if f.lower().endswith(".dem") and os.path.getsize(p) == size and crc32_of(p) == crc:
            return True
    return False


def list_archive(archive):
    """Return [(path_in_archive, size, crc or None)] for the .dem files, without extracting."""
    out = subprocess.run([SEVEN_ZIP, "l", "-slt", archive], capture_output=True, text=True)
    if out.returncode != 0:
        return None
    items, cur = [], {}
    for line in out.stdout.splitlines() + [""]:
        if not line.strip():
            if cur.get("Path", "").lower().endswith(".dem") and cur.get("Folder") != "+":
                items.append((cur["Path"], int(cur.get("Size", 0)), (cur.get("CRC") or "").upper() or None))
            cur = {}
        elif " = " in line:
            k, v = line.split(" = ", 1)
            cur[k.strip()] = v.strip()
    return items


archives = sorted(glob.glob(os.path.join(DOWNLOADS, "*.rar")))
if not archives:
    raise SystemExit(f"No .rar files found in {DOWNLOADS}")

moved = skipped = renamed = failed = 0
for archive in archives:
    name = os.path.basename(archive)
    st = os.stat(archive)
    stamp = f"{st.st_size}|{int(st.st_mtime)}"
    if processed.get(name) == stamp:
        continue  # fully handled on an earlier run
    items = list_archive(archive)
    if items is None:
        print(f"FAILED to read {name}")
        failed += 1
        continue
    needed = [(p, s, c) for p, s, c in items if c is None or not have_already(os.path.basename(p), s, c)]
    skipped += len(items) - len(needed)
    if not needed:
        print(f"{name}: all {len(items)} demo(s) already present, nothing extracted")
        processed[name] = stamp
        continue
    with tempfile.TemporaryDirectory() as tmp:
        result = subprocess.run([SEVEN_ZIP, "x", archive, f"-o{tmp}", "-y"] + [p for p, _, _ in needed],
                                capture_output=True, text=True)
        if result.returncode != 0:
            print(f"FAILED to extract from {name}: {result.stderr.strip()[:200]}")
            failed += 1
            continue
        for p, s, c in needed:
            source = os.path.join(tmp, p)
            f = os.path.basename(p)
            if c is None and have_already(f, os.path.getsize(source), crc32_of(source)):
                skipped += 1   # archive had no stored checksum, but the extracted file is a duplicate
                continue
            target = os.path.join(DESTINATION, f)
            if os.path.exists(target):
                stem, ext = os.path.splitext(f)
                target = os.path.join(DESTINATION, f"{stem}__{os.path.splitext(name)[0]}{ext}")
                renamed += 1
                print(f"  name clash: saved {f} as {os.path.basename(target)}")
            shutil.move(source, target)
            moved += 1
    print(f"{name}: extracted {len(needed)} of {len(items)} demo(s)")
    processed[name] = stamp

json.dump(processed, open(PROCESSED_LOG, "w", encoding="utf-8"), indent=1)
json.dump(crc_index, open(CRC_INDEX, "w", encoding="utf-8"), indent=1)
print(f"\nDone. Moved {moved} ({renamed} renamed to avoid a name clash), "
      f"skipped {skipped} already present, {failed} archive(s) failed.")
