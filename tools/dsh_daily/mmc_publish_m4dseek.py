"""Publish M4 + DSeek/caldera-city.html — a real build whose transcript is not in the store.

The prompt comes from the caldera spec key; timings stay honestly unrecorded.
"""
import datetime as dt
import json
import pathlib
import sys

sys.path.insert(0, "/home/eamon/portfolio-website/tools")

from dsh_daily import ingest

scan = pathlib.Path.home() / ".hermes/profiles/dev/cache/mmc/scan.json"
builds = json.loads(scan.read_text())["builds"]
b = next(x for x in builds if x["rel"] == "M4 + DSeek/caldera-city.html")
local = pathlib.Path.home() / ".hermes/profiles/dev/cache/mmc/builds/M4 + DSeek__caldera-city.html"
b = dict(b, local=str(local),
         mtime=dt.datetime.fromtimestamp(b["mtime_ms"] / 1000).isoformat())

prompts = json.loads((pathlib.Path("/home/eamon/portfolio-website/docs/model-testing-prompts.json")).read_text())["spec_prompts"]
rec = ingest.ingest_unattributed(b, "caldera-city", prompts["caldera-city"])
print("published:", rec["slug"], "|", rec["group"], "|", rec["title"], "|", rec["kb"], "KB")
