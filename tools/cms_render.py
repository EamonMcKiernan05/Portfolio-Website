#!/usr/bin/env python3
"""Rebuild index.html from the EmDash `cv` entry.

The editable blocks in index.html sit between <!--cms:name--> ... <!--/cms:name--> markers.
EmDash (the CV text editor) lives at ~/emdash-portfolio; its SQLite store holds the entry in
table `ec_cv` (slug "home").  Run this after an edit in the admin, then commit index.html.

    python3 tools/cms_render.py [--check]

--check exits 1 when index.html is out of date instead of writing.
"""
import html
import json
import pathlib
import re
import sqlite3
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
INDEX = ROOT / "index.html"
DB = pathlib.Path.home() / "emdash-portfolio" / "data.db"

BADGE = ('<svg width="22" height="22" viewBox="0 0 23 23"><rect x="1" y="1" width="9" height="9" fill="#f25022"/>'
         '<rect x="12" y="1" width="9" height="9" fill="#7fba00"/><rect x="1" y="12" width="9" height="9" fill="#00a4ef"/>'
         '<rect x="12" y="12" width="9" height="9" fill="#ffb900"/></svg>')


def esc(t):
    return html.escape((t or "").strip(), quote=False)


def bold(t):
    """**x** in the CMS text becomes <b>x</b> (the accent / ink emphasis in the CV styles)."""
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", esc(t))


def lines(t):
    return [l.strip() for l in (t or "").splitlines() if l.strip()]


def load(db=DB):
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    row = con.execute("select * from ec_cv where slug='home' and deleted_at is null").fetchone()
    if row is None:
        raise SystemExit("no cv entry in the EmDash database")
    d = dict(row)
    for k in ("skills", "jobs", "stats", "certs", "projects", "education"):
        d[k] = json.loads(d[k] or "[]")
    return d


def r_hero(d):
    return "\n".join([
        f'  <div class="role">{esc(d["role"])}</div>',
        f'  <p class="summary">{esc(d["summary"])}</p>',
        f'  <p class="status">{esc(d["location"])}</p>',
    ])


def r_skills(d):
    out = []
    for s in d["skills"]:
        items = "".join(f"<li>{esc(i)}</li>" for i in lines(s.get("items")))
        out.append(f'    <div class="skill"><h3>{esc(s.get("heading"))}</h3><ul>{items}</ul></div>')
    return "\n".join(out)


def r_jobs(d):
    out = []
    for j in d["jobs"]:
        items = "".join(f"<li>{esc(i)}</li>" for i in lines(j.get("points")))
        out.append(f'    <div class="job"><h3>{esc(j.get("role"))}</h3><div class="co">{esc(j.get("company"))}</div>'
                   f'<div class="when">{esc(j.get("when"))}</div><ul>{items}</ul></div>')
    return "\n".join(out)


def stat_number(v):
    m = re.match(r"^\s*(\D*?)(\d[\d,]*)(\D*)\s*$", (v or "").strip())
    if not m:
        return esc(v)
    pre, num, suf = m.group(1), m.group(2).replace(",", ""), m.group(3)
    a = f'<div class="n" data-count="{num}"'
    if pre:
        a += f' data-prefix="{esc(pre)}"'
    if suf:
        a += f' data-suffix="{esc(suf)}"'
    return a + ">0</div>"


def r_stats(d):
    out = []
    for s in d["stats"]:
        out.append(f'    <div class="stat">{stat_number(s.get("value"))}<div class="l">{esc(s.get("label"))}</div>'
                   f'<div class="s">{esc(s.get("note"))}</div></div>')
    return "\n".join(out)


def r_certs(d):
    out = []
    for c in d["certs"]:
        out.append(f'  <div class="cert"><div class="badge">{BADGE}</div><div><h3>{esc(c.get("name"))}</h3>'
                   f'<div class="meta">{bold(c.get("meta"))}</div></div><div class="yr">{esc(c.get("year"))}</div></div>')
    return "\n".join(out)


def link_item(line):
    if " | " in line:
        label, url = line.split(" | ", 1)
    else:
        label = url = line
    return f'<li><a href="{html.escape(url.strip(), quote=True)}" target="_blank" rel="noopener">{esc(label)}</a></li>'


def r_projects(d):
    out = []
    for p in d["projects"]:
        det = "".join(f"<li>{esc(i)}</li>" for i in lines(p.get("details")))
        lk = "".join(link_item(l) for l in lines(p.get("links")))
        tg = "".join(f"<span>{esc(t)}</span>" for t in lines(p.get("tags")))
        body = (f'<p class="pdesc">{esc(p.get("desc"))}</p><div class="msec">{esc(p.get("detail_heading") or "Details")}</div>'
                f"<ul>{det}</ul>")
        if lk:
            body += f'<div class="msec">Links</div><ul>{lk}</ul>'
        body += f'<div class="tags">{tg}</div>'
        out.append(f'    <details class="proj-item"><summary><span class="ph">{esc(p.get("name"))}</span>'
                   f'<span class="pm">{esc(p.get("meta"))}</span></summary><div class="proj-body">{body}</div></details>')
    return "\n".join(out)


def r_education(d):
    out = []
    for e in d["education"]:
        grades = "".join(f'<span class="grade">{bold(g)}</span>' for g in lines(e.get("grades")))
        out.append(f'    <div class="ed"><div class="when">{esc(e.get("when"))}</div><h3>{esc(e.get("title"))}</h3>'
                   f'<div class="sub">{esc(e.get("school"))}</div><div class="grades">{grades}</div></div>')
    return "\n".join(out)


RENDER = {"hero": r_hero, "skills": r_skills, "jobs": r_jobs, "stats": r_stats,
          "certs": r_certs, "projects": r_projects, "education": r_education}


def render(src=None, db=DB):
    src = src or INDEX.read_text(encoding="utf-8")
    data = load(db)
    out = src
    for name, fn in RENDER.items():
        pat = re.compile(r"(<!--cms:%s-->)\n(.*?)\n([ \t]*)(<!--/cms:%s-->)" % (name, name), re.S)
        if not pat.search(out):
            raise SystemExit(f"marker cms:{name} not found in {INDEX.name}")
        out = pat.sub(lambda m: m.group(1) + "\n" + fn(data) + "\n" + m.group(3) + m.group(4), out)
    return out


def main():
    check = "--check" in sys.argv
    cur = INDEX.read_text(encoding="utf-8")
    new = render(cur)
    if new == cur:
        print("index.html up to date")
        return 0
    if check:
        print("index.html is out of date")
        return 1
    INDEX.write_text(new, encoding="utf-8")
    print(f"index.html rebuilt ({len(cur)} -> {len(new)} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
