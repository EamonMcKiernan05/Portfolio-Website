#!/usr/bin/env python3
"""Daily: find new dsh builds, publish them to the gallery, record a clip each.

    python3 tools/dsh_daily/main.py                 # the real run (used by cron)
    python3 tools/dsh_daily/main.py --dry-run       # discover + parse, touch nothing
    python3 tools/dsh_daily/main.py --no-video --no-publish --only "Hy4 Flash/TWO_SHORES.html"

State (last watermark, published rels, cached session files) lives under the profile
cache so it never enters either repo.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import re
import shutil
import socket
import subprocess
import unicodedata
import sys
import threading
import functools
import http.server

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from dsh_daily import ingest, publish, record, sessions, win  # noqa: E402

STATE_DIR = pathlib.Path.home() / ".hermes/profiles/dev/cache/dsh_daily"
STATE_FILE = STATE_DIR / "state.json"
SESS_CACHE = STATE_DIR / "sessions"
MIN_BYTES = 40_000
SCAFFOLD = re.compile(r"(^|/)(template|shell|.*_head|.*_tail|_.*|build/.*|.*_shell|.*template.*|.*\.min|audio-test/.*|probe/.*|tests?/.*)\.html$", re.I)
LOOKBACK = dt.timedelta(days=3)
MIN_VIDEO_BYTES = 8_000_000
VIDEO_CRF = "23"


def log(msg: str) -> None:
    print(msg, flush=True)


def load_state() -> dict:
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text())
    return {"watermark": None, "published": {}, "runs": []}


def save_state(state: dict) -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, indent=1))


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    """The capture browser hangs up mid-request; that is not an error worth printing."""

    def handle_one_request(self):
        try:
            super().handle_one_request()
        except (ConnectionResetError, BrokenPipeError):
            self.close_connection = True

    def log_message(self, *args):
        pass


RECORD_PORT = 8098
VIDEO_CAP = 95 * 1024 * 1024      # GitHub refuses any single file over 100 MB


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def serve_repo(port: int = 8099):
    """Serve the site repo on all interfaces so the Windows browser can load it."""
    handler = functools.partial(_QuietHandler,
                                directory=str(pathlib.Path.home() / "portfolio-website"))
    srv = http.server.ThreadingHTTPServer(("0.0.0.0", port), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def candidate_builds(inv: dict, published: dict[str, str]) -> list[dict]:
    out = []
    # the box keeps scratch copies in a subfolder beside the real file (build-<x>/, pagoda/,
    # acorn-harbour/, parthenon-acropolis/, ...-src/); publishing one gives the same build a second
    # page, so drop a nested file when the workspace root already holds a file of the same size
    # (same content — the build copies are byte copies) or the folder is a source working dir.
    root_sizes: dict[str, set[int]] = {}
    for b in inv["builds"]:
        parts = b["rel"].replace("\\", "/").split("/")
        if len(parts) == 2:
            root_sizes.setdefault(parts[0], set()).add(b["bytes"])
    for b in inv["builds"]:
        rel = b["rel"].replace("\\", "/")
        if rel in published:
            continue
        parts = rel.split("/")
        # hidden dirs (.kasbah-build/dynamic-tmp/) and underscore dirs (_build/) inside a workspace
        # hold the harness's or the model's own scratch copies — instrumented-*.html (80 found on
        # 19 Dec), three-test-r149/r158.html (2 published on 20 Dec) — never builds.
        if any(q.startswith((".", "_")) for q in parts[:-1]) or parts[-1].startswith("."):
            continue
        if len(parts) > 2:
            if any(p.lower().endswith(("-src", "_src")) for p in parts[1:-1]):
                continue
            if b["bytes"] in root_sizes.get(parts[0], ()):
                continue
        if not b.get("doctype") or b["bytes"] < MIN_BYTES:
            continue
        if SCAFFOLD.match(rel):
            continue
        # source fragments the harness leaves beside a build: _scene.html, great-wall-src.html,
        # parthenon_head.html, 074-shell.html. They carry the real build's <title> and got published
        # as duplicate cards (7 Dec), so skip the shapes rather than trusting the title.
        stem = parts[-1].rsplit(".", 1)[0].lower()
        if stem.startswith("_") or stem.endswith(("-src", "_src", "-shell", "_shell", "-head", "_head")):
            continue
        out.append(b)
    return out


def video_candidates(inv: dict, published: dict[str, str]) -> list[dict]:
    """Final renders: one <name>.mp4 at a workspace root. The -renders/ trees hold byte copies,
    previews and test encodes, so only the root file counts — the same shape as the html candidates."""
    out = []
    for v in inv.get("videos") or []:
        rel = v["rel"].replace("\\", "/")
        parts = rel.split("/")
        if len(parts) != 2:
            continue
        stem = parts[1].rsplit(".", 1)[0].lower()
        if (stem.startswith("_") or "preview" in stem or "animatic" in stem
                or stem.endswith(("-test", "_test")) or "smoke" in stem):
            continue
        if v["bytes"] < MIN_VIDEO_BYTES or rel in published:
            continue
        out.append(v)
    return out


def probe_video(path: pathlib.Path) -> tuple[int, int, float]:
    p = subprocess.run([record.FFPROBE, "-v", "error", "-select_streams", "v:0",
                        "-show_entries", "stream=width,height",
                        "-show_entries", "format=duration", "-of", "json", str(path)],
                       capture_output=True, text=True, timeout=120)
    if p.returncode != 0:
        raise RuntimeError(f"ffprobe failed: {p.stderr[-200:]}")
    j = json.loads(p.stdout or "{}")
    st = (j.get("streams") or [{}])[0]
    return (int(st.get("width") or 0), int(st.get("height") or 0),
            float((j.get("format") or {}).get("duration") or 0))


def encode_web(src: pathlib.Path, dst: pathlib.Path) -> None:
    """Re-encode the final render for the site: 1080p H.264 + AAC, moov first, under the git cap.

    The originals are 50-210 MB and GitHub refuses a file over 100 MB, so every render is encoded
    again (CRF 23, then 27 if a long one still lands over the cap); resolution and frame rate are
    the render's own.
    """
    dst.parent.mkdir(parents=True, exist_ok=True)
    for crf in (VIDEO_CRF, "27"):
        p = subprocess.run([record.FFMPEG, "-y", "-loglevel", "error", "-i", str(src),
                            "-c:v", "libx264", "-preset", "medium", "-crf", crf, "-pix_fmt", "yuv420p",
                            "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(dst)],
                           capture_output=True, text=True, timeout=5400)
        if p.returncode != 0:
            raise RuntimeError(f"ffmpeg failed: {p.stderr[-300:]}")
        if dst.stat().st_size <= VIDEO_CAP:
            return
    raise RuntimeError(f"web encode is still over the 100 MB repo cap ({dst.stat().st_size} B)")


def video_thumb(mp4: pathlib.Path, slug: str, seconds: float) -> int:
    """One 1920x1080 still for the card: walk twelve points of the film and keep the busiest
    frame by edge density. Luminance stddev picked a plain doorway wall for the cloth market
    (16 Dec); edge density picked the street.""" 
    import io
    from PIL import Image, ImageFilter, ImageStat
    tmp = STATE_DIR / "incoming" / "video_frames" / f"{slug}.jpg"
    tmp.parent.mkdir(parents=True, exist_ok=True)
    best = None
    for k in range(1, 13):
        t = max(0.5, seconds * k / 12 * 0.96)
        p = subprocess.run([record.FFMPEG, "-y", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", str(mp4),
                            "-frames:v", "1", "-q:v", "2", str(tmp)],
                           capture_output=True, text=True, timeout=120)
        if p.returncode != 0 or not tmp.exists():
            continue
        data = tmp.read_bytes()
        small = Image.open(io.BytesIO(data)).convert("L").resize((480, 270))
        score = ImageStat.Stat(small.filter(ImageFilter.FIND_EDGES)).mean[0]
        if best is None or score > best[1]:
            best = (data, score)
    if best is None:
        raise RuntimeError("no frame could be read from the render")
    record.THUMBS.mkdir(parents=True, exist_ok=True)
    (record.THUMBS / f"{slug}.jpg").write_bytes(best[0])
    return len(best[0])


def ingest_video(c: dict, s: dict) -> dict:
    """Pull one final render, check it is 1080p, make the web copy + its still, write the record."""
    rel = c["rel"].replace("\\", "/")
    orig = STATE_DIR / "incoming" / rel
    if not orig.exists() or orig.stat().st_size != c["bytes"]:
        win.pull("Desktop/Model Testing/" + rel, orig)
    w, h, dur = probe_video(orig)
    if (w, h) != (1920, 1080):
        raise RuntimeError(f"not a 1080p render ({w}x{h}) — left alone")
    web = STATE_DIR / "incoming" / "web" / rel
    encode_web(orig, web)
    rec = ingest.ingest(dict(rel=rel, bytes=web.stat().st_size, mtime=c["mtime"], local=web), s)
    size = video_thumb(web, rec["slug"], dur)
    log(f"   still {size // 1024} KB, {w}x{h}, {dur:.1f} s")
    try:
        orig.unlink()          # the 50-210 MB source is not kept; the web copy is what ships
    except OSError:
        pass
    return rec


def fetch_sessions(inv: dict) -> dict[str, str]:
    """Pull changed sessions; return uuid -> workspace folder name."""
    SESS_CACHE.mkdir(parents=True, exist_ok=True)
    index_path = SESS_CACHE / "index.json"
    index = json.loads(index_path.read_text()) if index_path.exists() else {}
    # remember each session's box mtime: a pull that lands while the box is still writing the log
    # leaves a stub of five setup events, and "file exists" alone would cache that stub for ever
    pulled_path = SESS_CACHE / "pulled.json"
    pulled = json.loads(pulled_path.read_text()) if pulled_path.exists() else {}
    paths = {}
    for s in inv["sessions"]:
        index[s["uuid"]] = win.decode_workspace(s["ws"])
        dest = SESS_CACHE / f"{s['uuid']}.zstd"
        stale = pulled.get(s["uuid"]) != s.get("mtime")
        if stale or not dest.exists():
            try:
                win.pull(".dsh/sessions/" + s["rel"].replace("\\", "/"), dest)
                pulled[s["uuid"]] = s.get("mtime")
            except Exception as exc:
                log(f"  ! could not pull session {s['uuid']}: {exc}")
                continue
        paths[s["uuid"]] = index.get(s["uuid"], "")
    index_path.write_text(json.dumps(index, indent=1))
    pulled_path.write_text(json.dumps(pulled, indent=1))
    return paths


def parsed_pool(new_paths: dict[str, str]) -> list[dict]:
    """Sessions fetched today plus any cached in the last few days."""
    seen = {}
    cutoff = (dt.datetime.now() - dt.timedelta(days=7)).timestamp()
    for p in sorted(SESS_CACHE.glob("*.zstd")):
        if p.stat().st_mtime < cutoff and p not in new_paths:
            continue
        if p.stem in seen:
            continue
        try:
            s = sessions.parse(p)
        except Exception as exc:
            log(f"  ! session {p.stem} unreadable: {exc}")
            continue
        if s:
            s["workspace"] = new_paths.get(p.stem) or WORKSPACE_INDEX.get(p.stem)
            seen[p.stem] = s
    return list(seen.values())


def workspace_folder(rel: str) -> str:
    return rel.replace("\\", "/").split("/")[0]


def spec_key_for_html(path: pathlib.Path) -> str | None:
    """Name the one known prompt whose title equals this build's <title>, else None."""
    head = path.read_text(errors="replace")[:6000]
    m = re.search(r"<title>([^<]*)</title>", head, re.S)
    if not m:
        return None
    def core(text: str) -> str:
        """'THE FLOATING CLASSROOM — a lake village school' -> 'the floating classroom'"""
        head = re.split(r"\s+[\u2014\u2013]\s+", text, maxsplit=1)[0]
        head = re.sub(r"^\s*\d+\s*[\u2014\u2013-]+\s*", "", head)
        return ingest.norm(head).strip().lower()

    want = core(m.group(1))
    prs = json.load(open(ingest.DOCS / "model-testing-prompts.json"))["spec_prompts"]
    hits = [k for k, txt in prs.items() if core(ingest.title_of(txt, "")) == want]
    return hits[0] if len(hits) == 1 else None


