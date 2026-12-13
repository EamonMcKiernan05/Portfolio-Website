"""Scan MiniMax Code builds + sessions on the Windows box; write one JSON file.

    python mmc_scan.py <out.json> [log.txt]

Stdlib only. Written for speed: sessions are pre-filtered from their first user message, and
the full pass reads each line with regexes instead of JSON-parsing multi-megabyte tool results
(some lines are 20 MB+ of base64 screenshots).
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys

ROOT = os.path.join(os.environ["USERPROFILE"], "Documents", "MiniMax Code", "Model Testing")
SESS = os.path.join(os.environ["USERPROFILE"], ".minimax", "v2", "sessions")
DAYS = float(os.environ.get("MMC_DAYS", "21"))
MIN_BYTES = 40000
HEAD_BYTES = 600_000
BIG_LINE = 2_000_000

HTML = re.compile(r"([A-Za-z0-9 _\-.()+&']{3,80}\.html)", re.I)
JUNK_STEM = re.compile(
    r"^(dbg|test|index|shell|_.*)|(_template|-template|_src|-src|_head|-head|_shell|-shell)$", re.I)
ROLE = re.compile(r'"role"\s*:\s*"(user|assistant|toolResult|custom)"')
TS = re.compile(r'"timestamp"\s*:\s*(\d{12,16})')
TURN = re.compile(r'"turn_id"\s*:\s*"([^"]+)"')
MODEL = re.compile(r'"model"\s*:\s*"([^"]+)"')
PROV = re.compile(r'"provider"\s*:\s*"([^"]+)"')
OBJ = re.compile(r"<objective>\s*(.*?)\s*</objective>", re.S)
STOP = {"the", "a", "an", "and", "of", "in", "on", "at", "for", "to", "with", "one", "self",
        "contained", "html", "file", "create", "build", "complete", "new", "make", "its"}

LOG_FH = None


def log(msg):
    if LOG_FH is not None:
        LOG_FH.write(msg + "\n")
    else:
        sys.stderr.write(msg + "\n")
        sys.stderr.flush()


def words(text):
    t = "".join(c if (c.isalnum() or c == " ") else " " for c in (text or "").lower())
    return {w for w in t.split() if len(w) > 2 and w not in STOP}


def builds():
    out = []
    if not os.path.isdir(ROOT):
        return out
    for ws in sorted(os.listdir(ROOT)):
        wdir = os.path.join(ROOT, ws)
        if not os.path.isdir(wdir):
            continue
        for name in sorted(os.listdir(wdir)):
            p = os.path.join(wdir, name)
            if not name.lower().endswith(".html") or not os.path.isfile(p):
                continue
            try:
                size = os.path.getsize(p)
                if size < MIN_BYTES or JUNK_STEM.search(name.rsplit(".", 1)[0]):
                    continue
                with open(p, "rb") as fh:
                    head = fh.read(6000).decode("utf-8", "replace")
                if "<!doctype" not in head[:400].lower():
                    continue
                m = re.search(r"<title>([^<]*)</title>", head, re.S)
                out.append({"rel": ws + "/" + name, "workspace": ws, "file": name,
                            "bytes": size, "mtime_ms": int(os.path.getmtime(p) * 1000),
                            "title": (m.group(1).strip() if m else "")})
            except Exception:
                continue
    return out


def head_goal(path):
    """The brief: first user message that carries one.

    Goal-mode sessions can open on a system reminder, with the real objective a few messages in,
    so keep walking past reminders (bounded) instead of trusting message #1.
    """
    with open(path, encoding="utf-8", errors="replace") as fh:
        buf = fh.read(HEAD_BYTES * 3)
    t_start = None
    for line in buf.splitlines():
        if '"role"' not in line:
            continue
        try:
            o = json.loads(line)
        except Exception:
            continue
        m0 = (o.get("message") or {})
        if m0.get("role") != "user":
            continue
        if t_start is None:
            t_start = m0.get("timestamp")
        content = m0.get("content") or []
        text = "\n".join(c.get("text") or "" for c in content
                         if isinstance(c, dict) and c.get("type") == "text")
        m = OBJ.search(text)
        cand = (m.group(1).strip() if m else text.strip())
        plain = re.sub(r"<[^>]+>", " ", cand).strip()
        if len(plain) > 80 and "Continue working toward the active thread goal" not in plain:
            return plain, t_start
    return None, t_start


def full_scan(sdir, goal, t_start):
    msg = os.path.join(sdir, "messages.jsonl")
    last_ts = None
    turns = {}
    votes = {}
    provider = None
    steps = tools = users = 0
    files = {}
    with open(msg, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            mr = ROLE.search(line)
            if not mr:
                continue
            role = mr.group(1)
            mt = TS.search(line)
            ts = int(mt.group(1)) if mt else None
            if ts:
                last_ts = ts if last_ts is None else max(last_ts, ts)
                mturn = TURN.search(line)
                tid = mturn.group(1) if mturn else "?"
                lo, hi = turns.get(tid, (ts, ts))
                turns[tid] = (min(lo, ts), max(hi, ts))
            if role == "assistant":
                steps += 1
                mm = MODEL.search(line)
                if mm:
                    votes[mm.group(1)] = votes.get(mm.group(1), 0) + 1
                if provider is None:
                    mp = PROV.search(line)
                    provider = mp.group(1) if mp else None
            elif role == "toolResult":
                tools += 1
            elif role == "user":
                users += 1
            if len(line) < 200_000:
                try:
                    o = json.loads(line)
                    m2 = o.get("message") or {}
                    blob = json.dumps(m2.get("content") or []) + json.dumps(m2.get("details") or [])
                except Exception:
                    blob = line
            elif len(line) < BIG_LINE:
                blob = line
            else:
                blob = ""
            for h in HTML.finditer(blob):
                n = h.group(1).replace("\\\\", "/").split("/")[-1]
                if n.lower().endswith(".html"):
                    files[n] = files.get(n, 0) + 1
    spans = [max(0, hi - lo) for lo, hi in turns.values()]
    order = sorted(turns.items(), key=lambda kv: kv[1][0])
    first_span = max(0, order[0][1][1] - order[0][1][0]) if order else None
    return {
        "goal": goal,
        "provider": provider,
        "model": max(votes.items(), key=lambda kv: kv[1])[0] if votes else None,
        "t_goal": t_start,
        "t_end": last_ts,
        "t_first_end": order[0][1][1] if order else None,
        "minutes": int(sum(spans) // 60000) if spans else None,
        "first_pass": int(first_span // 60000) if first_span is not None else None,
        "followups": max(0, users - 1),
        "steps": steps,
        "tools": tools,
        "turns": len(turns),
        "files": files,
    }


def sessions(cands):
    """Every recent session, parsed in one pass.

    No pre-filter: a goal-mode session can start on a system reminder that names no build, and
    the only evidence tying it to a file is the tool-call mention inside the log.
    """
    cutoff = (dt.datetime.now() - dt.timedelta(days=DAYS)).timestamp() * 1000
    out = []
    seen = kept = 0
    for base, dirs, names in os.walk(SESS):
        if "session_" not in os.path.basename(base) or "manifest.json" not in names:
            continue
        msg = os.path.join(base, "messages.jsonl")
        try:
            if os.path.getmtime(msg) * 1000 < cutoff or os.path.getsize(msg) == 0:
                continue
        except OSError:
            continue
        seen += 1
        goal, t_start = head_goal(msg)
        try:
            s = full_scan(base, goal, t_start)
        except Exception as e:
            log("skip %s: %s" % (base, e))
            continue
        man = json.load(open(os.path.join(base, "manifest.json"), encoding="utf-8", errors="replace"))
        s["session"] = man.get("sessionId") or os.path.basename(base)
        s["dir"] = os.path.basename(base)
        s["t_end"] = s["t_end"] or man.get("updatedAtMs")
        out.append(s)
        kept += 1
        log("parsed %s steps=%d tools=%d files=%d" %
            (s["session"][:14], s["steps"], s["tools"], len(s["files"])))
    log("walked %d recent sessions, kept %d" % (seen, kept))
    return out


def main():
    global LOG_FH
    out_path = sys.argv[1] if len(sys.argv) > 1 else None
    log_path = sys.argv[2] if len(sys.argv) > 2 else None
    if log_path:
        LOG_FH = open(log_path, "w", encoding="utf-8", buffering=1)
    b = builds()
    log("builds: %d" % len(b))
    data = {"root": ROOT, "builds": b, "sessions": sessions(b)}
    blob = json.dumps(data, ensure_ascii=False)
    if out_path:
        with open(out_path, "w", encoding="utf-8") as fh:
            fh.write(blob)
    else:
        print(blob)
    log("done builds=%d sessions=%d bytes=%d" % (len(data["builds"]), len(data["sessions"]), len(blob)))


if __name__ == "__main__":
    main()
