"""Finish removing m4-dseek-caldera-city: the unfinished build is being redone from scratch.

hold-and-withdraw already dropped the BUILDS record and the build page and added the hold.
This deletes the rest: GROUP_ORDER entry, demo html, thumb, docs keys, mirror copy + README row.
"""
import json
import pathlib
import re
import shutil

REPO = pathlib.Path("/home/eamon/portfolio-website")
MIRROR = pathlib.Path.home() / "Local-LLM-Testing/Model Testing Gallery"
SLUG = "m4-dseek-caldera-city"

gen = REPO / "tools/build_model_gallery.py"
text = gen.read_text()
before = text
text = text.replace(", 'M4 + DSeek']", "]").replace("'M4 + DSeek', ", "")
if text != before:
    gen.write_text(text)
    print("GROUP_ORDER: removed 'M4 + DSeek'")

demo = REPO / "demos/model-testing/M4 + DSeek"
if demo.exists():
    shutil.rmtree(demo)
    print("removed demo dir", demo)

thumb = REPO / "demos/thumbs/model-testing" / (SLUG + ".jpg")
if thumb.exists():
    thumb.unlink()
    print("removed thumb")

for name in ("model-testing-build-stats.json", "model-testing-serving.json"):
    p = REPO / "docs" / name
    data = json.loads(p.read_text())
    if SLUG in data:
        del data[SLUG]
        p.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n")
        print("removed key from", name)

cards = REPO / "docs/model-testing-cards.json"
if cards.exists():
    data = json.loads(cards.read_text())
    if isinstance(data, list):
        keep = [c for c in data if not (isinstance(c, dict) and c.get("slug") == SLUG)]
    else:
        keep = {k: v for k, v in data.items() if k != SLUG}
    if len(keep) != len(data):
        cards.write_text(json.dumps(keep, indent=1, ensure_ascii=False) + "\n")
        print("removed cards.json entry:", len(data), "->", len(keep))

# mirror
mdir = MIRROR / "M4 + DSeek"
if mdir.exists():
    shutil.rmtree(mdir)
    print("removed mirror folder", mdir)
ms = MIRROR / "serving.json"
if ms.exists():
    data = json.loads(ms.read_text())
    if SLUG in data:
        del data[SLUG]
        ms.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n")
        print("removed mirror serving key")
readme = MIRROR / "README.md"
t = readme.read_text()
lines = [l for l in t.splitlines() if not l.startswith("| M4 + DSeek |")]
if len(lines) != len(t.splitlines()):
    t = "\n".join(lines) + "\n"
    # demo count in the first paragraph
    n = len(list(MIRROR.rglob("*.html")))
    t = re.sub(r"\b\d+ self-contained browser demos", f"{n} self-contained browser demos", t)
    readme.write_text(t)
    print("mirror README row removed; demos now", n)