def _fname(key: str) -> str:
    """A session's file key can carry build-log noise ("n-a--- 825006 x.html") or a full path,
    so compare on the last path-ish token, never on the raw key."""
    k = key.strip().strip("'\"").replace("\\", "/")
    last = re.split(r"[\s|>]+", k)[-1] if (" " in k or "|" in k) else k
    return pathlib.Path(last).name.lower()


_STOP = {"the", "a", "and", "of", "in", "on", "at", "for", "to", "with", "one", "self",
         "contained", "html", "file", "create", "build", "complete", "new", "make", "its"}


def _words(text: str | None) -> set[str]:
    # strip accents before matching: a build filed as "The Adelie Highway.html" carries a title of
    # "The Adélie Highway", and the two spellings must count as the same word or attribution fails
    plain = "".join(c for c in unicodedata.normalize("NFKD", text or "") if not unicodedata.combining(c))
    text = re.sub(r"[^a-z0-9 ]+", " ", plain.lower().replace("_", " ").replace("-", " "))
    return {w for w in text.split() if len(w) > 2 and w not in _STOP and not w.isdigit()}


def attribute(build: dict, pool: list[dict]) -> dict | None:
    """The session that produced this build.

    A dsh session stores its own workspace, provider, model, goal text and timings, so the build's
    workspace folder decides the model and the session's own goal decides which run it was. A write
    to the file name is corroboration, never the gate: several models log writes to "sky-temple.html".
    """
    rel = build["rel"].replace("\\", "/")
    name = pathlib.Path(rel).name.lower()
    workspace = rel.split("/")[0]
    want = _words(pathlib.Path(name).stem) | _words(build.get("title") or "")
    build_ms = 0.0
    if build.get("mtime"):
        build_ms = dt.datetime.fromisoformat(build["mtime"]).timestamp() * 1000
    best = None
    for s in pool:
        if s.get("workspace") != workspace:
            continue
        overlap = len(want & _words(s.get("goal")))
        hits = sum(v for k, v in s["files"].items() if _fname(k) == name)
        # a session that logged a write to this file only needs the goal to not contradict it;
        # a goal-only match must share at least two meaningful words, or the whole name when the
        # name is a single word — otherwise "create one complete, self-contained html" wins
        if not hits and overlap < min(2, len(want)):
            continue
        # a session normally ends a few minutes after its last file write, so compare the two
        # times symmetrically — penalising "ended after the file" picked the wrong pagoda run
        gap = abs(build_ms - (s.get("t_end") or 0)) if build_ms else 0.0
        score = (-overlap, gap, -hits)   # timing beats write counts: greps inflate those
        if best is None or score < best[0]:
            best = (score, s)
    return best[1] if best else None


