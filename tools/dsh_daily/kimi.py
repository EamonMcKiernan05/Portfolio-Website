"""Kimi Code -> model-testing gallery.

The Kimi Code agent (inside the Kimi desktop app) keeps its builds in
`Documents/kimi/workspace/Model Testing/<Workspace>/*.html` and its transcripts in
`%APPDATA%/kimi-desktop/daimon-share/daimon/runtime/kimi-code/home/sessions/wd_<ws>_<hash>/conv-<id>/agents/main/wire.jsonl`.

    python -m dsh_daily.kimi --dry-run          # attribute only, write nothing
    python -m dsh_daily.kimi --only "<rel>"     # one build
    python -m dsh_daily.kimi                    # every unpublished build, then ship

Kimi K3.2 Flash is a model like any other: group = the model name, harness = "Kimi Code",
one section on the gallery with a harness block per harness (Kimi Code, DeepSeek Harness...).

A build is only published once the session that made it has FINISHED: the last record
in its wire.jsonl must be `prompt.completed`.  A session still mid-turn is held.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import pathlib
import re
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from dsh_daily import ingest, publish, record, win  # noqa: E402
from dsh_daily import main as dsh_main  # noqa: E402
from dsh_daily import mmc  # noqa: E402

CACHE = pathlib.Path.home() / ".hermes/profiles/dev/cache/kimi"
SCAN_MAX_AGE_H = 6
HARNESS = "Kimi Code"

# workspace folder -> gallery model name
MODEL_MAP = {
    "Kimi K3.2 Flash": "Kimi K3.2 Flash",
    "Kimi K3.2 Flash - Kimi Code": "Kimi K3.2 Flash",
    "Kimi K3.2 Flash (new)": "Kimi K3.2 Flash",
    "Kimi K3.2 Flash (fixed prompts)": "Kimi K3.2 Flash",
}


def log(msg: str) -> None:
    print(msg, flush=True)


# ---------------------------------------------------------------- scan

def scan(force: bool = False) -> dict:
    CACHE.mkdir(parents=True, exist_ok=True)
    out = CACHE / "scan.json"
    if out.exists() and not force:
        age_h = (time.time() - out.stat().st_mtime) / 3600
        if age_h < SCAN_MAX_AGE_H:
            log(f"scan cache {age_h:.1f} h old")
            return json.loads(out.read_text())
    remote = win.push_script("kimi_scan.py")
    rjson = win.WIN_HOME + r"\AppData\Local\Temp\kimi2.json"
    rlog = win.WIN_HOME + r"\AppData\Local\Temp\kimi2.log"
    for path in (rjson, rlog):
        try:
            win.ssh(f'del "{path}"')
        except Exception:
            pass
    log("scanning the box")
    win.ssh(f"python {remote} {rjson} {rlog}", timeout=2400)
    tail = win.ssh(f'powershell -NoProfile -Command "Get-Content \'{rlog}\' -Tail 3"')
    log("  " + (tail or "").strip().replace("\n", " | "))
    win.pull(rjson.replace(win.WIN_HOME + "\\", "").replace("\\", "/"), out)
    return json.loads(out.read_text())


# ---------------------------------------------------------------- matching

def attribute(build: dict, pool: list[dict]) -> dict | None:
    name = pathlib.Path(build["rel"]).name.lower()
    want = dsh_main._words(pathlib.Path(name).stem) | dsh_main._words(build.get("title") or "")
    ws = build.get("workspace") or ""
    # the Kimi workspace was renamed to "... - Kimi Code"; the sessions still carry the old name
    ws_keys = {ws, ws.removesuffix(" - Kimi Code").strip()} if ws else set()
    best = None
    for s in pool:
        if s.get("workspace") not in ws_keys and s.get("workspace") != build.get("task_ws"):
            continue
        hits = mmc.hit_count(s.get("files") or {}, name)
        overlap = len(want & dsh_main._words(s.get("goal")))
        if not hits and overlap < min(2, len(want)):
            continue
        gap = abs((build.get("mtime_ms") or 0) - (s.get("t_end") or s.get("t_last") or 0))
        score = (-min(hits, 12), -overlap, gap)
        if best is None or score < best[0]:
            best = (score, s)
    return best[1] if best else None


def resolve_goal(build: dict, s: dict, prompts: dict) -> tuple[str | None, str]:
    """The brief: the session's own first prompt, else the known prompt with this build's title."""
    g = (s.get("goal") or "").strip()
    # any substantive first-prompt text is the brief (not only "# …" or "self-contained" ones:
    # the medieval-village brief opens "Create an interactive 3D scene in Three.js: …")
    if len(g) >= 120:
        return g, "session"
    want = mmc._core_title(mmc.clean_title(build.get("title") or ""))
    if not want:
        return None, ""
    for k, text in prompts.items():
        if mmc._core_title(text) == want or mmc._core_title(ingest.title_of(text, "")) == want:
            return text, f"title-match:{k}"
    return None, ""


def prompt_keys() -> dict:
    return json.loads((ingest.DOCS / "model-testing-prompts.json").read_text())["spec_prompts"]


def published() -> dict[str, str]:
    return ingest.existing_slugs(ingest.read_text())


def held() -> set[str]:
    st = json.loads((pathlib.Path.home() / ".hermes/profiles/dev/cache/dsh_daily/state.json").read_text())
    return set(st.get("ignored") or [])


def place_groups(groups: list[str]) -> None:
    """Make sure the model group is in GROUP_ORDER (last is fine — sections sort by newest build)."""
    gen = ingest.GEN
    text = gen.read_text()
    m = re.search(r"GROUP_ORDER\s*=\s*\[(.*?)\]", text, re.S)
    if not m:
        raise RuntimeError("no GROUP_ORDER")
    order = re.findall(r"['\"](.+?)['\"]", m.group(1))
    changed = False
    for g in groups:
        if g not in order:
            order.append(g)
            changed = True
    if changed:
        new = "GROUP_ORDER = [" + ", ".join(repr(g) for g in order) + "]"
        gen.write_text(text[:m.start()] + new + text[m.end():])


# ---------------------------------------------------------------- run

def run(*, dry_run: bool = False, only: list[str] | None = None, no_publish: bool = False,
        update: bool = False) -> int:
    data = scan()
    pubs = published()
    ignore = held()
    prompts = prompt_keys()
    builds = data["builds"]
    log(f"scan: {len(builds)} builds, {len(data['sessions'])} sessions "
        f"({sum(1 for s in data['sessions'] if s.get('finished'))} finished)")

    todo = []
    for b in builds:
        rel = b["rel"]
        if rel in pubs and not update:
            continue
        if only and rel not in only:
            continue
        if dsh_main.is_held(rel, ignore):
            log(f"  held: {rel}")
            continue
        ws = b["workspace"]
        if ws not in MODEL_MAP:
            log(f"  ! unknown workspace {ws!r} for {rel} - add it to MODEL_MAP")
            continue
        todo.append(b)
    log(f"to ingest: {len(todo)}")

    made = []
    shot: set[str] = set()
    for b in todo:
        s = attribute(b, data["sessions"])
        if not s:
            log(f"  ? unattributed: {b['rel']} (title {b['title']!r})")
            continue
        if not s.get("finished"):
            log(f"  ~ {b['rel']} — session {s['session'][:10]} has not finished "
                f"(last record {s.get('last_type')}), holding")
            continue
        goal, src = resolve_goal(b, s, prompts)
        if not goal:
            log(f"  ? no brief for {b['rel']} (title {b['title']!r})")
            continue
        s = dict(s, goal=goal)
        model = MODEL_MAP[b["workspace"]]
        mins = s.get("minutes")
        slug = "-".join(filter(None, [ingest.slugify(model), ingest.slugify(pathlib.Path(b["rel"]).stem)]))
        if not update and slug in set(pubs.values()):
            # the workspace folder was renamed; its files are the builds already on the gallery
            log(f"  = {b['rel']} — slug {slug} is already on the gallery, skipping")
            continue
        log(f"  {b['rel']}: session {s['session'][:12]} {mins} min, {s.get('followups')} follow-ups, "
            f"brief via {src}")
        if dry_run:
            made.append(dict(rel=b["rel"], slug=slug, session=s["session"], minutes=mins,
                             first_pass=s.get("first_pass"), steps=s.get("steps"),
                             tools=s.get("tools")))
            continue
        if b["rel"].lower().endswith(".mp4"):
            # a final render: 1080p only, re-encoded to the <100 MB web copy, thumb from a frame
            orig = CACHE / "videos" / b["rel"].replace("/", "__")
            if not orig.exists() or orig.stat().st_size != b["bytes"]:
                win.pull(b.get("src") or "Documents/kimi/workspace/Model Testing/"
                         + b["rel"].replace("\\", "/"), orig)
            w, h, dur = dsh_main.probe_video(orig)
            if (w, h) != (1920, 1080):
                log(f"  ! {b['rel']} is {w}x{h}, not a 1920x1080 render — left alone")
                continue
            web = CACHE / "videos" / "web" / b["rel"].replace("/", "__")
            dsh_main.encode_web(orig, web)
            rec = ingest.ingest(dict(rel=b["rel"], bytes=web.stat().st_size,
                                     mtime=dt.datetime.fromtimestamp(b["mtime_ms"] / 1000).isoformat(),
                                     local=str(web)), s, slug=slug, group=model, harness=HARNESS,
                                replace=(b["rel"] in pubs))
            size = dsh_main.video_thumb(web, rec["slug"], dur)
            log(f"  render {rec['slug']}: {w}x{h}, {dur:.1f} s, web {rec['kb']} KB, still {size // 1024} KB")
            try:
                orig.unlink()
            except OSError:
                pass
            text = json.load(open(ingest.DOCS / "model-testing-prompts.json"))["spec_prompts"][rec["prompt"]]
            ingest.mirror(rec, text)
            made.append(rec)
            continue

        local = CACHE / "builds" / b["rel"].replace("/", "__")
        win.pull(b.get("src") or "Documents/kimi/workspace/Model Testing/"
                 + b["rel"].replace("\\", "/"), local)
        b = dict(b, local=str(local), mtime=dt.datetime.fromtimestamp(b["mtime_ms"] / 1000).isoformat())
        # a --update refresh only re-shoots the still when the html bytes actually changed
        dst = ingest.DEMOS / b["rel"].replace("\\", "/")
        changed = (not dst.exists()) or (hashlib.sha256(dst.read_bytes()).digest()
                                         != hashlib.sha256(pathlib.Path(local).read_bytes()).digest())
        # no title arg: ingest derives it from the brief, the way the dsh lane does
        rec = ingest.ingest(b, s, slug=slug, group=model, harness=HARNESS, replace=(b["rel"] in pubs))
        made.append(rec)
        if changed or not (ingest.ROOT / "demos/thumbs/model-testing" / (rec["slug"] + ".jpg")).exists():
            shot.add(rec["slug"])
        text = json.load(open(ingest.DOCS / "model-testing-prompts.json"))["spec_prompts"][rec["prompt"]]
        ingest.mirror(rec, text)

    if dry_run:
        print(json.dumps(made, indent=1))
        return 0
    if not made:
        log("nothing new")
        return 0

    pairs = [(r["slug"], r["rel"]) for r in made if r["slug"] in shot]
    log(f"stills for {len(pairs)}")
    for r in record.still_builds(pairs):
        log(f"  {r}")

    place_groups([r["group"] for r in made])
    log(ingest.rebuild())
    if not no_publish:
        msg = (("Gallery: refresh Kimi Code builds - " if update else "Gallery: add Kimi Code builds - ")
               + ", ".join(r["slug"] for r in made[:6])
               + (" ..." if len(made) > 6 else ""))
        log(json.dumps(publish.ship(msg), indent=1))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--only", action="append", default=[])
    ap.add_argument("--no-publish", action="store_true")
    ap.add_argument("--rescan", action="store_true")
    ap.add_argument("--update", action="store_true",
                    help="refresh already-published builds from the latest files and session logs")
    a = ap.parse_args()
    if a.rescan:
        scan(force=True)
    return run(dry_run=a.dry_run, only=a.only, no_publish=a.no_publish, update=a.update)


if __name__ == "__main__":
    raise SystemExit(main())
