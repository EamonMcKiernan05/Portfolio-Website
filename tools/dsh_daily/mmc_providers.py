"""Recompute the provider label on every MiniMax Code serving row (id -> name).

Run once after a new provider id shows up in a session header.
"""
import json
import pathlib
import sys

sys.path.insert(0, "/home/eamon/portfolio-website/tools")

import build_model_gallery as g
from dsh_daily import mmc

scan = json.loads((pathlib.Path.home() / ".hermes/profiles/dev/cache/mmc/scan.json").read_text())
by_session = {s["session"]: s for s in scan["sessions"]}

site = pathlib.Path("/home/eamon/portfolio-website/docs/model-testing-serving.json")
mirror = pathlib.Path.home() / "Local-LLM-Testing/Model Testing Gallery/serving.json"
sv = json.loads(site.read_text())
ms = json.loads(mirror.read_text())

changed = 0
for build in g.BUILDS:
    if "MiniMax Code" not in build["group"]:
        continue
    session = by_session.get(build["session"])
    if not session:
        continue
    label = mmc.provider_label(session.get("provider"))
    for store in (sv, ms):
        key = build["slug"]
        if key in store and store[key].get("provider") != label:
            store[key]["provider"] = label
            changed += 1

site.write_text(json.dumps(sv, indent=1, sort_keys=True) + "\n")
mirror.write_text(json.dumps(ms, indent=1, sort_keys=True) + "\n")
print("labels updated:", changed)
for k in ("astra-6-3-mmc-blacksmith-shop", "deepseek-v4-1-flash-mmc-library",
          "minimax-m4-mmc-greenhouse", "qwen-4-35b-a3b-mmc-ice-rink", "glm-5-4-mmc-caldera-city"):
    print(" ", k, "->", sv[k]["provider"])
