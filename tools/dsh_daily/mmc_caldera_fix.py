"""Correct the caldera cards: reparent the M4 card to the real brief, tell the truth about the
Qwen build's 3-minute continuation log, drop the junk prompt key minted from a goal-verification
session, and publish the one build whose transcript is not in the store.
"""
import json
import pathlib
import re
import sys

sys.path.insert(0, "/home/eamon/portfolio-website/tools")

import build_model_gallery as g
from dsh_daily import ingest

GEN = pathlib.Path("/home/eamon/portfolio-website/tools/build_model_gallery.py")
SITE_PROMPTS = pathlib.Path("/home/eamon/portfolio-website/docs/model-testing-prompts.json")
MIRROR_PROMPTS = pathlib.Path.home() / "Local-LLM-Testing/Model Testing Gallery/prompts.json"
JUNK = "caldera-city-minimax-m4-minimax-code"

text = GEN.read_text()
n = 0

# 1. MiniMax M4 card wore the goal-verification prompt; the build answers the caldera brief.
old = 'prompt="%s"' % JUNK
new = 'prompt="caldera-city"'
if old in text:
    text = text.replace(old, new)
    n += text.count(new) and 1
    print("reparented MiniMax M4 caldera card -> caldera-city")

# 2. The Qwen build's log holds only its last 3 minutes: say so instead of "One pass, 1 minutes."
bad_blurb = 'blurb="One pass, 1 minutes."'
good_blurb = ('blurb="The session store holds only the last 3 minutes of this build - a continuation run, '
              'so the earlier work is not recorded."')
if bad_blurb in text:
    text = text.replace(bad_blurb, good_blurb)
    print("qwen caldera blurb corrected")

GEN.write_text(text)
import ast
ast.parse(text)

# 3. Drop the junk key from both prompt stores.
for path in (SITE_PROMPTS, MIRROR_PROMPTS):
    if not path.exists():
        continue
    data = json.loads(path.read_text())
    store = data.get("spec_prompts", data)
    if JUNK in store:
        del store[JUNK]
        path.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n")
        print("removed junk key from", path)

# 4. Publish M4 + DSeek/caldera-city.html from the existing cache (no session in the store).
cache = pathlib.Path.home() / ".hermes/profiles/dev/cache/mmc/builds"
builds = json.loads((pathlib.Path.home() / ".hermes/profiles/dev/cache/mmc/scan.json").read_text())["builds"]
b = next(x for x in builds if x["rel"] == "M4 + DSeek/caldera-city.html")
local = cache / b["rel"].replace("/", "__")
if not local.exists():
    print("local copy missing:", local)
    raise SystemExit(1)
b = dict(b, local=str(local),
         mtime=__import__("datetime").datetime.fromtimestamp(b["mtime_ms"] / 1000).isoformat())
prompts = json.loads(SITE_PROMPTS.read_text())["spec_prompts"]
rec = ingest.ingest_unattributed(b, "caldera-city", prompts["caldera-city"])
print("published:", rec["slug"], "|", rec["group"], "|", rec["title"], "|", rec["kb"], "KB")
