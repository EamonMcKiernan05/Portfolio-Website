"""MiniMax Code -> model-testing gallery.

The MiniMax Code CLI keeps its builds in `Documents/MiniMax Code/Model Testing/<Workspace>/*.html`
and its transcripts in `~/.minimax/v2/sessions/<yyyy>/<mm>/<dd>/<time>-session_*/`.

    python -m dsh_daily.mmc --dry-run          # attribute only, write nothing
    python -m dsh_daily.mmc --only "<rel>"     # one build
    python -m dsh_daily.mmc                   # every unpublished build, then ship

Scan output is cached for SCAN_MAX_AGE_H hours: the box reads ~780 MB of JSON lines to build it.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import re
import subprocess
import sys
import time
import unicodedata

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from dsh_daily import ingest, publish, record, win  # noqa: E402
from dsh_daily import main as dsh_main  # noqa: E402

CACHE = pathlib.Path.home() / ".hermes/profiles/dev/cache/mmc"
SCAN_MAX_AGE_H = 6
HARNESS = "MiniMax Code"

# harness meta-turns that name the goal instead of being the brief
META_GOAL = re.compile(r"verifying a Goal|not working on it|Continue working toward", re.I)

# workspace folder -> gallery model name
MODEL_MAP = {
    "Muse 1.1": "Muse Ember 1.1",
    "Qwen4 35B A3B": "Qwen 4 35B A3B",
    "DeepSeek V4.1 Flash 1017": "DeepSeek V4.1 Flash 1017",
    "DeepSeek V4.1 Flash 1214": "DeepSeek V4.1 Flash 1214",
    "MiniMax M4": "MiniMax M4",
    "Astra 6.3": "Astra 6.3",
    "GLM-5.4": "GLM-5.4",
}

# which session model id belongs to which workspace: a build sitting in the Astra folder must not
# borrow a Qwen session that happened to end closer to its mtime
MODEL_HINT = {
    "Muse 1.1": "muse",
    "Qwen4 35B A3B": "qwen4-35b",
    "DeepSeek V4.1 Flash 1017": "deepseek",
    "DeepSeek V4.1 Flash 1214": "deepseek",
    "MiniMax M4": "minimax-m4",
    "Astra 6.3": "astra",
    "GLM-5.4": "glm-5.4",
}

# where each new harness section sits: directly after the model it belongs to
BASE_GROUP = {v: v for v in MODEL_MAP.values()}

# session headers carry provider ids, not names: 'openai-codex', 'custom_provider:alibaba-token-plan'
PROVIDER_FIX = {
    "custom_provider:openrouter": "OpenRouter",
    "custom_provider:minimax": "MiniMax",
    "custom_provider:alibaba-token-plan": "Alibaba token plan",
    "custom_provider:deepseek": "DeepSeek API",
    "custom_provider:provider-228ad6": "GLM Coding Plan",
    "openai-codex": "OpenAI Codex",
    "minimax": "MiniMax",
}


def provider_label(raw: str | None) -> str:
    raw = (raw or "").strip()
    if raw in PROVIDER_FIX:
        return PROVIDER_FIX[raw]
    if raw.startswith("custom_provider:"):
        return raw.split(":", 1)[1].replace("-", " ").title()
    return raw or "Not recorded"


def log(msg: str) -> None:
    print(msg, flush=True)


# ---------------------------------------------------------------- scan

def scan(force: bool = False) -> dict:
    """Run the scan on the box in the foreground of one ssh call (long timeout).

    A detached CIM launch returned before the script started and the poller then read the
    previous run's log, so the run looked alive while nothing was running.
    """
    CACHE.mkdir(parents=True, exist_ok=True)
    out = CACHE / "scan.json"
    if out.exists() and not force:
        age_h = (time.time() - out.stat().st_mtime) / 3600
        if age_h < SCAN_MAX_AGE_H:
            log(f"scan cache {age_h:.1f} h old")
            return json.loads(out.read_text())
    remote = win.push_script("mmc_scan.py")
    rjson = win.WIN_HOME + r"\AppData\Local\Temp\mmc2.json"
    rlog = win.WIN_HOME + r"\AppData\Local\Temp\mmc2.log"
    for path in (rjson, rlog):
        try:
            win.ssh(f'del "{path}"')
        except Exception:
            pass
    log("scanning the box (this reads ~800 MB of session logs, 5-15 min)")
    win.ssh(f"python {remote} {rjson} {rlog}", timeout=2400)
    tail = win.ssh(f'powershell -NoProfile -Command "Get-Content \'{rlog}\' -Tail 3"')
    log("  " + (tail or "").strip().replace("\n", " | "))
    win.pull(rjson.replace(win.WIN_HOME + "\\", "").replace("\\", "/"), out)
    return json.loads(out.read_text())


# ---------------------------------------------------------------- matching

_STOP = dsh_main._STOP


def words(text: str | None) -> set[str]:
    return dsh_main._words(text)


def hit_count(files: dict, name: str) -> int:
    """How often a session's log names this build file.

    Substring, not equality: the dsh helper splits a key on whitespace, which turns
    "Blacksmith Shop.html" into "Shop.html" and loses every build whose name has a space.
    """
    low = name.lower()
    return sum(v for k, v in (files or {}).items() if low in k.lower())


def attribute(build: dict, pool: list[dict]) -> dict | None:
    name = pathlib.Path(build["rel"]).name.lower()
    want = words(pathlib.Path(name).stem) | words(build.get("title") or "")
    build_ms = build.get("mtime_ms") or 0
    hint = MODEL_HINT.get(build.get("workspace") or "", "")
    best = None
    for s in pool:
        if hint and hint not in (s.get("model") or "").lower():
            continue
        overlap = len(want & words(s.get("goal")))
        hits = hit_count(s.get("files") or {}, name)
        if not hits and overlap < min(2, len(want)):
            continue
        gap = abs(build_ms - (s.get("t_end") or 0)) if build_ms else 0.0
        score = (-min(hits, 12), -overlap, gap)
        if best is None or score < best[0]:
            best = (score, s)
    return best[1] if best else None


def clean_title(title: str) -> str:
    import html as _html
    t = _html.unescape(title or "").strip()
    t = re.sub(r"^\s*\d+\s*[\u2014-]+\s*", "", t)      # "069 &mdash; The Lavender Skep Yard"
    return t.strip()


def _core_title(text: str) -> str:
    """'# Blacksmith Shop' / 'THE BLACKSMITH SHOP — a forge at dusk' -> 'blacksmith shop'."""
    import html as _html
    first = (_html.unescape(text or "").strip().splitlines() or [""])[0]
    first = first.lstrip("#").strip()
    base = re.split(r"\s+[\u2014\u2013]\s+", first, maxsplit=1)[0]
    base = re.sub(r"^\s*\d+\s*[\u2014\u2013-]+\s*", "", base)
    base = ingest.norm(base).strip().lower()
    return re.sub(r"^(the|a|an)\s+", "", base)


def resolve_goal(build: dict, s: dict, prompts: dict) -> tuple[str | None, str]:
    """The verbatim brief. Goal-mode sessions sometimes start on a system reminder, and the
    objective never reaches messages.jsonl; fall back to the one known brief whose title is
    this build's own <title>."""
    g = (s.get("goal") or "").strip()
    # a goal-check or host-verification turn is not a brief: it minted
    # 'caldera-city-minimax-m4-minimax-code' once and put that text on a card
    if g and not META_GOAL.search(g) and not g.startswith("<system-reminder>") \
            and "Continue working toward the active thread goal" not in g:
        return g, "session"
    want = _core_title(clean_title(build.get("title") or ""))
    if not want:
        return None, ""
    for k, text in prompts.items():
        if _core_title(text) == want or _core_title(ingest.title_of(text, "")) == want:
            return text, f"title-match:{k}"
    return None, ""


