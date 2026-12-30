"""Scan Step Code builds + sessions on the Windows box; write one JSON file.

    python stepcode_scan.py <out.json> [log.txt]

Step Code (the Step Code desktop/CLI agent) keeps its builds in
  <USERPROFILE>\\Documents\\StepCode\\Model Testing\\<Workspace>\\*.html
and its transcripts in
  <USERPROFILE>\\.stepcode\\agent\\sessions\\<encoded workspace>\\<ts>_<uuid>.jsonl

The transcript is a pi-style JSONL: `session`, `model_change`, `message`
(assistant / toolResult, assistant content holds thinking / text / toolCall) and
`custom` records (step-goal, step.turn, step.tool_execution, ...).
A session counts as finished when its last `step.turn` phase=end has
outcome=completed and no newer turn is open.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys

ROOT = os.path.join(os.environ["USERPROFILE"], "Documents", "StepCode", "Model Testing")
SESS = os.path.join(os.environ["USERPROFILE"], ".stepcode", "agent", "sessions")
DAYS = float(os.environ.get("STEPCODE_DAYS", "10"))
MIN_BYTES = 40000
MIN_VIDEO_BYTES = 8000000

HTML = re.compile(r"([A-Za-z0-9 _\-.()+&']{3,80}\.html)", re.I)
MEDIA = re.compile(r"([A-Za-z0-9 _\-.()+&']{3,80}\.(?:mp4|py))", re.I)
# `index.html` is a real deliverable when a Step Code session wrote the build to it
# (30 Dec: DeepSeek V4.1 Flash 1214/index.html = The Organ Under Gale Promenade)
JUNK_STEM = re.compile(
    r"^(dbg|test|shell|template|_.*)|(_template|-template|_src|-src|_head|-head|_shell|-shell|-backup|_backup|\.before-.*)$",
    re.I)

LOG_FH = None


def log(msg):
    if LOG_FH is not None:
        LOG_FH.write(msg + "\n")
    else:
        sys.stderr.write(msg + "\n")
        sys.stderr.flush()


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
            if not os.path.isfile(p):
                continue
            low = name.lower()
            if low.endswith(".mp4"):
                try:
                    size = os.path.getsize(p)
                    if size >= MIN_VIDEO_BYTES and not JUNK_STEM.search(name.rsplit(".", 1)[0]):
                        out.append({"rel": ws + "/" + name, "workspace": ws, "file": name,
                                    "bytes": size, "mtime_ms": int(os.path.getmtime(p) * 1000),
                                    "title": "", "kind": "video"})
                except Exception:
                    pass
                continue
            if not low.endswith(".html"):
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
                            "title": (m.group(1).strip() if m else ""), "kind": "html"})
            except Exception:
                continue
    # index.html counts only when no other html in the workspace carries the same title
    # (Step 5/index.html is an early copy of The Mosaic at Half Tide, not a build of its own)
    titled = {}
    for b in out:
        if b["kind"] == "html":
            key = (b["workspace"], b["title"].strip().lower())
            titled[key] = titled.get(key, 0) + 1
    return [b for b in out
            if not (b["file"].lower() == "index.html" and b["kind"] == "html"
                    and titled.get((b["workspace"], b["title"].strip().lower()), 0) > 1)]


def _ts_ms(v):
    """ISO timestamp -> ms."""
    if not v:
        return None
    try:
        s = v.replace("Z", "+00:00")
        return int(dt.datetime.fromisoformat(s).timestamp() * 1000)
    except Exception:
        return None


def parse_session(path):
    created = None
    cwd = None
    sid = None
    provider = None
    model = None
    goal = None
    turns = []          # dict(turnId, start, end, trigger, outcome)
    open_turn = None
    steps = 0
    toolcalls = 0
    tool_exec = 0
    files = {}
    t_first_end = None
    last_ts = None
    user_turns = 0
    goal_status = None

    def add_file(name):
        n = name.replace("\\\\", "/").split("/")[-1].strip()
        if n and not n.startswith("."):
            files[n] = files.get(n, 0) + 1

    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            try:
                e = json.loads(line)
            except Exception:
                continue
            t = e.get("type")
            ts = _ts_ms(e.get("timestamp"))
            if ts and (last_ts is None or ts > last_ts):
                last_ts = ts
            if t == "session":
                sid = e.get("id")
                created = _ts_ms(e.get("timestamp"))
                cwd = e.get("cwd")
            elif t == "model_change":
                provider = e.get("provider") or provider
                model = e.get("modelId") or model
            elif t == "custom":
                ct = e.get("customType")
                d = e.get("data") or {}
                if ct == "step-goal":
                    if goal is None and d.get("objective"):
                        goal = d.get("objective")
                    if d.get("status"):
                        goal_status = d.get("status")
                elif ct == "step.turn":
                    ph = d.get("phase")
                    if ph == "start":
                        open_turn = dict(turnId=d.get("turnId"), start=d.get("at") or ts,
                                         end=None, trigger=d.get("trigger"), outcome=None)
                        turns.append(open_turn)
                        if d.get("trigger") == "user":
                            user_turns += 1
                    elif ph == "end":
                        at = d.get("at") or ts
                        if open_turn is not None and open_turn.get("turnId") == d.get("turnId"):
                            open_turn["end"] = at
                            open_turn["outcome"] = d.get("outcome")
                            if t_first_end is None:
                                t_first_end = at
                            open_turn = None
                elif ct == "step.tool_execution" and d.get("phase") == "start":
                    tool_exec += 1
            elif t == "message":
                m = e.get("message") or {}
                role = m.get("role")
                if role == "assistant":
                    steps += 1
                    if not model and m.get("model"):
                        model = m.get("model")
                    if not provider and m.get("provider"):
                        provider = m.get("provider")
                    for it in (m.get("content") or []):
                        if isinstance(it, dict) and it.get("type") == "toolCall":
                            toolcalls += 1
            for h in HTML.finditer(line):
                add_file(h.group(1))
            for h in MEDIA.finditer(line):
                add_file(h.group(1))

    durs = [max(0, (t["end"] - t["start"])) for t in turns if t.get("end") and t.get("start")]
    finished = bool(turns) and open_turn is None and turns[-1].get("outcome") == "completed"
    t_goal = turns[0]["start"] if turns else created
    t_end = turns[-1]["end"] if finished else None
    ws = ""
    if cwd:
        parts = re.split(r"StepCode[\\/]Model Testing[\\/]", cwd)
        ws = parts[-1].split("/")[-1].split("\\")[-1].strip() if len(parts) > 1 else ""
    return {
        "session": sid or "",
        "goal": goal or "",
        "model": model,
        "provider": provider,
        "workspace": ws,
        "cwd": cwd or "",
        "t_created": created,
        "t_goal": t_goal,
        "t_end": t_end,
        "t_last": last_ts,
        "t_first_end": t_first_end,
        "minutes": int(sum(durs) // 60000) if durs else None,
        "first_pass": int(durs[0] // 60000) if durs else None,
        # a goal session's own "goal" turn is the brief; later user-triggered turns are follow-ups.
        # without a goal the first user turn is the brief.
        "followups": user_turns if goal else max(0, user_turns - 1),
        "turns": len(turns),
        "steps": steps,
        "tools": toolcalls,
        "tool_exec": tool_exec,
        "files": files,
        "finished": finished,
        "finish_reason": turns[-1].get("outcome") if turns else None,
        "last_type": "step.turn" if turns else None,
        "goal_status": goal_status,
        "goal_set": bool(goal),
        "user_turns": user_turns,
    }


def sessions():
    cutoff = (dt.datetime.now() - dt.timedelta(days=DAYS)).timestamp() * 1000
    out = []
    if not os.path.isdir(SESS):
        return out
    for bucket in sorted(os.listdir(SESS)):
        bdir = os.path.join(SESS, bucket)
        if not os.path.isdir(bdir):
            continue
        for name in sorted(os.listdir(bdir)):
            p = os.path.join(bdir, name)
            if not name.endswith(".jsonl") or not os.path.isfile(p):
                continue
            try:
                if os.path.getmtime(p) * 1000 < cutoff:
                    continue
                s = parse_session(p)
            except Exception as ex:
                log("skip %s: %s" % (name, ex))
                continue
            s["bucket"] = bucket
            s["file"] = name
            if not s.get("session"):
                m = re.search(r"_([0-9a-f\-]{36})\.jsonl$", name)
                if m:
                    s["session"] = m.group(1)
            out.append(s)
            log("parsed %s ws=%s finished=%s turns=%d steps=%d tools=%d files=%d goal=%s" %
                (s["session"][:10], s["workspace"], s["finished"], s["turns"], s["steps"],
                 s["tools"], len(s["files"]), (s["goal"] or "")[:50].replace("\n", " ")))
    return out


def main():
    global LOG_FH
    out_path = sys.argv[1] if len(sys.argv) > 1 else None
    log_path = sys.argv[2] if len(sys.argv) > 2 else None
    if log_path:
        LOG_FH = open(log_path, "w", encoding="utf-8", buffering=1)
    b = builds()
    ss = sessions()
    log("builds: %d" % len(b))
    for x in b:
        log("  build %s %d %s | %s" % (x["rel"], x["bytes"], x["mtime_ms"], x["title"]))
    data = {"root": ROOT, "builds": b, "sessions": ss}
    blob = json.dumps(data, ensure_ascii=False)
    if out_path:
        with open(out_path, "w", encoding="utf-8") as fh:
            fh.write(blob)
    else:
        print(blob)
    log("done builds=%d sessions=%d bytes=%d" % (len(data["builds"]), len(data["sessions"]), len(blob)))


if __name__ == "__main__":
    main()
