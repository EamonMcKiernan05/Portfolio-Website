"""Scan Kimi Code builds + sessions on the Windows box; write one JSON file.

    python kimi_scan.py <out.json> [log.txt]

Kimi Code (the Kimi desktop app's coding agent) keeps its builds in
  <USERPROFILE>\\Documents\\kimi\\workspace\\Model Testing\\<Workspace>\\*.html
and its transcripts in
  <APPDATA>\\kimi-desktop\\daimon-share\\daimon\\runtime\\kimi-code\\home\\sessions\\<bucket>\\conv-*\\agents\\main\\wire.jsonl

Stdlib only.  A session counts as finished only when its last wire record is
`prompt.completed` — the same "no t_end, not published" rule the dsh lane uses.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys

ROOT = os.path.join(os.environ["USERPROFILE"], "Documents", "kimi", "workspace", "Model Testing")
TASKS = os.path.join(os.environ["USERPROFILE"], "Documents", "kimi", "tasks")
SESS = os.path.join(os.environ["APPDATA"], "kimi-desktop", "daimon-share", "daimon",
                    "runtime", "kimi-code", "home", "sessions")
DAYS = float(os.environ.get("KIMI_DAYS", "7"))
MIN_BYTES = 40000
MIN_VIDEO_BYTES = 8000000

HTML = re.compile(r"([A-Za-z0-9 _\-.()+&']{3,80}\.html)", re.I)
MEDIA = re.compile(r"([A-Za-z0-9 _\-.()+&']{3,80}\.(?:mp4|py))", re.I)
JUNK_STEM = re.compile(
    r"^(dbg|test|index|shell|template|_.*)|(_template|-template|_src|-src|_head|-head|_shell|-shell|-backup|_backup|\.before-.*)$",
    re.I)
META = re.compile(r"^\s*<meta[^>]*/>\s*")
ATTACH = re.compile(r"<attachment>(.*?)</attachment>", re.S)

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
                # a Blender final render beside the html builds: same rule as the dsh lane,
                # only a root-level <name>.mp4 of real size counts as a build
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
    # Kimi Code "tasks" keep their output in Documents/kimi/tasks/<date>/<task-id>/ — the
    # session's workspace name is that task id, not a model folder (the 6th build of 23-24 Dec
    # sat there: .../tasks/2026-12-24/00-13-50-83287461/the-four-signals-of-caldera-city.html)
    if os.path.isdir(TASKS):
        for day in sorted(os.listdir(TASKS)):
            ddir = os.path.join(TASKS, day)
            if not os.path.isdir(ddir):
                continue
            for ws in sorted(os.listdir(ddir)):
                wdir = os.path.join(ddir, ws)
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
                        out.append({"rel": "", "workspace": "", "file": name, "bytes": size,
                                    "mtime_ms": int(os.path.getmtime(p) * 1000),
                                    "title": (m.group(1).strip() if m else ""), "kind": "html",
                                    "task_ws": ws,
                                    "src": "Documents/kimi/tasks/%s/%s/%s" % (day, ws, name)})
                    except Exception:
                        continue
    return out


def _goal_from_input(input_items):
    """First user prompt -> (goal text, attachment path) with the meta tag and attachment wrapper removed."""
    text = ""
    for it in input_items or []:
        if isinstance(it, dict) and it.get("type") == "text":
            text += it.get("text") or ""
    text = META.sub("", text).strip()
    att_path = None
    m = ATTACH.search(text)
    if m:
        try:
            att = json.loads(m.group(1))
            att_path = att.get("path")
        except Exception:
            pass
        text = (text[:m.start()] + text[m.end():]).strip()
    return text, att_path


def parse_wire(path):
    created = None
    model = None
    provider = None
    workspace = None
    goal = None
    goal_att = None
    turns = 0
    user_turns = 0
    dur = []                 # (turnId, ms, end time)
    t_goal = None
    t_first_end = None
    t_end = None
    steps = tools = 0
    files = {}
    last_type = None
    last_seen_time = None
    prompt_open = False          # a turn.prompt without a matching prompt.completed after it
    completed_seen = False
    finish_reason = None

    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            try:
                e = json.loads(line)
            except Exception:
                continue
            t = e.get("type")
            if t:
                last_type = t
            tm = e.get("time")
            if isinstance(tm, (int, float)) and (last_seen_time is None or tm > last_seen_time):
                last_seen_time = int(tm)
            if t == "metadata":
                created = e.get("created_at")
            elif t == "profile.bind" and not model:
                model = e.get("modelAlias")
            elif t == "changeNotifier.snapshot":
                for _k, v in (e.get("workspacePrimaryByWorkspace") or {}).items():
                    workspace = v.replace("\\", "/").rstrip("/").split("/")[-1]
            elif t == "turn.prompt":
                turns += 1
                prompt_open = True
                if t_goal is None and tm:
                    t_goal = int(tm)
                org = (e.get("origin") or {}).get("kind")
                if org == "user":
                    user_turns += 1
                    if goal is None:
                        goal, goal_att = _goal_from_input(e.get("input"))
            elif t == "turn.ended":
                d = e.get("durationMs")
                if d is not None:
                    dur.append((e.get("turnId"), int(d), int(tm or 0)))
                    if e.get("turnId") in (0, "0") and t_first_end is None:
                        t_first_end = int(tm or 0)
                rm = e.get("replyModel") or {}
                if not model and rm.get("model"):
                    model = rm.get("model")
                if not provider and rm.get("provider"):
                    provider = rm.get("provider")
            elif t == "prompt.completed":
                # the wire keeps bookkeeping records (file_history.checkpoint, usage.record)
                # AFTER the last prompt.completed — never test the last line's type
                prompt_open = False
                completed_seen = True
                finish_reason = e.get("reason")
                if tm:
                    t_end = int(tm)
            elif t == "context.append_loop_event":
                ev = e.get("event") or {}
                et = ev.get("type")
                if et == "step.begin":
                    steps += 1
                elif et == "tool.call":
                    tools += 1
            for h in HTML.finditer(line):
                n = h.group(1).replace("\\\\", "/").split("/")[-1].strip()
                if n and not n.startswith("."):
                    files[n] = files.get(n, 0) + 1
            for h in MEDIA.finditer(line):
                n = h.group(1).replace("\\\\", "/").split("/")[-1].strip()
                if n and not n.startswith("."):
                    files[n] = files.get(n, 0) + 1

    if not goal and goal_att and os.path.isfile(goal_att):
        try:
            with open(goal_att, encoding="utf-8", errors="replace") as fh:
                goal = fh.read().strip()
        except Exception:
            pass

    finished = completed_seen and not prompt_open and finish_reason == "completed"
    durs = [d for _t, d, _tm in dur]
    return {
        "goal": goal or "",
        "model": model,
        "provider": provider,
        "workspace": workspace or "",
        "t_created": created,
        "t_goal": t_goal or created,
        "t_end": t_end if finished else None,
        "t_last": last_seen_time,
        "t_first_end": t_first_end,
        "minutes": int(sum(durs) // 60000) if durs else None,
        "first_pass": int(dur[0][1] // 60000) if dur else None,
        "followups": max(0, user_turns - 1),
        "turns": turns,
        "steps": steps,
        "tools": tools,
        "files": files,
        "finished": finished,
        "finish_reason": finish_reason,
        "last_type": last_type,
    }


def sessions():
    cutoff = (dt.datetime.now() - dt.timedelta(days=DAYS)).timestamp() * 1000
    out = []
    if not os.path.isdir(SESS):
        return out
    for bucket in sorted(os.listdir(SESS)):
        bdir = os.path.join(SESS, bucket)
        if not bucket.startswith("wd_") or not os.path.isdir(bdir):
            continue
        for name in sorted(os.listdir(bdir)):
            if not name.startswith("conv-"):
                continue
            wire = os.path.join(bdir, name, "agents", "main", "wire.jsonl")
            try:
                if not os.path.isfile(wire) or os.path.getmtime(wire) * 1000 < cutoff:
                    continue
                s = parse_wire(wire)
            except Exception as ex:
                log("skip %s: %s" % (name, ex))
                continue
            s["session"] = name[len("conv-"):]
            s["dir"] = name
            s["bucket"] = bucket
            out.append(s)
            log("parsed %s ws=%s finished=%s steps=%d tools=%d files=%d goal=%s" %
                (s["session"][:10], s["workspace"], s["finished"], s["steps"], s["tools"],
                 len(s["files"]), (s["goal"] or "")[:50].replace("\n", " ")))
    return out


def main():
    global LOG_FH
    out_path = sys.argv[1] if len(sys.argv) > 1 else None
    log_path = sys.argv[2] if len(sys.argv) > 2 else None
    if log_path:
        LOG_FH = open(log_path, "w", encoding="utf-8", buffering=1)
    b = builds()
    ss = sessions()
    # a tasks build takes the model of the session whose workspace is that task id
    by_ws = {s.get("workspace"): s for s in ss if s.get("workspace")}
    alias = {"k3d2-flash": "Kimi K3.2 Flash"}
    keep = []
    for x in b:
        if x.get("task_ws"):
            model = alias.get((by_ws.get(x["task_ws"]) or {}).get("model") or "")
            if not model:
                log("  task build without a model: %s" % x.get("src"))
                continue
            x["workspace"] = model
            # -kc suffix: a dsh build of the same title already owns the plain slug (caldera city)
            x["rel"] = model + "/" + x["file"].rsplit(".", 1)[0] + "-kc.html"
            x["file"] = x["rel"].split("/", 1)[1]
        keep.append(x)
    b = keep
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