def prompt_keys() -> dict:
    return json.loads((ingest.DOCS / "model-testing-prompts.json").read_text())["spec_prompts"]


def published() -> dict[str, str]:
    text = (ingest.ROOT / "tools/build_model_gallery.py").read_text()
    return ingest.existing_slugs(text)


def held() -> set[str]:
    st = json.loads((pathlib.Path.home() / ".hermes/profiles/dev/cache/dsh_daily/state.json").read_text())
    return set(st.get("ignored") or [])


# ---------------------------------------------------------------- run

def run(*, dry_run: bool = False, only: list[str] | None = None, no_publish: bool = False) -> int:
    data = scan()
    pubs = published()
    ignore = held()
    prompts = prompt_keys()
    builds = data["builds"]
    log(f"scan: {len(builds)} builds, {len(data['sessions'])} sessions")

    todo = []
    for b in builds:
        rel = b["rel"]
        if rel in pubs:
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
    for b in todo:
        s = attribute(b, data["sessions"])
        if not s:
            log(f"  ? unattributed: {b['rel']} (title {b['title']!r})")
            continue
        goal, src = resolve_goal(b, s, prompts)
        if not goal:
            log(f"  ? no brief for {b['rel']} (title {b['title']!r})")
            continue
        s = dict(s, goal=goal)
        group = f"{MODEL_MAP[b['workspace']]} — {HARNESS}"
        prov = provider_label(s.get("provider"))
        s = dict(s, provider=prov)
        slug = "-".join(filter(None, [ingest.slugify(MODEL_MAP[b['workspace']]), "mmc",
                                      ingest.slugify(pathlib.Path(b["rel"]).stem)]))
        title = clean_title(b["title"]) or ingest.title_of(s["goal"], pathlib.Path(b["rel"]).stem)
        mins = s.get("minutes")
        log(f"  {b['rel']}: session {s['session'][:14]} {mins} min, "
            f"{s.get('followups')} follow-ups, model {s.get('model')} brief via {src}")
        if dry_run:
            made.append(dict(rel=b["rel"], slug=slug, group=group, session=s["session"],
                             minutes=mins, first_pass=s.get("first_pass"), title=title))
            continue
        local = CACHE / "builds" / b["rel"].replace("/", "__")
        win.pull("Documents/MiniMax Code/Model Testing/" + b["rel"].replace("\\", "/"), local)
        b = dict(b, local=str(local), mtime=dt.datetime.fromtimestamp(b["mtime_ms"] / 1000).isoformat())
        rec = ingest.ingest(b, s, title=title, slug=slug, group=group, harness=HARNESS)
        made.append(rec)
        text = json.load(open(ingest.DOCS / "model-testing-prompts.json"))["spec_prompts"][rec["prompt"]]
        ingest.mirror(rec, text)

    if dry_run:
        print(json.dumps(made, indent=1))
        return 0
    if not made:
        log("nothing new")
        return 0

    pairs = [(r["slug"], r["rel"]) for r in made]
    log(f"stills for {len(pairs)}")
    for r in record.still_builds(pairs):
        log(f"  {r}")

    place_groups([r["group"] for r in made])
    log(ingest.rebuild())
    if not no_publish:
        msg = ("Gallery: add MiniMax Code builds - " + ", ".join(r["slug"] for r in made[:6])
               + (" ..." if len(made) > 6 else ""))
        log(json.dumps(publish.ship(msg), indent=1))
    return 0


def place_groups(groups: list[str]) -> None:
    """Put each '<model> — MiniMax Code' section directly after its base model."""
    gen = ingest.GEN
    text = gen.read_text()
    m = re.search(r"GROUP_ORDER\s*=\s*\[(.*?)\]", text, re.S)
    if not m:
        raise RuntimeError("no GROUP_ORDER")
    order = re.findall(r"['\"](.+?)['\"]", m.group(1))
    changed = False
    for g in groups:
        # ingest.ensure_group() appends a new section at the very end, so move it even when present
        if g in order:
            order.remove(g)
        base = g.replace(f" — {HARNESS}", "")
        at = order.index(base) + 1 if base in order else len(order)
        order.insert(at, g)
        changed = True
    if changed:
        new = "GROUP_ORDER = [" + ", ".join(repr(g) for g in order) + "]"
        gen.write_text(text[:m.start()] + new + text[m.end():])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--only", action="append", default=[])
    ap.add_argument("--no-publish", action="store_true")
    ap.add_argument("--rescan", action="store_true")
    a = ap.parse_args()
    if a.rescan:
        scan(force=True)
    return run(dry_run=a.dry_run, only=a.only, no_publish=a.no_publish)


if __name__ == "__main__":
    raise SystemExit(main())