def is_held(rel: str, ignored: set[str]) -> bool:
    """True when a build is on the ignore list. `Workspace/*` holds every build in that workspace,
    including ones that do not exist yet — an early-access model must stay out of the gallery."""
    rel = rel.replace("\\", "/").lower()
    for i in (x.replace("\\", "/").lower() for x in ignored):
        if rel == i:
            return True
        if i.endswith("/*") and rel.startswith(i[:-1]):
            return True
        if i.endswith("/") and rel.startswith(i):
            return True
    # owner embargo (24 Dec 2026): nothing from an Hy4 Flash / Hy4.1 Flash workspace, in ANY harness
    if rel.split("/", 1)[0].startswith("hy4"):
        return True
    return False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--since")
    ap.add_argument("--only", action="append", default=[])
    ap.add_argument("--no-video", action="store_true",
                    help="accepted and ignored: stills are the only output (no clips since 28 Nov)")
    ap.add_argument("--no-publish", action="store_true")
    ap.add_argument("--update", action="store_true",
                    help="refresh already-published builds from the latest files and session logs")
    args = ap.parse_args()

    state = load_state()
    since = args.since
    if not since:
        base = state.get("watermark")
        since = ((dt.datetime.fromisoformat(base) - LOOKBACK) if base
                 else dt.datetime.now() - LOOKBACK).strftime("%Y-%m-%dT%H:%M:%S")
    log(f"== dsh daily {dt.datetime.now():%Y-%m-%d %H:%M} — scanning since {since}"
        f"{' (dry run)' if args.dry_run else ''}")

    inv = win.inventory(since)
    log(f"   box: {len(inv['builds'])} build files, {len(inv['sessions'])} changed sessions")

    gen_text = ingest.read_text()
    published = ingest.existing_slugs(gen_text)
    cands = candidate_builds(inv, {} if args.update else published)
    ignored = {r.replace("\\", "/") for r in (state.get("ignored") or [])}
    if ignored:
        held = [c for c in cands if is_held(c["rel"], ignored)]
        cands = [c for c in cands if not is_held(c["rel"], ignored)]
        for c in held:
            log(f"   - {c['rel']} — held by the ignore list, not published")
    if args.only:
        want = {o.replace("\\", "/") for o in args.only}
        cands = [c for c in cands if c["rel"].replace("\\", "/") in want]
    log(f"   unpublished builds: {len(cands)}")
    for c in cands:
        log(f"     {c['bytes']:>9} B  {c['mtime']}  {c['rel']}")

    vcands = video_candidates(inv, published)
    if ignored:
        vhold = [c for c in vcands if is_held(c["rel"], ignored)]
        vcands = [c for c in vcands if not is_held(c["rel"], ignored)]
        for c in vhold:
            log(f"   - {c['rel']} — held by the ignore list, not published")
    if args.only:
        want = {o.replace("\\", "/") for o in args.only}
        vcands = [c for c in vcands if c["rel"].replace("\\", "/") in want]
    log(f"   unpublished final renders: {len(vcands)}")
    for c in vcands:
        log(f"     {c['bytes']:>9} B  {c['mtime']}  {c['rel']}")

    new_paths = fetch_sessions(inv)
    globals()["WORKSPACE_INDEX"] = json.loads((SESS_CACHE / "index.json").read_text())
    pool = parsed_pool(new_paths)
    log(f"   sessions parsed: {len(pool)}")

    # sessions that never logged a model/selection inherit their workspace's default
    # only fill a missing model/selection when the whole workspace agrees on one pair
    seen_ws: dict[str, set] = {}
    for s in pool:
        if s.get("provider") and s.get("workspace"):
            seen_ws.setdefault(s["workspace"], set()).add((s["provider"], s.get("model")))
    unanimous = {ws: next(iter(v)) for ws, v in seen_ws.items() if len(v) == 1}
    for s in pool:
        if not s.get("provider") and s.get("workspace") in unanimous:
            s["provider"], s["model"] = unanimous[s["workspace"]]
            s["inferred"] = True

    todo = []
    for c in cands:
        s = attribute(c, pool)
        if not s:
            # no session names this file: publish it only if its own title matches a known spec,
            # so the prompt on the page is the real one and the missing stats stay unrecorded
            rel = c["rel"].replace("\\", "/")
            local = STATE_DIR / "incoming" / rel
            try:
                win.pull("Desktop/Model Testing/" + rel, local)
                key = spec_key_for_html(local)
            except Exception as exc:
                log(f"   ? {c['rel']} — could not read it: {exc}")
                continue
            if not key:
                log(f"   ? {c['rel']} — no session names this file and its title matches no known "
                    f"spec, leaving it alone")
                continue
            c["local"] = local
            todo.append((c, {"unattributed": True, "prompt_key": key}))
            log(f"   + {c['rel']} — no session; prompt '{key}', stats left unrecorded")
            continue
        if not s.get("t_end"):
            # the session has not logged a turn/end: it is still mid-turn, so the build can
            # still change.  Not published (checked again next run) — owner rule, 22 Dec 2026.
            log(f"   ~ {c['rel']} — session {s['session'][:8]} is still running, holding")
            continue
        todo.append((c, s))
        log(f"   + {c['rel']} <- {s['session'][:8]} "
            f"({s.get('model') or 'model?'}, {s.get('first_pass')} min first pass)")

    vtodo = []
    for c in vcands:
        s = attribute(c, pool)
        if not s:
            log(f"   ? {c['rel']} — no session names this render, leaving it alone")
            continue
        vtodo.append((c, s))
        log(f"   + {c['rel']} <- {s['session'][:8]} "
            f"({s.get('model') or 'model?'}, {s.get('first_pass')} min first pass)")

    if args.dry_run or not (todo or vtodo):
        if args.dry_run:
            log("   dry run: stopping before ingest")
        else:
            log("   nothing to ingest")
            state["watermark"] = dt.datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
            run = {"at": dt.datetime.now().isoformat(timespec="seconds"),
                   "ingested": [], "videos": [], "publish": None,
                   "skipped": [c["rel"] for c in list(cands) + list(vcands)]}
            state["runs"] = (state.get("runs") or [])[-20:] + [run]
            save_state(state)
        return 0

    # local copies of the html files
    work = STATE_DIR / "incoming"
    recs = []
    for c, s in todo:
        rel = c["rel"].replace("\\", "/")
        local = work / rel
        if not c.get("local"):
            win.pull("Desktop/Model Testing/" + rel, local)
        c["local"] = local
        if s.get("unattributed"):
            prs = json.load(open(ingest.DOCS / "model-testing-prompts.json"))["spec_prompts"]
            rec = ingest.ingest_unattributed(c, s["prompt_key"], prs[s["prompt_key"]])
        else:
            rec = ingest.ingest(c, s, replace=args.update)
        recs.append(rec)
        log(f"   ingested {rec['slug']} ({rec['kb']} KB, prompt '{rec['prompt']}')")

    log("   " + ingest.rebuild())
    prs = json.load(open(ingest.DOCS / "model-testing-prompts.json"))["spec_prompts"]
    for rec in recs:
        ingest.mirror(rec, prs[rec["prompt"]])

    # final renders (mp4): 1080p film -> web copy, still, record and its page
    vrecs = []
    for c, s in vtodo:
        try:
            rec = ingest_video(c, s)
        except Exception as exc:
            log(f"   ! {c['rel']} — {exc}")
            continue
        vrecs.append(rec)
        log(f"   ingested render {rec['slug']} ({rec['kb']} KB web copy, prompt '{rec['prompt']}')")
    if vrecs:
        log("   " + ingest.rebuild())
        prs = json.load(open(ingest.DOCS / "model-testing-prompts.json"))["spec_prompts"]
        for rec in vrecs:
            ingest.mirror(rec, prs[rec["prompt"]])

    # owner (28 Nov 2026, reaffirmed 5 Dec): the pipeline records no clips at all. Every build gets
    # one 1920x1080 still, and nothing is pushed to the Windows box's video folder.
    videos = []
    if recs:
        serve_port = RECORD_PORT
        srv = serve_repo(serve_port)
        try:
            videos = record.still_builds([(r["slug"], r["rel"]) for r in recs], serve_port=serve_port)
        finally:
            srv.shutdown()
        ingest.rebuild()

    result = {"ingested": [r["slug"] for r in recs], "renders": [r["slug"] for r in vrecs],
              "videos": videos, "publish": None}
    if not args.no_publish:
        names = [r["slug"] for r in list(recs) + list(vrecs)]
        msg = ("Gallery: " + ", ".join(names) if names
               else "dsh daily pipeline: update") + " (daily dsh run)"
        result["publish"] = publish.ship(msg)
        result["live"] = publish.live_check()
        log(f"   live: {result['live']}")

    state["watermark"] = dt.datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    for r in list(recs) + list(vrecs):
        state["published"][r["rel"]] = r["slug"]
    state["runs"] = (state.get("runs") or [])[-20:] + [{
        "at": dt.datetime.now().isoformat(timespec="seconds"),
        "ingested": result["ingested"],
        "renders": [{"slug": r["slug"], "kb": r["kb"]} for r in vrecs],
        "videos": [{k: v.get(k) for k in ("slug", "seconds", "bytes", "cinematic", "motion", "desktop", "error")}
                   for v in videos],
        "publish": result["publish"],
    }]
    save_state(state)

    print("RESULT " + json.dumps(result, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
