"""FrameSync: make the Frame TV's "My Photos" match a folder.

Each run: uploads new or changed pictures from FOLDER, removes from the TV the pictures this
script uploaded whose file is gone, and sets the slideshow to shuffle My Photos. It never
touches Art Store items or pictures added any other way (it only deletes ids it uploaded).

    .venv\\Scripts\\python framesync.py            # sync now
    .venv\\Scripts\\python framesync.py --dry-run  # show what would change, change nothing
    .venv\\Scripts\\python framesync.py --wait     # daily task: retry hourly if the TV is off
    .venv\\Scripts\\python framesync.py --minutes 60  # slideshow interval (default 15)
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from pathlib import Path

import urllib3
from samsungtvws import SamsungTVWS

TV_HOST = "192.168.86.5"          # Frame TV (Right), QE43LS03B (2022)
FOLDER = Path(r"C:\FrameArt")
SLIDESHOW_MINUTES = 15            # default for --minutes
ALLOWED_MINUTES = (3, 15, 60, 720, 1440, 10080)  # all the TV accepts (12h, 1 day, 7 days); else error -7
SHUFFLE = True
EXTS = {".jpg", ".jpeg", ".png"}  # what the Frame accepts
TRIES, RETRY_WAIT_S = 3, 3600

HERE = Path(__file__).resolve().parent
STATE = HERE / "uploaded.json"    # {file name: {"id": TV content id, "stamp": "size-mtime"}}
MY_PHOTOS = "MY-C0002"

log = logging.getLogger("framesync")
urllib3.disable_warnings()  # the TV's local HTTPS cert is self-signed


def plan(files: dict[str, str], state: dict[str, dict], on_tv: set[str]):
    """Return (entries to keep, names to upload, TV ids to delete).
    An entry is kept only if its file is unchanged and the picture is still on the TV."""
    keep = {n: e for n, e in state.items() if files.get(n) == e["stamp"] and e["id"] in on_tv}
    upload = sorted(n for n in files if n not in keep)
    delete = [e["id"] for n, e in state.items() if n not in keep and e["id"] in on_tv]
    return keep, upload, delete


def connect(tries: int):
    for attempt in range(1, tries + 1):
        try:
            art = SamsungTVWS(TV_HOST, port=8002, token_file=str(HERE / "tv-token.txt"),
                              timeout=30, name="FrameSync").art()
            art.get_api_version()  # forces the connection now
            return art
        except Exception as e:
            log.warning("TV not reachable (try %d/%d): %s", attempt, tries, e)
            if attempt < tries:
                time.sleep(RETRY_WAIT_S)
    return None


def save(state: dict) -> None:
    STATE.write_text(json.dumps(state, indent=1), encoding="utf-8")


def set_slideshow(art, minutes: int) -> None:
    # Only when it differs: setting it can switch the TV into Art Mode (seen on a 2022 Frame).
    want = (str(minutes), MY_PHOTOS, "shuffleslideshow" if SHUFFLE else "slideshow")
    cur = art.get_slideshow_status()
    if (cur.get("value"), cur.get("category_id"), cur.get("type")) == want:
        log.info("slideshow already set: My Photos, %s, every %d min", want[2], minutes)
        return
    art.set_slideshow_status(duration=minutes, type=SHUFFLE, category_id=MY_PHOTOS)
    log.info("slideshow set: My Photos, %s, every %d min", want[2], minutes)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true", help="show what would change, change nothing")
    ap.add_argument("--wait", action="store_true", help="retry hourly if the TV is unreachable")
    ap.add_argument("--minutes", type=int, default=SLIDESHOW_MINUTES, choices=ALLOWED_MINUTES,
                    help="slideshow interval (default %(default)s)")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                        handlers=[logging.FileHandler(HERE / "framesync.log", encoding="utf-8")]
                        + ([logging.StreamHandler()] if sys.stderr else []))  # pythonw has no console

    FOLDER.mkdir(parents=True, exist_ok=True)
    pics = [p for p in FOLDER.iterdir() if p.is_file()]
    files = {p.name: f"{p.stat().st_size}-{p.stat().st_mtime_ns}" for p in pics if p.suffix.lower() in EXTS}
    skipped = [p.name for p in pics if p.suffix.lower() not in EXTS]
    if skipped:
        log.info("skipping %d file(s) the Frame can't show (use .jpg/.png): %s", len(skipped), ", ".join(skipped))
    state = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}

    art = connect(TRIES if args.wait else 1)
    if not art:
        return 1
    on_tv = {c["content_id"] for c in art.available(MY_PHOTOS)}
    keep, upload, delete = plan(files, state, on_tv)
    log.info("folder %d, uploaded by FrameSync %d: upload %d, remove %d",
             len(files), len(keep), len(upload), len(delete))
    if args.dry_run:
        for n in upload:
            log.info("  would upload %s", n)
        for i in delete:
            log.info("  would remove %s", i)
        return 0

    # Delete first; if the TV refuses, keep the old state so the next run tries again.
    if delete and not art.delete_list(delete):
        log.error("TV did not confirm removing %s; will retry next run", delete)
        return 1
    save(keep)

    failed = 0
    for n in upload:
        try:
            cid = art.upload(str(FOLDER / n), matte="none", portrait_matte="none")
        except Exception as e:
            failed += 1
            log.error("upload failed for %s: %s", n, e)
            continue
        keep[n] = {"id": cid, "stamp": files[n]}
        save(keep)  # after every upload, so a crash never leaves an id we don't know about
        log.info("uploaded %s -> %s", n, cid)

    if keep:
        set_slideshow(art, args.minutes)
    return 1 if failed else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        log.exception("sync failed")  # lands in framesync.log, which is all a scheduled run leaves
        sys.exit(1)
