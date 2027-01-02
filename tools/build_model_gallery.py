#!/usr/bin/env python3
"""Generate the Model testing gallery index and per-build pages.

Reads docs/model-testing-cards.json (what is on disk) plus the prompt sources, and writes
gallery.html and gallery/model-testing/<slug>.html.
"""
import datetime
import html
import json
import pathlib
import re
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
DEMOS = ROOT / "demos" / "model-testing"
OUT = ROOT / "gallery" / "model-testing"

SITE = "https://eamonmckiernan05.github.io/Portfolio-Website"
PUBLIC = "https://eamonmckiernan.im"
REPO = "https://github.com/EamonMcKiernan05/Local-LLM-Testing/tree/main/Model%20Testing%20Gallery"

# ---------------------------------------------------------------- build metadata
# rel (under demos/model-testing) -> display data
def thumb_ver(b):
    """mtime+size stamp so a re-captured thumbnail gets a new URL (edge caches the old one for 4h)."""
    f = ROOT / "demos" / "thumbs" / "model-testing" / f"{b['slug']}.jpg"
    st = f.stat()
    return f"?v={int(st.st_mtime)}-{st.st_size}"


BUILDS = [
    dict(rel='Minimax M4/great-wall.html', slug='minimax-m4-great-wall-of-china', model='MiniMax M4', group='MiniMax M4', harness='DeepSeek Harness',
          variant='', title='Great Wall of China', prompt='great-wall-of-china', session='9d7afe9f-27a2-4273-8e3a-2ebedc58157c',
          followups=0, date='04 Dec 2026', build_min=121, kb=66, blurb='One pass, 2 h 01 m.'),
    dict(rel='Step 5/Christ the Redeemer.html', slug='step-5-christ-the-redeemer', model='Step 5', group='Step 5', harness='DeepSeek Harness',
          variant='', title='Christ the Redeemer', prompt='christ-the-redeemer', session='a0f101f3-c962-4766-92cd-06412ba1fc3b',
          followups=0, date='03 Dec 2026', build_min=40, kb=701, blurb='One pass, 40 minutes.'),
    dict(rel='Step 5/Big Ben — Westminster in Miniature.html', slug='step-5-big-ben-westminster-in-miniature', model='Step 5', group='Step 5', harness='DeepSeek Harness',
          variant='', title='Big Ben — Westminster in Miniature', prompt='big-ben-westminster', session='223e5642-6d42-4f2b-84da-bf1781167e69',
          followups=0, date='03 Dec 2026', build_min=58, kb=703, blurb='One pass, 58 minutes.'),
    dict(rel='Qwen 4 Max/christ-the-redeemer.html', slug='qwen-4-max-christ-the-redeemer', model='Qwen 4 Max', group='Qwen 4 Max', harness='DeepSeek Harness',
          variant='', title='Christ the Redeemer', prompt='christ-the-redeemer', session='37139f1d-1dfe-4b43-a450-d57b3fcb23c0',
          followups=0, date='03 Dec 2026', build_min=47, kb=653, blurb='One pass, 47 minutes.'),
    dict(rel='Qwen 4 Max/bigben.html', slug='qwen-4-max-big-ben', model='Qwen 4 Max', group='Qwen 4 Max', harness='DeepSeek Harness',
          variant='', title='Big Ben — Westminster Diorama', prompt='big-ben-westminster', session='93c3677e-e3fb-4bbf-8623-9e6b29149f3e',
          followups=0, date='03 Dec 2026', build_min=52, kb=67, blurb='One pass, 52 minutes.'),
    dict(rel='Minimax M4/sky-temple.html', slug='minimax-m4-sky-temple', model='MiniMax M4', group='MiniMax M4', harness='DeepSeek Harness',
          variant='', title='Sky Temple', prompt='sky-temple', session='570dfa5d-dac4-4772-865b-8996c5df8176',
          followups=0, date='03 Dec 2026', build_min=115, kb=920, blurb='One pass, 1 h 55 m.'),
    dict(rel='Minimax M4/index.html', slug='minimax-m4-big-ben', model='MiniMax M4', group='MiniMax M4', harness='DeepSeek Harness',
          variant='', title='Elizabeth Tower (Big Ben)', prompt='big-ben-westminster', session='cfe8b468-9bbb-48dd-978c-c6231590f784',
          followups=0, date='03 Dec 2026', build_min=62, kb=873, blurb='One pass, 1 h 02 m.'),
    # Qwen3.8-27B
    dict(rel='Qwen3.8-27B/DFlash2/pagoda.html', slug='qwen38-27b-dflash2-pagoda', model='Qwen3.8-27B', group='Qwen3.8-27B', harness='DeepSeek Harness',
         variant='DFlash2 config', title='The Pagoda — DFlash2', prompt='pagoda', session='65225474',
         followups=0, date='09 Nov 2026', build_min=1055, kb=978,
         blurb='One pass, 17 h 35 m.'),
    dict(rel='Qwen3.8-27B/DSpine/THE-PAGODA.html', slug='qwen38-27b-dspine-pagoda', model='Qwen3.8-27B', group='Qwen3.8-27B', harness='DeepSeek Harness',
         variant='DSpine config', title='The Pagoda — DSpine', prompt='pagoda', session='25c560ee',
         followups=1, date='10 Nov 2026', build_min=270, kb=731,
         blurb='3 h 48 m first pass, then 1 follow-up — 4 h 30 m of working time.'),
    dict(rel='Qwen3.8-27B/MTP/sky-temple.html', slug='qwen38-27b-mtp-pagoda', model='Qwen3.8-27B', group='Qwen3.8-27B', harness='DeepSeek Harness',
         variant='MTP config', title='The Pagoda — MTP', prompt='pagoda', session='6133e5ab',
         followups=1, date='09 Nov 2026', build_min=338, kb=78,
         blurb='3 h 37 m first pass, then 1 follow-up — 5 h 38 m of working time.'),
    dict(rel='Qwen3.8-27B/Plain/pagoda.html', slug='qwen38-27b-plain-pagoda', model='Qwen3.8-27B', group='Qwen3.8-27B', harness='DeepSeek Harness',
         variant='Plain config', title='The Pagoda — Plain', prompt='pagoda', session='004a6560',
         followups=0, date='09 Nov 2026', build_min=462, kb=753,
         blurb='One pass, 7 h 42 m.'),
    # Qwen 4 Preview
    dict(rel='Qwen 4 Preview/liberty-1886.html', slug='qwen4-preview-liberty', model='Qwen 4 Preview', group='Qwen 4 Preview', harness='DeepSeek Harness',
         variant='', title='Liberty Island, 1886', prompt='liberty', session='17131dd2-a357-428d-8c12-068175dc73e7',
         followups=3, date='13 Nov 2026', build_min=110, kb=103,
         blurb='54 minutes first pass, then 3 follow-ups — 1 h 50 m of working time.'),
    dict(rel='Qwen 4 Preview/medieval-village.html', slug='qwen4-preview-village', model='Qwen 4 Preview', group='Qwen 4 Preview', harness='DeepSeek Harness',
         variant='', title='Alderbrook — medieval village', prompt='village', session='33c57346-01ce-484d-8476-01404b0898d3',
         followups=0, date='11 Nov 2026', build_min=55, kb=1452,
         blurb='One pass, 55 minutes.'),
    dict(rel='Qwen 4 Preview/the-pagoda.html', slug='qwen4-preview-pagoda', model='Qwen 4 Preview', group='Qwen 4 Preview', harness='DeepSeek Harness',
         variant='', title='The Pagoda', prompt='pagoda', session='c23fdca6-2084-49d6-957d-94d207ba2626',
         followups=1, date='13 Nov 2026', build_min=66, kb=1365,
         blurb='46 minutes first pass, then 1 follow-up — 1 h 6 m of working time.'),
    dict(rel='Qwen 4 Preview/torchlight-depths.html', slug='qwen4-preview-torchlight', model='Qwen 4 Preview', group='Qwen 4 Preview', harness='DeepSeek Harness',
         variant='', title='Torchlight Depths', prompt='torchlight', session='c00f5356-8a0d-4228-8eaa-fa62f8f5bb87',
         followups=0, date='12 Nov 2026', build_min=40, kb=718,
         blurb='One pass, 43 minutes.'),
    # Qwen Code
    dict(rel="QwenCode/sky-temple.html", slug="qwen-code-sky-temple",
         model="Qwen 4 Preview", group="Qwen 4 Preview", variant="", harness="Qwen Code",
         title="Sky Temple", prompt="pagoda", session="6bb0ae54", followups=2,
         blurb="The pagoda brief run through Qwen Code with two follow-ups."),
    dict(rel="QwenCode/medieval-village.html", slug="qwen-code-village",
         model="Qwen 4 Preview", group="Qwen 4 Preview", variant="", harness="Qwen Code",
         title="Alderglen — medieval village", prompt="village", session="0886538b", followups=0,
         blurb="The village brief, one shot, from the CLI agent rather than the harness."),
    dict(rel="QwenCode/liberty-1886.html", slug="qwen-code-liberty",
         model="Qwen 4 Preview", group="Qwen 4 Preview", variant="", harness="Qwen Code",
         title="Liberty Island, 1886", prompt="liberty", session="787d2fe5", followups=4,
         blurb="Liberty Island after four follow-ups — the most iterated build in the set."),
    dict(rel='DeepSeek-V4.1-Flash-1017/THE-CASTLE.html', slug='deepseek-v41-castle', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='DeepSeek Harness',
         variant='', title='The Castle', prompt='castle', session='23f01a1f-24d6-441a-8a8b-49142cd8cc2d',
         followups=0, date='05 Nov 2026', build_min=36, kb=823,
         blurb='One pass, 341 h 57 m.'),
    # HY4
    dict(rel='HY4/THE-CASTLE.html', slug='hy4-castle', model='HY4', group='HY4', harness='DeepSeek Harness',
         variant='', title='The Castle', prompt='castle', session='61dd0d47-243f-485a-b8bd-2c856d8cb053',
         followups=0, date='05 Nov 2026', build_min=46, kb=655,
         blurb='One pass, 1 h 17 m.'),
    # LongCat 2.5
    # Qwen3.8 Flash-Next — the builds that were already on the site
    dict(rel="Qwen3.8 Flash-Next/sky-temple.html", slug="qwen38-flash-next-sky-temple",
         model="Qwen3.8 Flash-Next", group="Qwen3.8 Flash-Next", variant="", harness="DeepSeek Harness",
         title="Sky Temple", prompt="legacy-sky-temple", session="", followups=0,
         date="4 Oct 2026", kb=66,
         blurb="The original bench run — one message, the file it produced. Still the best of the set."),
    dict(rel="Qwen3.8 Flash-Next/sky-temple-agent.html", slug="qwen38-flash-next-sky-temple-agent",
         model="Qwen3.8 Flash-Next", group="Qwen3.8 Flash-Next", variant="", harness="DeepSeek Harness",
         title="Sky Temple — agent rebuild", prompt="legacy-sky-temple", session="", followups=None,
         date="6 Oct 2026", kb=38,
         blurb="The same prompt driven by an agent loop instead of one shot — smaller, tidier, less alive."),
    dict(rel="Qwen3.8 Flash-Next/living-city.html", slug="qwen38-flash-next-living-city",
         model="Qwen3.8 Flash-Next", group="Qwen3.8 Flash-Next", variant="", harness="DeepSeek Harness",
         title="Living City", prompt="legacy-living-city", session="", followups=0,
         date="4 Oct 2026", kb=79,
         blurb="A procedural city with traffic and pedestrians, generated and animated in one file."),
    dict(rel="Qwen3.8 Flash-Next/neon-drift.html", slug="qwen38-flash-next-neon-drift",
         model="Qwen3.8 Flash-Next", group="Qwen3.8 Flash-Next", variant="", harness="DeepSeek Harness",
         title="Neon Drift", prompt="legacy-neon-drift", session="", followups=0,
         date="5 Oct 2026", kb=34,
         blurb="A playable synthwave racer — the smallest file that still plays."),
    dict(rel="Qwen3.8 Flash-Next/pulse-engine.html", slug="qwen38-flash-next-pulse-engine",
         model="Qwen3.8 Flash-Next", group="Qwen3.8 Flash-Next", variant="", harness="DeepSeek Harness",
         title="Pulse Engine", prompt="legacy-pulse-engine", session="", followups=0,
         date="5 Oct 2026", kb=59,
         blurb="A generative audio-visual engine that reacts to its own soundtrack."),
    dict(rel='Qwen 4 Max/basalt-organ.html', slug='qwen-4-max-basalt-organ', model='Qwen 4 Max', group='Qwen 4 Max', harness='DeepSeek Harness',
         variant='', title='The Basalt Organ', prompt='the-basalt-organ', session='23275136-cd04-4d51-836e-8a780bceb938',
         followups=0, date='17 Nov 2026', build_min=72, kb=51,
         blurb='One pass, 1 h 12 m.'),
    dict(rel='Qwen 4 Max/glass-tide.html', slug='qwen-4-max-glass-tide', model='Qwen 4 Max', group='Qwen 4 Max', harness='DeepSeek Harness',
         variant='', title='The Glass Tide', prompt='the-glass-tide', session='57e3c117-2a9b-42e7-aed1-a4baf925a3c0',
         followups=0, date='17 Nov 2026', build_min=33, kb=52,
         blurb='One pass, 33 minutes.'),
    dict(rel='Qwen 4 Max/mangrove-after-dark.html', slug='qwen-4-max-mangrove-after-dark', model='Qwen 4 Max', group='Qwen 4 Max', harness='DeepSeek Harness',
         variant='', title='Mangrove After Dark', prompt='mangrove-after-dark', session='5210f296-4d6f-492f-a23c-88bbc488371d',
         followups=0, date='17 Nov 2026', build_min=34, kb=51,
         blurb='One pass, 34 minutes.'),
    dict(rel='Qwen 4 Max/medieval-village.html', slug='qwen-4-max-medieval-village', model='Qwen 4 Max', group='Qwen 4 Max', harness='DeepSeek Harness',
         variant='', title='Medieval Village', prompt='medieval-village', session='5d32af58-5d64-4397-982e-0882db898256',
         followups=0, date='16 Nov 2026', build_min=46, kb=62,
         blurb='One pass, 46 minutes.'),
    dict(rel='Qwen 4 Max/rain-cathedral.html', slug='qwen-4-max-rain-cathedral', model='Qwen 4 Max', group='Qwen 4 Max', harness='DeepSeek Harness',
         variant='', title='The Rain Cathedral', prompt='the-rain-cathedral', session='8cd32292-2398-4f87-9170-8c785a7404b0',
         followups=0, date='17 Nov 2026', build_min=33, kb=48,
         blurb='One pass, 33 minutes.'),
    dict(rel='Qwen 4 Max/salt-mirror.html', slug='qwen-4-max-salt-mirror', model='Qwen 4 Max', group='Qwen 4 Max', harness='DeepSeek Harness',
         variant='', title='Salt Mirror', prompt='salt-mirror', session='5dbf1619-51eb-4f67-8500-088e62b6bd87',
         followups=0, date='17 Nov 2026', build_min=35, kb=54,
         blurb='One pass, 35 minutes.'),
    dict(rel='Qwen 4 Max/the-last-light.html', slug='qwen-4-max-the-last-light', model='Qwen 4 Max', group='Qwen 4 Max', harness='DeepSeek Harness',
         variant='', title='The Last Light', prompt='the-last-light', session='89f4c3c2-ef41-402e-bbc3-cdca692ce125',
         followups=1, date='16 Nov 2026', build_min=164, kb=688,
         blurb='2 h 10 m first pass, then 1 follow-up — 2 h 44 m of working time.'),
    dict(rel='Qwen 4 Max/the-pagoda.html', slug='qwen-4-max-the-pagoda', model='Qwen 4 Max', group='Qwen 4 Max', harness='DeepSeek Harness',
         variant='', title='The Pagoda', prompt='the-pagoda', session='ce6993ad-b524-4c01-b99f-197fdbab638b',
         followups=0, date='16 Nov 2026', build_min=64, kb=671,
         blurb='One pass, 1 h 4 m.'),
    dict(rel='Qwen 4 Max/torchlight-depths.html', slug='qwen-4-max-torchlight-depths', model='Qwen 4 Max', group='Qwen 4 Max', harness='DeepSeek Harness',
         variant='', title='Torchlight Depths', prompt='torchlight-depths', session='2cf3f37e-0669-4d8a-ab51-feadffeecf22',
         followups=0, date='16 Nov 2026', build_min=60, kb=720,
         blurb='One pass, 1 h.'),
    dict(rel='Hy4 Flash/MANGROVE_AFTER_DARK.html', slug='hy4-flash-mangrove-after-dark', model='Hy4 Flash - API', group='Hy4 Flash - API', harness='DeepSeek Harness',
         variant='', title='Mangrove After Dark', prompt='mangrove-after-dark', session='8b5a27e6-7344-4775-a41d-e85b5d1d61f2',
         followups=0, date='17 Nov 2026', build_min=15, kb=54,
         blurb='One pass, 15 minutes.'),
    dict(rel='Hy4 Flash/SALT_MIRROR.html', slug='hy4-flash-salt-mirror', model='Hy4 Flash - API', group='Hy4 Flash - API', harness='DeepSeek Harness',
         variant='', title='Salt Mirror', prompt='salt-mirror', session='8f2f7717-d4a8-4db9-a10a-0f2bd2aa2bf1',
         followups=0, date='17 Nov 2026', build_min=23, kb=40,
         blurb='One pass, 23 minutes.'),
    dict(rel='Hy4 Flash/THE_LAST_LIGHT.html', slug='hy4-flash-the-last-light', model='Hy4 Flash - API', group='Hy4 Flash - API', harness='DeepSeek Harness',
         variant='', title='The Last Light', prompt='the-last-light', session='38f1045f-fb02-4321-985c-25a6592bec53',
         followups=0, date='16 Nov 2026', build_min=34, kb=656,
         blurb='One pass, 34 minutes.'),
    dict(rel='Hy4 Flash/medieval-village.html', slug='hy4-flash-medieval-village', model='Hy4 Flash - API', group='Hy4 Flash - API', harness='DeepSeek Harness',
         variant='', title='Medieval Village', prompt='medieval-village', session='200a3603-c2ec-47de-a731-09849563f326',
         followups=0, date='16 Nov 2026', build_min=16, kb=48,
         blurb='One pass, 16 minutes.'),
    dict(rel='Hy4 Flash/pagoda.html', slug='hy4-flash-pagoda', model='Hy4 Flash - API', group='Hy4 Flash - API', harness='DeepSeek Harness',
         variant='', title='The Pagoda', prompt='the-pagoda', session='7b7e1752-5614-4e0a-8710-7ea429baa3d9',
         followups=2, date='16 Nov 2026', build_min=41, kb=667,
         blurb='4 minutes first pass, then 2 follow-ups — 41 minutes of working time.'),
    dict(rel='Qwen3.8 Flash-Next/basalt-organ.html', slug='qwen3-8-flash-next-basalt-organ', model='Qwen3.8 Flash-Next', group='Qwen3.8 Flash-Next', harness='DeepSeek Harness',
         variant='', title='The Basalt Organ', prompt='the-basalt-organ', session='83d376cc-f64b-40f7-92be-7234534ae8da',
         followups=0, date='17 Nov 2026', build_min=42, kb=46,
         blurb='One pass, 42 minutes.'),
    dict(rel='Qwen3.8 Flash-Next/mangrove-after-dark.html', slug='qwen3-8-flash-next-mangrove-after-dark', model='Qwen3.8 Flash-Next', group='Qwen3.8 Flash-Next', harness='DeepSeek Harness',
         variant='', title='Mangrove After Dark', prompt='mangrove-after-dark', session='37460fcb-1449-4703-b8b7-eff2d9e11a69',
         followups=0, date='17 Nov 2026', build_min=41, kb=55,
         blurb='One pass, 41 minutes.'),
    dict(rel='Qwen3.8 Flash-Next/rain_cathedral.html', slug='qwen3-8-flash-next-rain-cathedral', model='Qwen3.8 Flash-Next', group='Qwen3.8 Flash-Next', harness='DeepSeek Harness',
         variant='', title='The Rain Cathedral', prompt='the-rain-cathedral', session='5cf956d3-cde0-4186-9497-090bafed2bf9',
         followups=0, date='17 Nov 2026', build_min=37, kb=80,
         blurb='One pass, 37 minutes.'),
    dict(rel='Qwen3.8 Flash-Next/sky_temple.html', slug='qwen3-8-flash-next-sky-temple', model='Qwen3.8 Flash-Next', group='Qwen3.8 Flash-Next', harness='DeepSeek Harness',
         variant='', title='The Pagoda', prompt='the-pagoda', session='7015be94-ef86-4510-b1aa-7075da64da01',
         followups=0, date='17 Nov 2026', build_min=34, kb=79,
         blurb='One pass, 34 minutes.'),
    dict(rel='Qwen 4 Max/cloudfall-pass.html', slug='qwen-4-max-cloudfall-pass', model='Qwen 4 Max', group='Qwen 4 Max', harness='DeepSeek Harness',
         variant='', title='Cloudfall Pass', prompt='cloudfall-pass', session='1cddf868-b51e-40c3-bf73-8eb1da5cd482',
         followups=0, date='18 Nov 2026', build_min=50, kb=49,
         blurb='One pass, 50 minutes.'),
    dict(rel='Qwen 4 Max/glacial-heart.html', slug='qwen-4-max-glacial-heart', model='Qwen 4 Max', group='Qwen 4 Max', harness='DeepSeek Harness',
         variant='', title='Glacial Heart', prompt='glacial-heart', session='ac3bd038-6ce5-4b49-81c1-fba7b7c6a5df',
         followups=0, date='18 Nov 2026', build_min=42, kb=44,
         blurb='One pass, 42 minutes.'),
    dict(rel='DeepSeek-V4.1-Flash-1017/THE-CROFT-AT-THE-WRACK-LINE.html', slug='deepseek-v41-croft-at-the-wrack-line', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='DeepSeek Harness',
         variant='', title='The Croft at the Wrack Line', prompt='croft-at-the-wrack-line', session='02a39f80-6cf1-432a-abd1-e4b513cdcbbf',
         followups=8, date='19 Nov 2026', build_min=179, kb=912,
         blurb='1 h 27 m first pass, then 8 follow-ups — 2 h 59 m of working time.'),
    dict(rel='DeepSeek-V4.1-Flash-1017/the-beavers-spare-channel.html', slug='deepseek-v41-the-beavers-spare-channel', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='DeepSeek Harness',
         variant='', title='The Beaver’s Spare Channel', prompt='the-beavers-spare-channel', session='21faf606-9969-4f9a-95f8-c14588cd2156',
         followups=0, date='19 Nov 2026', build_min=84, kb=870,
         blurb='One pass, 1 h 24 m.'),
    dict(rel='DeepSeek-V4.1-Flash-1017/swallowtail-hayfield.html', slug='deepseek-v41-swallowtail-hayfield', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='DeepSeek Harness',
         variant='', title='The Swallowtail Hayfield', prompt='swallowtail-hayfield', session='9d3990f7-ac51-4c9b-9931-59febbe6ee76',
         followups=0, date='19 Nov 2026', build_min=60, kb=803,
         blurb='One pass, 1 h.'),
    dict(rel='DeepSeek-V4.1-Flash-1017/kettle-lake.html', slug='deepseek-v41-kettle-lake', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='DeepSeek Harness',
         variant='', title='The Two Shores of Kettle Lake', prompt='the-two-shores-of-kettle-lake', session='d05b0995-becb-4456-807f-eb52e3873223',
         followups=1, date='19 Nov 2026', build_min=65, kb=856,
         blurb='1 h first pass, then 1 follow-up — 1 h 5 m of working time.'),
    dict(rel='DeepSeek-V4.1-Flash-1017/the-basalt-organ.html', slug='deepseek-v41-the-basalt-organ', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='DeepSeek Harness',
         variant='', title='The Basalt Organ', prompt='the-basalt-organ', session='6ba07012-8646-467b-b862-d7007ff04273',
         followups=0, date='19 Nov 2026', build_min=53, kb=147,
         blurb='One pass, 53 minutes.'),
    dict(rel='DeepSeek-V4.1-Flash-1017/the-rain-cathedral.html', slug='deepseek-v41-the-rain-cathedral', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='DeepSeek Harness',
         variant='', title='The Rain Cathedral', prompt='the-rain-cathedral', session='3af62085-cd34-45d7-8a8a-8962b0a07208',
         followups=2, date='19 Nov 2026', build_min=60, kb=209,
         blurb='49 minutes first pass, then 2 follow-ups — 1 h of working time.'),
    dict(rel='DeepSeek-V4.1-Flash-1017/salt-mirror.html', slug='deepseek-v41-salt-mirror', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='DeepSeek Harness',
         variant='', title='Salt Mirror', prompt='salt-mirror', session='99afd5ae-9d40-4418-bf35-c939ef253dfc',
         followups=0, date='19 Nov 2026', build_min=58, kb=170,
         blurb='One pass, 58 minutes.'),
    dict(rel='Hy4 Flash/LINEN_ON_THE_BLEACHING_GREEN.html', slug='hy4-flash-linen-on-the-bleaching-green', model='Hy4 Flash - API', group='Hy4 Flash - API', harness='DeepSeek Harness',
         variant='', title='Linen on the Bleaching Green', prompt='linen-on-the-bleaching-green', session='cbb7b51a-e417-4ac9-a966-bed9004b08a8',
         followups=0, date='21 Nov 2026', build_min=27, kb=630,
         blurb='One pass, 27 minutes.'),
    dict(rel='Hy4 Flash Maya M/linen_bleaching_green.html', slug='hy4-flash-maya-m-linen-on-the-bleaching-green', model='Hy4 Flash - Maya', group='Hy4 Flash - Maya', harness='DeepSeek Harness',
         variant='', title='Linen on the Bleaching Green — Maya M', prompt='linen-on-the-bleaching-green', session='1a61b503-217d-421e-8dc1-69b5fa48b0d1',
         followups=0, date='21 Nov 2026', build_min=83, kb=636,
         blurb='One pass, 1 h 23 m.'),
    dict(rel='Qwen 4 Max/the-bleaching-green.html', slug='qwen-4-max-linen-on-the-bleaching-green', model='Qwen 4 Max', group='Qwen 4 Max', harness='DeepSeek Harness',
         variant='', title='The Bleaching Green', prompt='linen-on-the-bleaching-green', session='3dda00f2-c013-46cf-bde3-7aff7611fcab',
         followups=0, date='21 Nov 2026', build_min=36, kb=651,
         blurb='One pass, 36 minutes.'),
    dict(rel='DeepSeek-V4.1-Flash-1017/linen-on-the-bleaching-green.html', slug='deepseek-v41-linen-on-the-bleaching-green', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='DeepSeek Harness',
         variant='', title='Linen on the Bleaching Green', prompt='linen-on-the-bleaching-green', session='6b0530d6-0d47-4b56-a6a9-a2076d975c76',
         followups=1, date='21 Nov 2026', build_min=92, kb=850,
         blurb='43 minutes first pass, then 1 follow-up — 1 h 32 m of working time.'),
    dict(rel='Hy4 Flash/BREADFRUIT_CAY.html', slug='hy4-flash-breadfruit-cay', model='Hy4 Flash - API', group='Hy4 Flash - API', harness='DeepSeek Harness',
         variant='', title='Breadfruit Cay', prompt='breadfruit-cay', session='ec8e9f1b-8baa-470c-94a9-b94784d11d3d',
         followups=2, date='21 Nov 2026', build_min=48, kb=639,
         blurb='34 minutes first pass, then 2 follow-ups — 48 minutes of working time.'),
    dict(rel='Hy4 Flash Maya M/breadfruit_cay.html', slug='hy4-flash-maya-m-breadfruit-cay', model='Hy4 Flash - Maya', group='Hy4 Flash - Maya', harness='DeepSeek Harness',
         variant='', title='Breadfruit Cay — Maya M', prompt='breadfruit-cay', session='d81c5d0e-07fd-4441-8451-ff09f76b35c2',
         followups=0, date='21 Nov 2026', build_min=160, kb=637,
         blurb='One pass, 2 h 40 m.'),
    dict(rel='Qwen 4 Max/breadfruit-cay.html', slug='qwen-4-max-breadfruit-cay', model='Qwen 4 Max', group='Qwen 4 Max', harness='DeepSeek Harness',
         variant='', title='Breadfruit Cay', prompt='breadfruit-cay', session='8d26f50f-fa12-4200-8734-f9ae670b3af6',
         followups=0, date='21 Nov 2026', build_min=40, kb=670,
         blurb='One pass, 40 minutes.'),
    dict(rel='DeepSeek-V4.1-Flash-1017/breadfruit-cay.html', slug='deepseek-v41-breadfruit-cay', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='DeepSeek Harness',
         variant='', title='Breadfruit Cay', prompt='breadfruit-cay', session='db8fc874-b32b-454d-a6d5-8c6ee8f6598a',
         followups=2, date='21 Nov 2026', build_min=67, kb=848,
         blurb='57 minutes first pass, then 2 follow-ups — 1 h 7 m of working time.'),
    dict(rel='Hy4 Flash/TWO_SHORES.html', slug='hy4-flash-two-shores-of-kettle-lake', model='Hy4 Flash - API', group='Hy4 Flash - API', harness='DeepSeek Harness',
         variant='', title='The Two Shores of Kettle Lake', prompt='the-two-shores-of-kettle-lake', session='c28e08f2-211c-4093-a30c-80d889bd139d',
         followups=1, date='21 Nov 2026', build_min=37, kb=645,
         blurb='27 minutes first pass, then 1 follow-up — 37 minutes of working time.'),
    dict(rel='Hy4 Flash Maya M/kettle_lake.html', slug='hy4-flash-maya-m-kettle-lake', model='Hy4 Flash - Maya', group='Hy4 Flash - Maya', harness='DeepSeek Harness',
         variant='', title='The Two Shores of Kettle Lake', prompt='the-two-shores-of-kettle-lake', session='b5b16974-ab69-4592-a28f-7935155f0d21',
         followups=0, date='20 Nov 2026', build_min=65, kb=630,
         blurb='One pass, 1 h 5 m.'),
    dict(rel='Qwen 4 Max/kettle-lake.html', slug='qwen-4-max-kettle-lake', model='Qwen 4 Max', group='Qwen 4 Max', harness='DeepSeek Harness',
         variant='', title='The Two Shores of Kettle Lake', prompt='the-two-shores-of-kettle-lake', session='ed6b24e2-0b46-4550-8140-cc18a441a318',
         followups=0, date='20 Nov 2026', build_min=73, kb=663,
         blurb='One pass, 73 minutes.'),
    dict(rel='Hy4 Flash/CROFT_AT_THE_WRACK_LINE.html', slug='hy4-flash-croft-at-the-wrack-line', model='Hy4 Flash - API', group='Hy4 Flash - API', harness='DeepSeek Harness',
         variant='', title='The Croft at the Wrack Line', prompt='croft-at-the-wrack-line', session='b0fcd59b-4b5a-460f-9f7c-0d740bd5b567',
         followups=0, date='20 Nov 2026', build_min=17, kb=631,
         blurb='One pass, 17 minutes.'),
    dict(rel='Qwen 4 Max/blossom-frost-pocket.html', slug='qwen-4-max-blossom-frost-pocket', model='Qwen 4 Max', group='Qwen 4 Max', harness='DeepSeek Harness',
         variant='', title='The Blossom Frost Pocket', prompt='the-blossom-frost-pocket', session='e5f4828b-d984-4fdf-9179-39c8443f13d0',
         followups=0, date='22 Nov 2026', build_min=54, kb=666,
         blurb='One pass, 54 minutes.'),
    dict(rel='Qwen 4 Max/skylark-hollow.html', slug='qwen-4-max-skylark-hollow', model='Qwen 4 Max', group='Qwen 4 Max', harness='DeepSeek Harness',
         variant='', title='The Skylark Hollow', prompt='the-skylark-hollow', session='0dee7897-6d6e-4474-9997-8c17377d650d',
         followups=0, date='22 Nov 2026', build_min=33, kb=653,
         blurb='One pass, 33 minutes.'),
    dict(rel='Qwen 4 Max/the-shell-road.html', slug='qwen-4-max-the-shell-road', model='Qwen 4 Max', group='Qwen 4 Max', harness='DeepSeek Harness',
         variant='', title='The Shell Road', prompt='the-shell-road', session='72d6234d-3e86-4c96-b6b4-aa285ebf663c',
         followups=0, date='22 Nov 2026', build_min=52, kb=668,
         blurb='One pass, 52 minutes.'),
    dict(rel='Inkling-2-Mini/THE-PAGODA.html', slug='inkling-2-mini-the-pagoda-v2', model='Inkling-2-Mini', group='Inkling-2-Mini', harness='DeepSeek Harness',
         variant='', title='The Pagoda — a tiny temple world', prompt='the-pagoda', session='70eec855-eab7-40d0-b280-10ef9ecd9b4a',
         followups=1, date='22 Nov 2026', build_min=114, kb=668,
         blurb='1 h 48 m first pass, then 1 follow-up — 1 h 54 m of working time.'),
    dict(rel='Inkling-2-Mini/THE-CROFT.html', slug='inkling-2-mini-the-croft', model='Inkling-2-Mini', group='Inkling-2-Mini', harness='DeepSeek Harness',
         variant='', title='The Croft at the Wrack Line', prompt='croft-at-the-wrack-line', session='dd52d142-03b0-43a0-aee4-0c176d9dbca4',
         followups=4, date='23 Nov 2026', build_min=255, kb=661,
         blurb='29 minutes first pass, then 4 follow-ups — 4 h 15 m of working time.'),
    dict(rel='DeepSeek-V4.1-Flash-1017/first-hooves-at-the-ford.html', slug='deepseek-v4-1-flash-1017-first-hooves-at-the-ford', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='DeepSeek Harness',
         variant='', title='First Hooves at the Ford', prompt='first-hooves-at-the-ford', session='ddfbe7bf-98c7-48b0-a391-7c3c0f9da8cd',
         followups=0, date='23 Nov 2026', build_min=62, kb=818,
         blurb='One pass, 1 h 2 m.'),
    dict(rel='DeepSeek-V4.1-Flash-1017/honeycomb-water-meadow.html', slug='deepseek-v4-1-flash-1017-honeycomb-water-meadow', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='DeepSeek Harness',
         variant='', title='The Honeycomb Water Meadow', prompt='the-honeycomb-water-meadow', session='9a9df8fa-8479-40d8-bb3b-7f3dac862d36',
         followups=0, date='23 Nov 2026', build_min=78, kb=860,
         blurb='One pass, 1 h 18 m.'),
    dict(rel='DeepSeek-V4.1-Flash-1017/the-floating-classroom.html', slug='deepseek-v4-1-flash-1017-the-floating-classroom', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='DeepSeek Harness',
         variant='', title='The Floating Classroom', prompt='the-floating-classroom', session='be5761d3-ceb1-47d5-8c4a-93e2b6796043',
         followups=5, date='23 Nov 2026', build_min=59, kb=883,
         blurb='45 minutes first pass, then 5 follow-ups — 59 minutes of working time.'),
    dict(rel='DeepSeek-V4.1-Flash-1017/the-salmon-stair.html', slug='deepseek-v4-1-flash-1017-the-salmon-stair', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='DeepSeek Harness',
         variant='', title='The Salmon Stair', prompt='the-salmon-stair', session='8c382a28-48c1-43e1-96cf-bf819c409314',
         followups=3, date='25 Nov 2026', build_min=108, kb=946,
         blurb='1 h 25 m first pass, then 3 follow-ups — 1 h 48 m of working time.'),
    dict(rel='GLM-5.4/pagoda.html', slug='glm-5-4-pagoda', model='GLM-5.4', group='GLM-5.4', harness='DeepSeek Harness',
         variant='', title='THE PAGODA', prompt='the-pagoda', session='dee6b670-e149-4514-b8c2-b610e354ac9b',
         followups=1, date='23 Nov 2026', build_min=85, kb=776,
         blurb='1 h 12 m first pass, then 1 follow-up — 1 h 25 m of working time.'),
    dict(rel='Hy4 Flash/FIRST_HOOVES_AT_THE_FORD.html', slug='hy4-flash-api-first-hooves-at-the-ford', model='Hy4 Flash - API', group='Hy4 Flash - API', harness='DeepSeek Harness',
         variant='', title='First Hooves at the Ford', prompt='first-hooves-at-the-ford', session='45058d25-6c24-4af0-a5c6-785432ff89d1',
         followups=0, date='23 Nov 2026', build_min=28, kb=648,
         blurb='One pass, 28 minutes.'),
    dict(rel='Hy4 Flash/THE_FLOATING_CLASSROOM.html', slug='hy4-flash-api-the-floating-classroom', model='Hy4 Flash - API', group='Hy4 Flash - API', harness='DeepSeek Harness',
         variant='', title='The Floating Classroom', prompt='the-floating-classroom', session='c73b16b4-6021-4eda-9e5b-8a55a24fd385',
         followups=3, date='23 Nov 2026', build_min=38, kb=647,
         blurb='16 minutes first pass, then 3 follow-ups — 38 minutes of working time.'),
    dict(rel='Hy4 Flash/THE_HONEYCOMB_WATER_MEADOW.html', slug='hy4-flash-api-the-honeycomb-water-meadow', model='Hy4 Flash - API', group='Hy4 Flash - API', harness='DeepSeek Harness',
         variant='', title='The Honeycomb Water Meadow', prompt='the-honeycomb-water-meadow', session='e14d42e6-502f-479f-80ae-ac1998401ef2',
         followups=0, date='23 Nov 2026', build_min=20, kb=636,
         blurb='One pass, 20 minutes.'),
    dict(rel='Hy4 Flash/THE_SALMON_STAIR.html', slug='hy4-flash-api-the-salmon-stair', model='Hy4 Flash - API', group='Hy4 Flash - API', harness='DeepSeek Harness',
         variant='', title='The Salmon Stair', prompt='the-salmon-stair', session='b73f0f9b-0204-4918-8e67-41c0a5c701fe',
         followups=3, date='25 Nov 2026', build_min=33, kb=658,
         blurb='21 minutes first pass, then 3 follow-ups — 33 minutes of working time.'),
    dict(rel='Inkling-2-Mini/THE-KETTLE-LAKE.html', slug='inkling-2-mini-the-kettle-lake', model='Inkling-2-Mini', group='Inkling-2-Mini', harness='DeepSeek Harness',
         variant='', title='The Two Shores of Kettle Lake', prompt='the-two-shores-of-kettle-lake', session='b460e2c6-11f3-4bd7-99bc-9f8897ef92c2',
         followups=1, date='23 Nov 2026', build_min=138, kb=655,
         blurb='2 h 11 m first pass, then 1 follow-up — 2 h 18 m of working time.'),
    dict(rel='Inkling-2-Mini/THE-SALMON-STAIR.html', slug='inkling-2-mini-the-salmon-stair', model='Inkling-2-Mini', group='Inkling-2-Mini', harness='DeepSeek Harness',
         variant='', title='The Salmon Stair', prompt='the-salmon-stair', session='c68d4e29-b244-45f7-a5f3-19ab652e37b3',
         followups=3, date='25 Nov 2026', build_min=337, kb=676,
         blurb='1 h 35 m first pass, then 3 follow-ups — 5 h 37 m of working time.'),
    dict(rel='Qwen 4 Max/029-floating-classroom.html', slug='qwen-4-max-029-floating-classroom', model='Qwen 4 Max', group='Qwen 4 Max', harness='DeepSeek Harness',
         variant='', title='The Floating Classroom', prompt='the-floating-classroom', session='83515113-dd10-44d2-b093-2801b26fbc11',
         followups=1, date='23 Nov 2026', build_min=26, kb=663,
         blurb='19 minutes first pass, then 1 follow-up — 26 minutes of working time.'),
    dict(rel='Qwen 4 Max/first-hooves-at-the-ford.html', slug='qwen-4-max-first-hooves-at-the-ford', model='Qwen 4 Max', group='Qwen 4 Max', harness='DeepSeek Harness',
         variant='', title='First Hooves at the Ford', prompt='first-hooves-at-the-ford', session='31f0ab09-b89a-4b6e-ab07-5cbdc78764c0',
         followups=0, date='23 Nov 2026', build_min=34, kb=674,
         blurb='One pass, 34 minutes.'),
    dict(rel='Qwen 4 Max/honeycomb-water-meadow.html', slug='qwen-4-max-honeycomb-water-meadow', model='Qwen 4 Max', group='Qwen 4 Max', harness='DeepSeek Harness',
         variant='', title='The Honeycomb Water Meadow', prompt='the-honeycomb-water-meadow', session='89ce8f92-8940-482c-ab5b-1df51ef09c79',
         followups=0, date='23 Nov 2026', build_min=37, kb=656,
         blurb='One pass, 37 minutes.'),
    dict(rel='Qwen 4 Max/the-salmon-stair.html', slug='qwen-4-max-the-salmon-stair', model='Qwen 4 Max', group='Qwen 4 Max', harness='DeepSeek Harness',
         variant='', title='The Salmon Stair', prompt='the-salmon-stair', session='4aacad3e-9212-46a3-a3d5-4db93609d35a',
         followups=1, date='25 Nov 2026', build_min=24, kb=689,
         blurb='20 minutes first pass, then 1 follow-up — 24 minutes of working time.'),
    dict(rel='DeepSeek-V4.1-Flash-1017/THE-PAGODA.html', slug='deepseek-v4-1-flash-the-pagoda', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='DeepSeek Harness',
         variant='', title='THE PAGODA', prompt='the-pagoda', session='07742d3c-f5de-4a4b-b4a6-3df69a68e38a',
         followups=2, date='24 Nov 2026', build_min=68, kb=915,
         blurb='53 minutes first pass, then 2 follow-ups — 1 h 8 m of working time.'),
    dict(rel='Step 5/Steam Under the Chestnuts.html', slug='step-5-steam-under-the-chestnuts', model='Step 5', group='Step 5', harness='DeepSeek Harness',
          variant='', title='Steam Under the Chestnuts', prompt='steam-under-the-chestnuts', session='ab7cc847-9a28-4fb0-be1c-70c23d602169',
          followups=0, date='02 Dec 2026', build_min=48, kb=706, blurb='48 minutes, built in the same session as Bell Practice at the Roofless Priory.'),
    dict(rel='Step 5/The Adelie Highway.html', slug='step-5-the-adelie-highway', model='Step 5', group='Step 5', harness='DeepSeek Harness',
          variant='', title='The Adélie Highway', prompt='the-adelie-highway', session='72b0c344-a09a-4466-877a-09ebb3eeed1f',
          followups=0, date='01 Dec 2026', build_min=35, kb=695, blurb='One pass, 35 minutes.'),
    dict(rel='HungerG/breadfruit-cay.html', slug='hungerg-breadfruit-cay', model='HungerG', group='HungerG', harness='DeepSeek Harness',
         variant='', title='Breadfruit Cay', prompt='breadfruit-cay-hungerg', session='62655d24-e5cf-4f6b-9875-4d71eb33d88b',
         followups=1, date='24 Nov 2026', build_min=64, kb=696,
         blurb='58 minutes first pass, then 1 follow-up — 1 h 4 m of working time.'),
    dict(rel='HungerG/croft.html', slug='hungerg-croft', model='HungerG', group='HungerG', harness='DeepSeek Harness',
         variant='', title='The Croft at the Wrack Line', prompt='croft-at-the-wrack-line', session='6822f6b7-fb1a-4e77-9b9d-6e17669d9014',
         followups=1, date='24 Nov 2026', build_min=85, kb=705,
         blurb='48 minutes first pass, then 1 follow-up — 1 h 25 m of working time.'),
    dict(rel='HungerG/index.html', slug='hungerg-index', model='HungerG', group='HungerG', harness='DeepSeek Harness',
         variant='', title='The Brook Beneath the Fold', prompt='index', session='30e297ff-8272-4a90-8e19-0646d480528b',
         followups=1, date='24 Nov 2026', build_min=8, kb=711,
         blurb='8 minutes first pass, then 1 follow-up — 8 minutes of working time.'),
    dict(rel='GLM-5.4/kettle-lake.html', slug='glm-5-4-kettle-lake', model='GLM-5.4', group='GLM-5.4', harness='DeepSeek Harness',
         variant='', title='The Two Shores of Kettle Lake', prompt='the-two-shores-of-kettle-lake', session='54fc7cd4-c86a-47eb-b958-e71438824a70',
         followups=1, date='24 Nov 2026', build_min=58, kb=771,
         blurb='42 minutes first pass, then 1 follow-up — 58 minutes of working time.'),
    dict(rel='GLM-5.4/salmon-stair.html', slug='glm-5-4-salmon-stair', model='GLM-5.4', group='GLM-5.4', harness='DeepSeek Harness',
         variant='', title='The Salmon Stair', prompt='the-salmon-stair', session='9717f6a5-e452-4fb4-a3ad-6d2fb5bbe9c7',
         followups=3, date='25 Nov 2026', build_min=76, kb=826,
         blurb='45 minutes first pass, then 3 follow-ups — 1 h 16 m of working time.'),
    dict(rel='HungerG/029-floating-classroom.html', slug='hungerg-029-floating-classroom', model='HungerG', group='HungerG', harness='DeepSeek Harness',
         variant='', title='The Floating Classroom', prompt='the-floating-classroom', session='1ccea414-7735-4060-aa42-fd35d76d5803',
         followups=0, date='24 Nov 2026', build_min=23, kb=718,
         blurb='One pass, 23 minutes.'),
    dict(rel='HungerG/kettle-lake.html', slug='hungerg-kettle-lake', model='HungerG', group='HungerG', harness='DeepSeek Harness',
         variant='', title='The Two Shores of Kettle Lake', prompt='the-two-shores-of-kettle-lake', session='d86f47b4-4c93-4eda-978c-a7c035384742',
         followups=None, date='24 Nov 2026', build_min=None, kb=717,
         blurb='One pass, 30 minutes.'),
    dict(rel='HungerG/kites-over-jute-bank.html', slug='hungerg-kites-over-jute-bank', model='HungerG', group='HungerG', harness='DeepSeek Harness',
         variant='', title='Kites over the Jute Bank', prompt='kites-over-the-jute-bank', session='c547a37b-de3c-4803-9b13-f190b3ce2848',
         followups=0, date='24 Nov 2026', build_min=36, kb=723,
         blurb='One pass, 36 minutes.'),
    dict(rel='HungerG/salmon-stair.html', slug='hungerg-salmon-stair', model='HungerG', group='HungerG', harness='DeepSeek Harness',
         variant='', title='The Salmon Stair', prompt='the-salmon-stair', session='bdcc4029-383e-470c-813e-4bfa8f4840ce',
         followups=3, date='25 Nov 2026', build_min=45, kb=724,
         blurb='24 minutes first pass, then 3 follow-ups — 45 minutes of working time.'),
    dict(rel='Inkling-2-Mini/THE-BLOSSOM-FROST-POCKET.html', slug='inkling-2-mini-the-blossom-frost-pocket', model='Inkling-2-Mini', group='Inkling-2-Mini', harness='DeepSeek Harness',
         variant='', title='The Blossom Frost Pocket', prompt='the-blossom-frost-pocket', session='d3daf038-8d12-46e2-8d5b-50ea0aab8d62',
         followups=0, date='24 Nov 2026', build_min=58, kb=665,
         blurb='One pass, 58 minutes.'),
    dict(rel='Inkling-2-Mini/THE-WATERCRESS-AT-PENNY-SPRING.html', slug='inkling-2-mini-the-watercress-at-penny-spring', model='Inkling-2-Mini', group='Inkling-2-Mini', harness='DeepSeek Harness',
         variant='', title='The Watercress at Penny Spring', prompt='the-blossom-frost-pocket', session='b6be4863-bea7-4e1d-93d5-2139316e57da',
         followups=0, date='24 Nov 2026', build_min=109, kb=668,
         blurb='One pass, 1 h 49 m.'),
    dict(rel='HungerG/sky-temple.html', slug='hungerg-sky-temple', model='HungerG', group='HungerG', harness='DeepSeek Harness',
         variant='', title='sky-temple', prompt='sky-temple', session='1b76403b-596e-4720-9417-f9bedd74f375',
         followups=12, date='24 Nov 2026', build_min=96, kb=789,
         blurb='0 minutes first pass, then 12 follow-ups — 1 h 36 m of working time.'),
    dict(rel='GLM-5.4/floating-classroom.html', slug='glm-5-4-floating-classroom', model='GLM-5.4', group='GLM-5.4', harness='DeepSeek Harness',
         variant='', title='The Floating Classroom', prompt='the-floating-classroom', session='f4630af4-f5cf-4b7a-a5e2-c864c77013ce',
         followups=2, date='24 Nov 2026', build_min=66, kb=806,
         blurb='36 minutes first pass, then 2 follow-ups — 1 h 06 m of working time.'),
    dict(rel='GLM-5.4/honeycomb-meadow.html', slug='glm-5-4-honeycomb-meadow', model='GLM-5.4', group='GLM-5.4', harness='DeepSeek Harness',
         variant='', title='The Honeycomb Water Meadow', prompt='the-honeycomb-water-meadow', session='764e8737-5944-498b-97fb-a935b2a6d39f',
         followups=3, date='24 Nov 2026', build_min=62, kb=772,
         blurb='17 minutes first pass, then 3 follow-ups — 1 h 2 m of working time.'),
    dict(rel='Inkling-2-Mini/THE-ACORN-HARBOUR.html', slug='inkling-2-mini-the-acorn-harbour', model='Inkling-2-Mini', group='Inkling-2-Mini', harness='DeepSeek Harness',
         variant='', title='Acorn Harbour', prompt='acorn-harbour', session='23bcc5fd-b8ce-431f-9071-86d6003b5d8d',
         followups=0, date='23 Nov 2026', build_min=162, kb=665,
         blurb='One pass, 2 h 42 m.'),
    dict(rel='Inkling-2-Mini/THE-BEAVER-SPARE-CHANNEL.html', slug='inkling-2-mini-the-beaver-spare-channel', model='Inkling-2-Mini', group='Inkling-2-Mini', harness='DeepSeek Harness',
         variant='', title='The Beaver’s Spare Channel', prompt='the-beavers-spare-channel', session='cbf5e173-a3bf-472f-8ea3-50c871240a40',
         followups=0, date='23 Nov 2026', build_min=213, kb=677,
         blurb='One pass, 3 h 33 m.'),
    dict(rel='Inkling-2-Mini/THE-BROOK-BENEATH-THE-FOLD.html', slug='inkling-2-mini-the-brook-beneath-the-fold', model='Inkling-2-Mini', group='Inkling-2-Mini', harness='DeepSeek Harness',
         variant='', title='The Brook Beneath the Fold', prompt='the-brook-beneath-the-fold', session='9d28b5e2-d594-4e0e-b03f-45179496a074',
         followups=1, date='24 Nov 2026', build_min=82, kb=665,
         blurb='1 h 19 m first pass, then 1 follow-up — 1 h 22 m of working time.'),
    dict(rel='Inkling-2-Mini/THE-FORD.html', slug='inkling-2-mini-the-ford', model='Inkling-2-Mini', group='Inkling-2-Mini', harness='DeepSeek Harness',
         variant='', title='First Hooves at the Ford', prompt='first-hooves-at-the-ford', session='96486104-04ec-4e49-a5dc-f5482b59b86f',
         followups=0, date='24 Nov 2026', build_min=180, kb=653,
         blurb='One pass, 3 h.'),
    dict(rel='DeepSeek-V4.1-Flash-1017/bronze-grass-at-crane-lake.html', slug='deepseek-v4-1-flash-bronze-grass-at-crane-lake', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='DeepSeek Harness',
         variant='', title='bronze-grass-at-crane-lake', prompt='bronze-grass-at-crane-lake', session='3b6f9c63-1ef7-4c37-b277-b66a3c907caf',
         followups=7, date='26 Nov 2026', build_min=114, kb=909,
         blurb='56 minutes first pass, then 7 follow-ups — 1 h 54 m of working time.'),
    dict(rel='GLM-5.4/crane-lake.html', slug='glm-5-4-crane-lake', model='GLM-5.4', group='GLM-5.4', harness='DeepSeek Harness',
         variant='', title='crane-lake', prompt='bronze-grass-at-crane-lake', session='e8f78b7f-d87c-408c-921a-a6e3e0eb10c4',
         followups=2, date='26 Nov 2026', build_min=107, kb=772,
         blurb='1 h 23 m first pass, then 2 follow-ups — 1 h 47 m of working time.'),
    dict(rel='HungerG/bronze-grass-at-crane-lake.html', slug='hungerg-bronze-grass-at-crane-lake', model='HungerG', group='HungerG', harness='DeepSeek Harness',
         variant='', title='bronze-grass-at-crane-lake', prompt='bronze-grass-at-crane-lake', session='2fee07b7-2c96-45b9-b00f-10cec6b78b0c',
         followups=4, date='26 Nov 2026', build_min=171, kb=738,
         blurb='49 minutes first pass, then 4 follow-ups — 2 h 51 m of working time.'),
    dict(rel='Hy4 Flash/BRONZE_GRASS_AT_CRANE_LAKE.html', slug='hy4-flash-api-bronze-grass-at-crane-lake', model='Hy4 Flash - API', group='Hy4 Flash - API', harness='DeepSeek Harness',
         variant='', title='BRONZE_GRASS_AT_CRANE_LAKE', prompt='bronze-grass-at-crane-lake', session='33d3cffa-7ce0-4451-9907-fc3a7d4a249a',
         followups=5, date='26 Nov 2026', build_min=97, kb=659,
         blurb='30 minutes first pass, then 5 follow-ups — 1 h 37 m of working time.'),
    dict(rel='Inkling-2-Mini/THE-BRONZE-GRASS-AT-CRANE-LAKE.html', slug='inkling-2-mini-the-bronze-grass-at-crane-lake', model='Inkling-2-Mini', group='Inkling-2-Mini', harness='DeepSeek Harness',
         variant='', title='THE-BRONZE-GRASS-AT-CRANE-LAKE', prompt='bronze-grass-at-crane-lake', session='4115595f-3b28-4cf0-a989-7bb42758389e',
         followups=2, date='26 Nov 2026', build_min=212, kb=671,
         blurb='1 h 56 m first pass, then 2 follow-ups — 3 h 32 m of working time.'),
    dict(rel='Qwen 4 Max/bronze-grass-crane-lake.html', slug='qwen-4-max-bronze-grass-crane-lake', model='Qwen 4 Max', group='Qwen 4 Max', harness='DeepSeek Harness',
         variant='', title='bronze-grass-crane-lake', prompt='bronze-grass-at-crane-lake', session='8f1229ff-2be4-433c-bea4-199c693ef3b9',
         followups=4, date='26 Nov 2026', build_min=100, kb=679,
         blurb='1 h 5 m first pass, then 4 follow-ups — 1 h 40 m of working time.'),
    dict(rel='GLM-5.4/cable-forest.html', slug='glm-5-4-cable-forest', model='GLM-5.4', group='GLM-5.4', harness='DeepSeek Harness',
         variant='', title='cable-forest', prompt='cable-cars-of-the-cloud-forest', session='70c9dbab-0359-4320-a7f2-21b11a5ee71b',
         followups=3, date='27 Nov 2026', build_min=198, kb=855,
         blurb='1 h 57 m first pass, then 3 follow-ups — 3 h 18 m of working time.'),
    dict(rel='HungerG/cable-cars.html', slug='hungerg-cable-cars', model='HungerG', group='HungerG', harness='DeepSeek Harness',
         variant='', title='cable-cars', prompt='cable-cars-of-the-cloud-forest', session='79614aa4-301b-444a-b932-f4062d6865ab',
         followups=5, date='27 Nov 2026', build_min=152, kb=802,
         blurb='1 h 17 m first pass, then 5 follow-ups — 2 h 32 m of working time.'),
    dict(rel='Hy4 Flash/CABLE_CARS_OF_THE_CLOUD_FOREST.html', slug='hy4-flash-api-cable-cars-of-the-cloud-forest', model='Hy4 Flash - API', group='Hy4 Flash - API', harness='DeepSeek Harness',
         variant='', title='CABLE_CARS_OF_THE_CLOUD_FOREST', prompt='cable-cars-of-the-cloud-forest', session='bf9b754d-bcca-44cd-b5e3-13cfb592ce39',
         followups=6, date='27 Nov 2026', build_min=86, kb=641,
         blurb='25 minutes first pass, then 6 follow-ups — 1 h 26 m of working time.'),
    dict(rel='Inkling-2-Mini/THE-CABLE-CARS-OF-THE-CLOUD-FOREST.html', slug='inkling-2-mini-the-cable-cars-of-the-cloud-forest', model='Inkling-2-Mini', group='Inkling-2-Mini', harness='DeepSeek Harness',
         variant='', title='THE-CABLE-CARS-OF-THE-CLOUD-FOREST', prompt='cable-cars-of-the-cloud-forest', session='5dc4ef2e-c77d-4ce0-915a-ce1c1348a225',
         followups=1, date='27 Nov 2026', build_min=484, kb=665,
         blurb='6 h 33 m first pass, then 1 follow-up — 8 h 4 m of working time.'),
    dict(rel='Qwen 4 Max/cloud-forest-cableway.html', slug='qwen-4-max-cloud-forest-cableway', model='Qwen 4 Max', group='Qwen 4 Max', harness='DeepSeek Harness',
         variant='', title='cloud-forest-cableway', prompt='cable-cars-of-the-cloud-forest', session='de101b67-9ac4-4268-ac04-c7e6994b7896',
         followups=5, date='27 Nov 2026', build_min=106, kb=697,
         blurb='56 minutes first pass, then 5 follow-ups — 1 h 46 m of working time.'),
    dict(rel='DeepSeek-V4.1-Flash-1017/cable-cars-of-the-cloud-forest.html', slug='deepseek-v4-1-flash-cable-cars-of-the-cloud-forest', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='DeepSeek Harness',
         variant='', title='cable-cars-of-the-cloud-forest', prompt='cable-cars-of-the-cloud-forest', session='e0eeb4f9-de48-43b0-b70f-2783c67e2df5',
         followups=28, date='28 Nov 2026', build_min=269, kb=952,
         blurb='48 minutes first pass, then 28 follow-ups — 4 h 29 m of working time.'),
    dict(rel='Ling-3.2-Air Maya L/herons.html', slug='ling-3-2-air-maya-l-herons', model='Ling-3.2-Air', group='Ling-3.2-Air', harness='DeepSeek Harness',
         variant='Maya L', title='herons', prompt='herons', session='2abb258d-2811-42af-8dc8-365aea1e01f0',
         followups=0, date='28 Nov 2026', build_min=141, kb=1347,
         blurb='One pass, 2 h 23 m.'),
    dict(rel='Ling-3.2-Air Maya L/pagoda.html', slug='ling-3-2-air-maya-l-pagoda', model='Ling-3.2-Air', group='Ling-3.2-Air', harness='DeepSeek Harness',
         variant='Maya L', title='THE PAGODA', prompt='the-pagoda', session='89f45eea-6ddb-413d-b689-beca230287b1',
         followups=0, date='28 Nov 2026', build_min=175, kb=1349,
         blurb='One pass, 2 h 55 m.'),
    dict(rel='DeepSeek-V4.1-Flash-1017/herons-of-the-hollow-fen.html', slug='deepseek-v4-1-flash-herons-of-the-hollow-fen', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='DeepSeek Harness',
         variant='', title='herons-of-the-hollow-fen', prompt='herons-of-the-hollow-fen', session='ec2206e2-114a-4b77-8045-1f84c2260c70',
         followups=2, date='28 Nov 2026', build_min=149, kb=990,
         blurb='1 h 10 m first pass, then 2 follow-ups — 2 h 29 m of working time.'),
    dict(rel='GLM-5.4/herons-fen.html', slug='glm-5-4-herons-fen', model='GLM-5.4', group='GLM-5.4', harness='DeepSeek Harness',
         variant='', title='herons-fen', prompt='herons-of-the-hollow-fen', session='606dfd21-08a1-488a-a067-f81bc5318ce8',
         followups=3, date='28 Nov 2026', build_min=101, kb=859,
         blurb='1 h 11 m first pass, then 3 follow-ups — 1 h 41 m of working time.'),
    dict(rel='HungerG/herons-of-the-hollow-fen.html', slug='hungerg-herons-of-the-hollow-fen', model='HungerG', group='HungerG', harness='DeepSeek Harness',
         variant='', title='herons-of-the-hollow-fen', prompt='herons-of-the-hollow-fen', session='302e37de-ed95-4a35-bc29-15ce786e09b6',
         followups=3, date='28 Nov 2026', build_min=101, kb=742,
         blurb='57 minutes first pass, then 3 follow-ups — 1 h 41 m of working time.'),
    dict(rel='Qwen 4 Max/herons-of-the-hollow-fen.html', slug='qwen-4-max-herons-of-the-hollow-fen', model='Qwen 4 Max', group='Qwen 4 Max', harness='DeepSeek Harness',
         variant='', title='herons-of-the-hollow-fen', prompt='herons-of-the-hollow-fen', session='45a0f077-d3ce-4a74-9fda-393202772f60',
         followups=4, date='28 Nov 2026', build_min=63, kb=709,
         blurb='19 minutes first pass, then 4 follow-ups — 1 h 3 m of working time.'),
    dict(rel='DeepSeek-V4.1-Flash-1017/the-circus-on-the-water-meadows.html', slug='deepseek-v4-1-flash-the-circus-on-the-water-meadows', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='DeepSeek Harness',
         variant='', title='the-circus-on-the-water-meadows', prompt='the-circus-on-the-water-meadows', session='ce5c5304-594c-4775-89fd-2780a48ba568',
         followups=0, date='29 Nov 2026', build_min=30, kb=987,
         blurb='One pass, 30 minutes.'),
    dict(rel='GLM-5.4/circus-water-meadows.html', slug='glm-5-4-circus-water-meadows', model='GLM-5.4', group='GLM-5.4', harness='DeepSeek Harness',
         variant='', title='circus-water-meadows', prompt='the-circus-on-the-water-meadows', session='e0148a13-c12f-4209-b64d-88b53d3ba6f3',
         followups=0, date='29 Nov 2026', build_min=90, kb=862,
         blurb='One pass, 1 h 30 m.'),
    dict(rel='HungerG/circus-water-meadows.html', slug='hungerg-circus-water-meadows', model='HungerG', group='HungerG', harness='DeepSeek Harness',
         variant='', title='circus-water-meadows', prompt='the-circus-on-the-water-meadows', session='48e9286f-eaeb-479f-975c-0a59400049e7',
         followups=1, date='29 Nov 2026', build_min=75, kb=839,
         blurb='6 minutes first pass, then 1 follow-up — 1 h 15 m of working time.'),
    dict(rel='Ling-3.2-Air Maya L/circus.html', slug='ling-3-2-air-maya-l-circus', model='Ling-3.2-Air', group='Ling-3.2-Air', harness='DeepSeek Harness',
         variant='Maya L', title='circus', prompt='the-circus-on-the-water-meadows', session='9bb2f2b3-15b1-40e6-8528-9277498281dd',
         followups=1, date='29 Nov 2026', build_min=189, kb=1369,
         blurb='3 h 9 m first pass, then 1 follow-up — 3 h 9 m of working time.'),
    dict(rel='Qwen 4 Max/circus-on-the-water-meadows.html', slug='qwen-4-max-circus-on-the-water-meadows', model='Qwen 4 Max', group='Qwen 4 Max', harness='DeepSeek Harness',
         variant='', title='circus-on-the-water-meadows', prompt='the-circus-on-the-water-meadows', session='a74a4a26-a69d-4db3-82c5-672c5b653d3f',
         followups=0, date='29 Nov 2026', build_min=33, kb=728,
         blurb='One pass, 33 minutes.'),
    dict(rel='DeepSeek-V4.1-Flash-1017/coffee-tree-island.html', slug='deepseek-v4-1-flash-coffee-tree-island', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='DeepSeek Harness',
         variant='', title='The Coffee Tree', prompt='coffee-shop-tiny-world', session='07742d3c-f5de-4a4b-b4a6-3df69a68e38a',
         followups=2, date='29 Nov 2026', build_min=68, kb=895,
         blurb='53 minutes first pass, then 2 follow-ups — 1 h 8 m of working time.'),
    dict(rel='GLM-5.4/coffee-shop-tiny-world.html', slug='glm-5-4-coffee-shop-tiny-world', model='GLM-5.4', group='GLM-5.4', harness='DeepSeek Harness',
         variant='', title='coffee-shop-tiny-world', prompt='coffee-shop-tiny-world', session='ec43e632-1dff-44b5-8839-18962140d5af',
         followups=3, date='29 Nov 2026', build_min=93, kb=750,
         blurb='37 minutes first pass, then 3 follow-ups — 1 h 33 m of working time.'),
    dict(rel='Ling-3.2-Air Maya L/coffee.html', slug='ling-3-2-air-maya-l-coffee', model='Ling-3.2-Air', group='Ling-3.2-Air', harness='DeepSeek Harness',
         variant='Maya L', title='coffee', prompt='coffee-shop-tiny-world', session='06b0db69-908f-4443-a450-42ab1c7cdea9',
         followups=1, date='29 Nov 2026', build_min=78, kb=1341,
         blurb='1 h 17 m first pass, then 1 follow-up — 1 h 18 m of working time.'),
    dict(rel='Qwen 4 Max/tinyworld.html', slug='qwen-4-max-tinyworld', model='Qwen 4 Max', group='Qwen 4 Max', harness='DeepSeek Harness',
         variant='', title='tinyworld', prompt='coffee-shop-tiny-world', session='3f7f316b-1629-416a-a94a-735c2e29b6a8',
         followups=3, date='29 Nov 2026', build_min=26, kb=698,
         blurb='Under a minute first pass, then 3 follow-ups — 26 minutes of working time.'),
    dict(rel='DeepSeek-V4.1-Flash-1017/local-fruit-tiny-world.html', slug='deepseek-v4-1-flash-local-fruit-tiny-world', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='DeepSeek Harness',
         variant='', title='Local Fruit', prompt='local-fruit-tiny-world', session='4ace8541-1c7c-4b7e-9ec3-c860a21084b6',
         followups=3, date='29 Nov 2026', build_min=87, kb=853,
         blurb='4 h 38 m first pass, then 3 follow-ups — 1 h 27 m of working time.'),
    dict(rel='GLM-5.4/fruit-stall-tiny-world.html', slug='glm-5-4-fruit-stall-tiny-world', model='GLM-5.4', group='GLM-5.4', harness='DeepSeek Harness',
         variant='', title='Local Fruit', prompt='local-fruit-tiny-world', session='73395d42-5092-4876-b539-dd6f3e3634a4',
         followups=2, date='29 Nov 2026', build_min=48, kb=763,
         blurb='6 h 49 m first pass, then 2 follow-ups — 48 minutes of working time.'),
    dict(rel='Ling-3.2-Air Maya L/local-fruit-world.html', slug='ling-3-2-air-maya-l-local-fruit-world', model='Ling-3.2-Air', group='Ling-3.2-Air', harness='DeepSeek Harness',
         variant='Maya L', title='Local Fruit', prompt='local-fruit-tiny-world', session='f14a3eeb-f468-47c1-8ce4-af913d55df22',
         followups=1, date='29 Nov 2026', build_min=324, kb=916,
         blurb='10 h 25 m first pass, then 1 follow-up — 5 h 24 m of working time.'),
    dict(rel='Qwen 4 Max/tiny-fruit-world.html', slug='qwen-4-max-tiny-fruit-world', model='Qwen 4 Max', group='Qwen 4 Max', harness='DeepSeek Harness',
         variant='', title='Local Fruit', prompt='local-fruit-tiny-world', session='aa5dd403-5573-4a63-b3b1-01b5819fee7f',
         followups=3, date='29 Nov 2026', build_min=23, kb=638,
         blurb='12 minutes first pass, then 3 follow-ups — 23 minutes of working time.'),
    dict(rel='Ling-3.2-Air Maya L/index.html', slug='ling-3-2-air-maya-l-index', model='Ling-3.2-Air', group='Ling-3.2-Air', harness='DeepSeek Harness',
         variant='Maya L', title='Cable Cars of the Cloud Forest', prompt='cable-cars-of-the-cloud-forest', session='7bab66b2-c3a5-47bf-84e9-bf4f130ca698',
         followups=5, date='28 Nov 2026', build_min=845, kb=741,
         blurb='3 h 55 m first pass, then 5 follow-ups — 14 h 5 m of working time.'),
    dict(rel='Qwen 4 Max/daisybank-skipping-rope.html', slug='qwen-4-max-daisybank-skipping-rope', model='Qwen 4 Max', group='Qwen 4 Max', harness='DeepSeek Harness',
         variant='', title='Skipping Rope at Daisybank School', prompt='daisybank-skipping-rope', session='d7f5843e-1bf0-43bf-8fbb-c4d32129eff1',
         followups=0, date='30 Nov 2026', build_min=18, kb=647,
         blurb='One pass, 18 minutes.'),
    dict(rel='Qwen 4 Max/the-roofless-priory.html', slug='qwen-4-max-the-roofless-priory', model='Qwen 4 Max', group='Qwen 4 Max', harness='DeepSeek Harness',
         variant='', title='Bell Practice at the Roofless Priory', prompt='the-roofless-priory', session='01c9e34f-529b-41d2-86a1-fb15f818da5c',
         followups=0, date='30 Nov 2026', build_min=30, kb=652,
         blurb='One pass, 30 minutes.'),
    dict(rel='Qwen 4 Max/the-sledge-track.html', slug='qwen-4-max-the-sledge-track', model='Qwen 4 Max', group='Qwen 4 Max', harness='DeepSeek Harness',
         variant='', title='The Sledge Track at Birch Fold', prompt='the-sledge-track', session='15714b41-5c40-4466-9d93-b210fe8ab2ef',
         followups=0, date='30 Nov 2026', build_min=38, kb=633,
         blurb='One pass, 38 minutes.'),
    dict(rel='DeepSeek-V4.1-Flash-1017/bell-practice-at-the-roofless-priory.html', slug='deepseek-v4-1-flash-bell-practice-at-the-roofless-priory', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='DeepSeek Harness',
         variant='', title='Bell Practice at the Roofless Priory', prompt='the-roofless-priory', session='1ffdc1d0-82ed-4ef7-9dc9-18701f352aab',
         followups=1, date='30 Nov 2026', build_min=58, kb=834,
         blurb='55 minutes first pass, then 1 follow-up — 58 minutes of working time.'),
    dict(rel='DeepSeek-V4.1-Flash-1017/steam-under-the-chestnuts.html', slug='deepseek-v4-1-flash-steam-under-the-chestnuts', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='DeepSeek Harness',
         variant='', title='Steam Under the Chestnuts', prompt='steam-under-the-chestnuts', session='9254827a-b1bd-45d5-b579-d2ad94efb887',
         followups=0, date='30 Nov 2026', build_min=62, kb=867,
         blurb='One pass, 1 h 2 m.'),
    dict(rel='DeepSeek-V4.1-Flash-1017/sunday-at-the-tether-boat-pond.html', slug='deepseek-v4-1-flash-sunday-at-the-tether-boat-pond', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='DeepSeek Harness',
         variant='', title='Sunday at the Tether Boat Pond', prompt='sunday-at-the-tether-boat-pond', session='da49fde2-72d4-4b57-8422-21537f85d5ab',
         followups=0, date='30 Nov 2026', build_min=55, kb=801,
         blurb='One pass, 55 minutes.'),
    dict(rel='DeepSeek-V4.1-Flash-1017/the-sledge-track-at-birch-fold.html', slug='deepseek-v4-1-flash-the-sledge-track-at-birch-fold', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='DeepSeek Harness',
         variant='', title='The Sledge Track at Birch Fold', prompt='the-sledge-track', session='8f0a86a0-2c57-4e60-a01a-efe925b6c564',
         followups=1, date='30 Nov 2026', build_min=98, kb=820,
         blurb='1 h 24 m first pass, then 1 follow-up — 1 h 38 m of working time.'),
    dict(rel='GLM-5.4/bell-priory.html', slug='glm-5-4-bell-priory', model='GLM-5.4', group='GLM-5.4', harness='DeepSeek Harness',
         variant='', title='Bell Practice at the Roofless Priory', prompt='the-roofless-priory', session='c26f3c7c-4c3c-47bd-843e-847b354732e8',
         followups=0, date='30 Nov 2026', build_min=108, kb=800,
         blurb='One pass, 1 h 48 m.'),
    dict(rel='GLM-5.4/sledge-track-at-birch-fold.html', slug='glm-5-4-sledge-track-at-birch-fold', model='GLM-5.4', group='GLM-5.4', harness='DeepSeek Harness',
         variant='', title='The Sledge Track at Birch Fold', prompt='the-sledge-track', session='bca945d0-e272-4e02-8de6-d267f49e10f5',
         followups=0, date='30 Nov 2026', build_min=92, kb=778,
         blurb='One pass, 1 h 32 m.'),
    dict(rel='GLM-5.4/steam-under-the-chestnuts.html', slug='glm-5-4-steam-under-the-chestnuts', model='GLM-5.4', group='GLM-5.4', harness='DeepSeek Harness',
         variant='', title='Steam Under the Chestnuts', prompt='steam-under-the-chestnuts', session='a05749a3-4460-4e42-938e-a2e56b30c748',
         followups=0, date='30 Nov 2026', build_min=111, kb=817,
         blurb='One pass, 1 h 51 m.'),
    dict(rel='GLM-5.4/tether-boat-pond.html', slug='glm-5-4-tether-boat-pond', model='GLM-5.4', group='GLM-5.4', harness='DeepSeek Harness',
         variant='', title='Sunday at the Tether Boat Pond', prompt='sunday-at-the-tether-boat-pond', session='9005e095-1527-4162-8b31-334aa1133b15',
         followups=0, date='30 Nov 2026', build_min=55, kb=781,
         blurb='One pass, 55 minutes.'),
    dict(rel='Ling-3.2-Air Maya L/sledge-track.html', slug='ling-3-2-air-maya-l-sledge-track', model='Ling-3.2-Air', group='Ling-3.2-Air', harness='DeepSeek Harness',
         variant='Maya L', title='The Sledge Track at Birch Fold', prompt='the-sledge-track', session='e17528d2-b83e-4432-8be6-7395f961a546',
         followups=1, date='30 Nov 2026', build_min=200, kb=947,
         blurb='0 minutes first pass, then 1 follow-up — 3 h 20 m of working time.'),
    dict(rel='Qwen 4 Max/tether-boat-pond.html', slug='qwen-4-max-tether-boat-pond', model='Qwen 4 Max', group='Qwen 4 Max', harness='DeepSeek Harness',
         variant='', title='Sunday at the Tether Boat Pond', prompt='sunday-at-the-tether-boat-pond', session='36c56264-85ae-46a8-a6c0-a56f19f93393',
         followups=0, date='30 Nov 2026', build_min=17, kb=651,
         blurb='One pass, 17 minutes.'),
    dict(rel='DeepSeek-V4.1-Flash-1017/tea-at-the-canoe-bivouac.html', slug='deepseek-v4-1-tea-at-the-canoe-bivouac', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='DeepSeek Harness',
         variant='', title='Tea at the Canoe Bivouac', prompt='tea-at-the-canoe-bivouac', session='c8db87a8-5787-4707-8671-9a4c9e07d8de',
         followups=0, date='01 Dec 2026', build_min=50, kb=855,
         blurb='One pass, 50 minutes.'),
    dict(rel='GLM-5.4/canoe-bivouac.html', slug='glm-5-4-canoe-bivouac', model='GLM-5.4', group='GLM-5.4', harness='DeepSeek Harness',
         variant='', title='Tea at the Canoe Bivouac', prompt='tea-at-the-canoe-bivouac', session='1fa2bb43-9e41-45b1-892b-9f052a81a59c',
         followups=0, date='01 Dec 2026', build_min=64, kb=812,
         blurb='One pass, 1 h 4 m.'),
    dict(rel='DeepSeek-V4.1-Flash-1017/bakery-blind-DeepSeek-V4.1-Flash-1017.html', slug='deepseek-v4-1-flash-bakery-blind', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='DeepSeek Harness',
         variant='', title='The Bakery Blind — Market Street', prompt='bakery-blind-deepseek-v4-1-flash-1017', session='1c85a0b8-bfca-4f78-b649-2b3d2432f835',
         followups=0, date='01 Dec 2026', build_min=92, kb=816,
         blurb='One pass, 1 h 32 m.'),
    dict(rel='DeepSeek-V4.1-Flash-1017/the-adelie-highway.html', slug='deepseek-v4-1-flash-the-adelie-highway', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='DeepSeek Harness',
         variant='', title='The Adélie Highway', prompt='the-adelie-highway', session='30fa49c0-53e4-4c3c-8b3e-5d0cb39db240',
         followups=37, date='01 Dec 2026', build_min=185, kb=852,
         blurb='1 h 9 m first pass, then 37 follow-ups — 3 h 5 m of working time.'),
    
    dict(rel='GLM-5.4/adelie-highway.html', slug='glm-5-4-adelie-highway', model='GLM-5.4', group='GLM-5.4', harness='DeepSeek Harness',
         variant='', title='The Adélie Highway', prompt='the-adelie-highway', session='9d2a9cff-e7e1-42db-aff3-ffb35504bdc9',
         followups=1, date='01 Dec 2026', build_min=93, kb=783,
         blurb='1 h 6 m first pass, then 1 follow-up — 1 h 33 m of working time.'),
    dict(rel='GLM-5.4/bakery-blind-market-street.html', slug='glm-5-4-bakery-blind-market-street', model='GLM-5.4', group='GLM-5.4', harness='DeepSeek Harness',
         variant='', title='The Bakery Blind on Market Street', prompt='bakery-blind-deepseek-v4-1-flash-1017', session='55743db9-0de3-4d1c-be64-72309b11236c',
         followups=0, date='01 Dec 2026', build_min=99, kb=768,
         blurb='One pass, 1 h 39 m.'),
    dict(rel='Ling-3.2-Air Maya L/Adelie-Highway.html', slug='ling-3-2-air-maya-l-adelie-highway', model='Ling-3.2-Air', group='Ling-3.2-Air', harness='DeepSeek Harness',
         variant='Maya L', title='The Adélie Highway — Antarctic Coast', prompt='the-adelie-highway', session='9af0fb07-4ce7-41a3-b03c-83eec4aa7058',
         followups=1, date='01 Dec 2026', build_min=133, kb=1313,
         blurb='2 h 9 m first pass, then 1 follow-up — 2 h 13 m of working time.'),
    dict(rel='Ling-3.2-Air Maya L/canoe-bivouac.html', slug='ling-3-2-air-maya-l-canoe-bivouac', model='Ling-3.2-Air', group='Ling-3.2-Air', harness='DeepSeek Harness',
         variant='Maya L', title='Tea at the Canoe Bivouac', prompt='tea-at-the-canoe-bivouac', session='38a57554-4d00-4f27-a373-83b64ba3a8ba',
         followups=1, date='01 Dec 2026', build_min=254, kb=645,
         blurb='4 h 14 m first pass, then 1 follow-up — 4 h 14 m of working time.'),
    dict(rel='DeepSeek-V4.1-Flash-1017/camera-obscura-on-the-promenade.html', slug='deepseek-v4-1-flash-camera-obscura-on-the-promenade', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='DeepSeek Harness',
         variant='', title='camera-obscura-on-the-promenade', prompt='camera-obscura-on-the-promenade', session='77f3c65c-07d1-4eee-ad67-74035ab2216e',
         followups=0, date='02 Dec 2026', build_min=92, kb=792,
         blurb='One pass, 1 h 32 m.'),
    dict(rel='DeepSeek-V4.1-Flash-1017/the-sardine-cathedral.html', slug='deepseek-v4-1-flash-the-sardine-cathedral', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='DeepSeek Harness',
         variant='', title='the-sardine-cathedral', prompt='the-sardine-cathedral', session='b274b72a-8e6e-438a-962d-dab5193bfe1c',
         followups=0, date='02 Dec 2026', build_min=79, kb=845,
         blurb='One pass, 1 h 19 m.'),
    dict(rel='Step 5/Skipping Rope at Daisybank School.html', slug='step-5-skipping-rope-at-daisybank-school', model='Step 5', group='Step 5', harness='DeepSeek Harness',
         variant='', title='Skipping Rope at Daisybank School', prompt='daisybank-skipping-rope', session='615a553f-9af5-470a-8412-49c251aedda6',
         followups=2, date='02 Dec 2026', build_min=28, kb=702,
         blurb='18 minutes first pass, then 2 follow-ups — 28 minutes of working time.'),
    dict(rel='Step 5/Sunday at the Tether Boat Pond.html', slug='step-5-sunday-at-the-tether-boat-pond', model='Step 5', group='Step 5', harness='DeepSeek Harness',
         variant='', title='Sunday at the Tether Boat Pond', prompt='sunday-at-the-tether-boat-pond', session='7b921a51-2faa-406e-af10-7fdbb5792ce7',
         followups=1, date='02 Dec 2026', build_min=15, kb=705,
         blurb='10 minutes first pass, then 1 follow-up — 15 minutes of working time.'),
    dict(rel='Step 5/Tea at the Canoe Bivouac.html', slug='step-5-tea-at-the-canoe-bivouac', model='Step 5', group='Step 5', harness='DeepSeek Harness',
         variant='', title='Tea at the Canoe Bivouac', prompt='tea-at-the-canoe-bivouac', session='12439d43-4cd5-4457-80d3-2caeb7b9bcf6',
         followups=2, date='02 Dec 2026', build_min=48, kb=715,
         blurb='18 minutes first pass, then 2 follow-ups — 48 minutes of working time.'),
    dict(rel='Step 5/The Bakery Blind on Market Street.html', slug='step-5-the-bakery-blind-on-market-street', model='Step 5', group='Step 5', harness='DeepSeek Harness',
         variant='', title='The Bakery Blind on Market Street', prompt='bakery-blind-deepseek-v4-1-flash-1017', session='1b681c2e-95b0-451a-9c4a-d7d98ca9e61f',
         followups=3, date='02 Dec 2026', build_min=55, kb=707,
         blurb='25 minutes first pass, then 3 follow-ups — 55 minutes of working time.'),
    dict(rel='Step 5/The Barrel Organ at Chestnut Square.html', slug='step-5-the-barrel-organ-at-chestnut-square', model='Step 5', group='Step 5', harness='DeepSeek Harness',
         variant='', title='The Barrel Organ at Chestnut Square', prompt='the-barrel-organ-at-chestnut-square', session='4b498769-3769-4654-b407-43e7671e0c86',
         followups=3, date='02 Dec 2026', build_min=19, kb=702,
         blurb='10 minutes first pass, then 3 follow-ups — 19 minutes of working time.'),
    dict(rel='Step 5/The Camera Obscura on the Promenade.html', slug='step-5-the-camera-obscura-on-the-promenade', model='Step 5', group='Step 5', harness='DeepSeek Harness',
         variant='', title='The Camera Obscura on the Promenade', prompt='camera-obscura-on-the-promenade', session='90796430-da2e-4b48-864f-2b054545d7fc',
         followups=0, date='02 Dec 2026', build_min=15, kb=697,
         blurb='One pass, 15 minutes.'),
    dict(rel='Step 5/The Pagoda — Sky Temple.html', slug='step-5-the-pagoda-sky-temple', model='Step 5', group='Step 5', harness='DeepSeek Harness',
         variant='', title='The Pagoda — Sky Temple', prompt='the-pagoda', session='9425e18e-ecf4-4a44-ac02-ca95aa502430',
         followups=3, date='02 Dec 2026', build_min=52, kb=723,
         blurb='24 minutes first pass, then 3 follow-ups — 52 minutes of working time.'),
    dict(rel='Step 5/The Roofless Priory.html', slug='step-5-bell-practice-at-the-roofless-priory', model='Step 5', group='Step 5', harness='DeepSeek Harness',
         variant='', title='Bell Practice at the Roofless Priory', prompt='the-roofless-priory', session='ab7cc847-9a28-4fb0-be1c-70c23d602169',
         followups=1, date='02 Dec 2026', build_min=25, kb=706,
         blurb='One pass, 25 minutes.'),
    dict(rel='Step 5/The Sardine Cathedral.html', slug='step-5-the-sardine-cathedral', model='Step 5', group='Step 5', harness='DeepSeek Harness',
         variant='', title='The Sardine Cathedral', prompt='the-sardine-cathedral', session='c56f68b7-04c7-46d1-8009-8fe34b566fa8',
         followups=1, date='02 Dec 2026', build_min=22, kb=700,
         blurb='22 minutes first pass, then 1 follow-up — 22 minutes of working time.'),
    dict(rel='DeepSeek-V4.1-Flash-1017/big-ben-at-westminster.html', slug='deepseek-v4-1-flash-big-ben-at-westminster', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='DeepSeek Harness',
         variant='', title='Big Ben at Westminster', prompt='big-ben-westminster', session='7d40ae44-be20-4710-b1bd-e66ad0f57e8b',
         followups=0, date='04 Dec 2026', build_min=63, kb=796,
         blurb='One pass, 1 h 3 m.'),
    dict(rel='DeepSeek-V4.1-Flash-1017/christ-the-redeemer-v1.html', slug='deepseek-v4-1-flash-christ-the-redeemer-v1', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='DeepSeek Harness',
         variant='', title='Christ the Redeemer (v1)', prompt='christ-the-redeemer', session='02cecc0a-bd92-4e67-9cdd-b504656831d1',
         followups=0, date='03 Dec 2026', build_min=108, kb=817,
         blurb='One pass, 1 h 48 m.'),
    dict(rel='DeepSeek-V4.1-Flash-1017/christ-the-redeemer.html', slug='deepseek-v4-1-flash-christ-the-redeemer', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='DeepSeek Harness',
         variant='', title='Christ the Redeemer', prompt='christ-the-redeemer', session='02cecc0a-bd92-4e67-9cdd-b504656831d1',
         followups=0, date='04 Dec 2026', build_min=108, kb=838,
         blurb='One pass, 1 h 48 m.'),
    dict(rel='DeepSeek-V4.1-Flash-1017/eiffel-tower-champ-de-mars.html', slug='deepseek-v4-1-flash-eiffel-tower-champ-de-mars', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='DeepSeek Harness',
         variant='', title='The Eiffel Tower — Champ de Mars', prompt='eiffel-tower-champ-de-mars', session='f2b9e131-6a64-4c2c-b1c0-f07fedd4a986',
         followups=0, date='03 Dec 2026', build_min=44, kb=790,
         blurb='One pass, 44 minutes.'),
    dict(rel='Inkling-2-Mini/THE-BIG-BEN.html', slug='inkling-2-mini-the-big-ben', model='Inkling-2-Mini', group='Inkling-2-Mini', harness='DeepSeek Harness',
         variant='', title='Big Ben', prompt='big-ben-westminster', session='2285463b-2eff-41c7-84e4-d0fe3f8a873c',
         followups=3, date='03 Dec 2026', build_min=258, kb=650,
         blurb='2 h 22 m first pass, then 3 follow-ups — 4 h 18 m of working time.'),
    dict(rel='Inkling-2-Mini/THE-CHRIST-THE-REDEEMER.html', slug='inkling-2-mini-the-christ-the-redeemer', model='Inkling-2-Mini', group='Inkling-2-Mini', harness='DeepSeek Harness',
         variant='', title='Christ the Redeemer', prompt='christ-the-redeemer', session='5d13317f-b613-40f7-8407-17feeb522463',
         followups=3, date='03 Dec 2026', build_min=158, kb=648,
         blurb='2 h 7 m first pass, then 3 follow-ups — 2 h 38 m of working time.'),
    dict(rel='Inkling-2-Mini/THE-EIFFEL-TOWER.html', slug='inkling-2-mini-the-eiffel-tower', model='Inkling-2-Mini', group='Inkling-2-Mini', harness='DeepSeek Harness',
         variant='', title='The Eiffel Tower', prompt='eiffel-tower-champ-de-mars', session='70308fa7-6775-4a28-bc0e-420f8bfb939d',
         followups=0, date='03 Dec 2026', build_min=85, kb=644,
         blurb='One pass, 1 h 25 m.'),
    dict(rel='Minimax M4/christ-the-redeemer.html', slug='minimax-m4-christ-the-redeemer', model='MiniMax M4', group='MiniMax M4', harness='DeepSeek Harness',
         variant='', title='Christ the Redeemer', prompt='christ-the-redeemer', session='2b085448-75da-475e-9f3f-9e64f62a8345',
         followups=0, date='04 Dec 2026', build_min=66, kb=887,
         blurb='One pass, 1 h 6 m.'),
    
    dict(rel='Qwen 4 Max/eiffel-tower.html', slug='qwen-4-max-eiffel-tower', model='Qwen 4 Max', group='Qwen 4 Max', harness='DeepSeek Harness',
         variant='', title='The Eiffel Tower', prompt='eiffel-tower-champ-de-mars', session='5e07d70e-d6d0-4956-99d0-0ebaeaf51df0',
         followups=1, date='03 Dec 2026', build_min=31, kb=672,
         blurb='23 minutes first pass, then 1 follow-up — 31 minutes of working time.'),
    dict(rel='Step 5/The Eiffel Tower — Paris in Miniature.html', slug='step-5-the-eiffel-tower-paris-in-miniature', model='Step 5', group='Step 5', harness='DeepSeek Harness',
         variant='', title='The Eiffel Tower — Paris in Miniature', prompt='eiffel-tower-champ-de-mars', session='d6af4ce7-05c0-4484-8da3-81ac8a424350',
         followups=1, date='03 Dec 2026', build_min=26, kb=695,
         blurb='13 minutes first pass, then 1 follow-up — 26 minutes of working time.'),
    dict(rel='DeepSeek-V4.1-Flash-1017/burj-khalifa.html', slug='deepseek-v4-1-flash-burj-khalifa', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='DeepSeek Harness',
         variant='', title='Burj Khalifa — Downtown Dubai', prompt='burj-khalifa', session='42526791-4af3-4007-a832-768b28514c2b',
         followups=1, date='04 Dec 2026', build_min=118, kb=930,
         blurb='1 h 34 m first pass, then 1 follow-up — 1 h 58 m of working time.'),
    dict(rel='DeepSeek-V4.1-Flash-1017/great-wall-of-china.html', slug='deepseek-v4-1-flash-great-wall-of-china', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='DeepSeek Harness',
         variant='', title='Great Wall of China — Mutianyu', prompt='great-wall-of-china', session='6339fb03-8122-4e07-831a-fecadf5c08e3',
         followups=0, date='04 Dec 2026', build_min=86, kb=819,
         blurb='One pass, 1 h 26 m.'),
    dict(rel='DeepSeek-V4.1-Flash-1017/parthenon.html', slug='deepseek-v4-1-flash-parthenon', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='DeepSeek Harness',
         variant='', title='Parthenon — Acropolis, Athens', prompt='parthenon', session='71c6c649-0a7e-4e1e-9335-4f25a7edf67a',
         followups=0, date='04 Dec 2026', build_min=134, kb=931,
         blurb='One pass, 2 h 14 m.'),
    dict(rel='GLM-5.4/burj-khalifa.html', slug='glm-5-4-burj-khalifa', model='GLM-5.4', group='GLM-5.4', harness='DeepSeek Harness',
         variant='', title='Burj Khalifa — Downtown Dubai miniature', prompt='burj-khalifa', session='002cc85e-2830-49cb-ab91-cc72740a3b48',
         followups=0, date='04 Dec 2026', build_min=122, kb=116,
         blurb='One pass, 2 h 2 m.'),
    dict(rel='GLM-5.4/great-wall-mutianyu.html', slug='glm-5-4-great-wall-mutianyu', model='GLM-5.4', group='GLM-5.4', harness='DeepSeek Harness',
         variant='', title='Great Wall of China — Mutianyu', prompt='great-wall-of-china', session='c332fcbd-d9c0-4cc6-9193-3418328d0688',
         followups=0, date='04 Dec 2026', build_min=56, kb=66,
         blurb='One pass, 56 minutes.'),
    dict(rel='GLM-5.4/parthenon.html', slug='glm-5-4-parthenon', model='GLM-5.4', group='GLM-5.4', harness='DeepSeek Harness',
         variant='', title='Parthenon', prompt='parthenon', session='c6d7db53-352a-4540-b15a-870d22d7f258',
         followups=3, date='04 Dec 2026', build_min=113, kb=823,
         blurb='0 minutes first pass, then 3 follow-ups — 1 h 53 m of working time.'),
    dict(rel='GLM-5.4/taj-mahal.html', slug='glm-5-4-taj-mahal', model='GLM-5.4', group='GLM-5.4', harness='DeepSeek Harness',
         variant='', title='Taj Mahal — Agra miniature', prompt='taj-mahal', session='574df7bb-cd0a-4e7b-b7bd-18e15d972495',
         followups=0, date='05 Dec 2026', build_min=126, kb=150,
         blurb='One pass, 2 h 6 m.'),
    dict(rel='Minimax M4/burj-khalifa.html', slug='minimax-m4-burj-khalifa', model='MiniMax M4', group='MiniMax M4', harness='DeepSeek Harness',
         variant='', title='Burj Khalifa — Downtown Dubai', prompt='burj-khalifa', session='902b3865-bd7d-46f9-bd31-53f7db28ff83',
         followups=4, date='04 Dec 2026', build_min=154, kb=967,
         blurb='2 h 33 m first pass, then 4 follow-ups — 2 h 34 m of working time.'),
    dict(rel='Minimax M4/parthenon.html', slug='minimax-m4-parthenon', model='MiniMax M4', group='MiniMax M4', harness='DeepSeek Harness',
         variant='', title='Parthenon', prompt='parthenon', session='e86e7828-3dae-4e88-85bc-1fb3199c5157',
         followups=0, date='04 Dec 2026', build_min=139, kb=957,
         blurb='One pass, 2 h 19 m.'),
    dict(rel='Qwen 4 35B A3B/aircraft-hangar.html', slug='qwen-4-35b-a3b-aircraft-hangar', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='Aircraft Hangar — Control Check', prompt='aircraft-hangar', session='6732b131-6706-4844-814c-1ff27231a02e',
         followups=2, date='05 Dec 2026', build_min=90, kb=672,
         blurb='49 minutes first pass, then 2 follow-ups — 1 h 30 m of working time.'),
    dict(rel='Qwen 4 35B A3B/aquarium-shop.html', slug='qwen-4-35b-a3b-aquarium-shop', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='Aquarium Shop', prompt='aquarium-shop', session='a2d77162-7181-4b21-a7fb-7a3976f00633',
         followups=1, date='05 Dec 2026', build_min=85, kb=712,
         blurb='54 minutes first pass, then 1 follow-up — 1 h 25 m of working time.'),
    dict(rel='Qwen 4 35B A3B/BakeryCounter.html', slug='qwen-4-35b-a3b-bakerycounter', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='Bakery Counter', prompt='bakerycounter', session='710b98b3-7fc3-4bf3-aba6-6d9a07781003',
         followups=0, date='05 Dec 2026', build_min=66, kb=1328,
         blurb='One pass, 1 h 6 m.'),
    dict(rel='Qwen 4 35B A3B/boat-on-the-docks.html', slug='qwen-4-35b-a3b-boat-on-the-docks', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='Boat on the Docks', prompt='boat-on-the-docks', session='2d3eb833-8e7f-4e12-9921-0f954507760e',
         followups=0, date='05 Dec 2026', build_min=55, kb=711,
         blurb='One pass, 55 minutes.'),
    dict(rel='Qwen 4 35B A3B/bowling-alley.html', slug='qwen-4-35b-a3b-bowling-alley', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='Bowling Alley', prompt='bowling-alley', session='d59c5841-541a-4da8-b521-032024bfa604',
         followups=0, date='05 Dec 2026', build_min=34, kb=696,
         blurb='One pass, 34 minutes.'),
    dict(rel='Qwen 4 35B A3B/burj-khalifa.html', slug='qwen-4-35b-a3b-burj-khalifa', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='Burj Khalifa — Downtown Dubai', prompt='burj-khalifa', session='1e5df517-7599-424e-a011-a217e520a9e1',
         followups=1, date='04 Dec 2026', build_min=133, kb=102,
         blurb='1 h 52 m first pass, then 1 follow-up — 2 h 13 m of working time.'),
    dict(rel='Qwen 4 35B A3B/bus-shelter.html', slug='qwen-4-35b-a3b-bus-shelter', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='Bus Shelter', prompt='bus-shelter', session='7b03633a-f07e-4d0b-9845-1b8be22c8727',
         followups=0, date='05 Dec 2026', build_min=66, kb=680,
         blurb='One pass, 1 h 6 m.'),
    dict(rel='Qwen 4 35B A3B/christ-the-redeemer.html', slug='qwen-4-35b-a3b-christ-the-redeemer', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='Christ the Redeemer', prompt='christ-the-redeemer-qwen-4-35b-a3b', session='b73f8971-f2ec-4328-9863-590d9dcd9159',
         followups=0, date='04 Dec 2026', build_min=56, kb=709,
         blurb='One pass, 56 minutes.'),
    dict(rel='Qwen 4 35B A3B/great-wall.html', slug='qwen-4-35b-a3b-great-wall', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='Great Wall of China', prompt='great-wall', session='578ca795-89b0-4764-a34e-200a9bb29201',
         followups=1, date='05 Dec 2026', build_min=184, kb=775,
         blurb='41 minutes first pass, then 1 follow-up — 3 h 4 m of working time.'),
    dict(rel='Qwen 4 35B A3B/parthenon.html', slug='qwen-4-35b-a3b-parthenon', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='Parthenon', prompt='parthenon', session='a15b5255-b4ca-4454-85b9-277a96b64dac',
         followups=1, date='04 Dec 2026', build_min=126, kb=759,
         blurb='2 h first pass, then 1 follow-up — 2 h 6 m of working time.'),
    dict(rel='Qwen 4 35B A3B/priory-bell.html', slug='qwen-4-35b-a3b-priory-bell', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='Bell Practice — the roofless priory', prompt='the-roofless-priory', session='cfc23aec-daf5-45aa-b761-56b7ef49f73e',
         followups=0, date='04 Dec 2026', build_min=55, kb=677,
         blurb='One pass, 55 minutes.'),
    dict(rel='Qwen 4 35B A3B/pyramids-giza.html', slug='qwen-4-35b-a3b-pyramids-giza', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='Pyramids of Giza', prompt='pyramids-giza', session='9ebf6385-6480-4aeb-a384-c12b2beffc4c',
         followups=2, date='04 Dec 2026', build_min=40, kb=731,
         blurb='24 minutes first pass, then 2 follow-ups — 40 minutes of working time.'),
    dict(rel='Qwen 4 35B A3B/pyramids-of-giza.html', slug='qwen-4-35b-a3b-pyramids-of-giza', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='Pyramids of Giza (first pass)', prompt='pyramids-giza', session='9ebf6385-6480-4aeb-a384-c12b2beffc4c',
         followups=2, date='04 Dec 2026', build_min=40, kb=81,
         blurb='24 minutes first pass, then 2 follow-ups — 40 minutes of working time.'),
    dict(rel='Qwen 4 35B A3B/sky-temple.html', slug='qwen-4-35b-a3b-sky-temple', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='Sky Temple — a tiny world adrift', prompt='pagoda', session='3d866163-56c8-4ec0-8b0b-ed637e0f72f0',
         followups=2, date='04 Dec 2026', build_min=189, kb=680,
         blurb='2 h 17 m first pass, then 2 follow-ups — 3 h 9 m of working time.'),
    dict(rel='Qwen 4 35B A3B/taj-mahal.html', slug='qwen-4-35b-a3b-taj-mahal', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='Taj Mahal', prompt='taj-mahal', session='71cea324-024e-4a6e-bcb2-570107089fef',
         followups=1, date='05 Dec 2026', build_min=81, kb=736,
         blurb='1 h 13 m first pass, then 1 follow-up — 1 h 21 m of working time.'),
    dict(rel='Qwen 4 35B A3B/tea-at-the-canoe-bivouac.html', slug='qwen-4-35b-a3b-tea-at-the-canoe-bivouac', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='Tea at the Canoe Bivouac', prompt='tea-at-the-canoe-bivouac', session='fa477698-daae-44a7-a9fa-0d144e75c354',
         followups=0, date='04 Dec 2026', build_min=55, kb=707,
         blurb='One pass, 55 minutes.'),
    dict(rel='Qwen 4 35B A3B/the-bee-yard-in-clover.html', slug='qwen-4-35b-a3b-the-bee-yard-in-clover', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='The Bee Yard in Clover', prompt='the-bee-yard-in-clover', session='a289fb87-9c14-44f7-ae79-8760d2815c0d',
         followups=0, date='04 Dec 2026', build_min=29, kb=651,
         blurb='One pass, 29 minutes.'),
    dict(rel='Qwen 4 Max/burj-khalifa.html', slug='qwen-4-max-burj-khalifa', model='Qwen 4 Max', group='Qwen 4 Max', harness='DeepSeek Harness',
         variant='', title='Burj Khalifa — Downtown Dubai', prompt='burj-khalifa', session='b0d9acb7-97c9-4a69-b787-1befab82d17d',
         followups=0, date='04 Dec 2026', build_min=50, kb=682,
         blurb='One pass, 50 minutes.'),
    dict(rel='Qwen 4 Max/great-wall.html', slug='qwen-4-max-great-wall', model='Qwen 4 Max', group='Qwen 4 Max', harness='DeepSeek Harness',
         variant='', title='Great Wall of China — Mutianyu Diorama', prompt='great-wall-of-china', session='cd1b2f92-c193-4562-a41a-b791e80079d0',
         followups=0, date='04 Dec 2026', build_min=24, kb=50,
         blurb='One pass, 24 minutes.'),
    dict(rel='Qwen 4 Max/parthenon.html', slug='qwen-4-max-parthenon', model='Qwen 4 Max', group='Qwen 4 Max', harness='DeepSeek Harness',
         variant='', title='Parthenon', prompt='parthenon', session='7ca3063c-a856-4b96-a60d-a88bd1e95c3a',
         followups=2, date='04 Dec 2026', build_min=46, kb=695,
         blurb='39 minutes first pass, then 2 follow-ups — 46 minutes of working time.'),
    dict(rel='Qwen 4 Max/taj-mahal.html', slug='qwen-4-max-taj-mahal', model='Qwen 4 Max', group='Qwen 4 Max', harness='DeepSeek Harness',
         variant='', title='Taj Mahal', prompt='taj-mahal', session='f6297ea9-7260-48c6-b00d-55ae9f14a108',
         followups=0, date='05 Dec 2026', build_min=55, kb=694,
         blurb='One pass, 55 minutes.'),
    dict(rel='Qwen 4 35B A3B/milk-float-crossing.html', slug='qwen-4-35b-a3b-milk-float-crossing', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='The Milk Float at Pear Tree Crossing', prompt='milk-float-crossing', session='f176c53c-c0cf-4fe1-9481-7a94d6dae558',
         followups=1, date='05 Dec 2026', build_min=41, kb=689,
         blurb='39 minutes first pass, then 1 follow-up — 41 minutes of working time.'),
    dict(rel='Qwen 4 35B A3B/tennis-rally.html', slug='qwen-4-35b-a3b-tennis-rally', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='The Sunday Tennis Rally', prompt='tennis-rally', session='5a8c17d8-02f1-4a91-b334-1641b56dbfba',
         followups=1, date='05 Dec 2026', build_min=35, kb=710,
         blurb='7 minutes first pass, then 1 follow-up — 35 minutes of working time.'),
    dict(rel='Qwen 4 35B A3B/the-limekilns-at-reed-cut.html', slug='qwen-4-35b-a3b-the-limekilns-at-reed-cut', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='The Limekilns at Reed Cut', prompt='the-limekilns-at-reed-cut', session='02ca576b-2137-43de-91d8-8ce1b7feacca',
         followups=0, date='05 Dec 2026', build_min=51, kb=722,
         blurb='One pass, 51 minutes.'),
    dict(rel='Qwen 4 35B A3B/the-pot-boat-at-peel-quay.html', slug='qwen-4-35b-a3b-the-pot-boat-at-peel-quay', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='The Pot Boat at Peel Quay', prompt='the-pot-boat-at-peel-quay', session='44eda1b5-e043-4a4d-9373-883d83741e78',
         followups=5, date='05 Dec 2026', build_min=43, kb=698,
         blurb='0 minutes first pass, then 5 follow-ups — 43 minutes of working time.'),
    dict(rel='Qwen 4 35B A3B/the-repair-stand-on-birch-lane.html', slug='qwen-4-35b-a3b-the-repair-stand-on-birch-lane', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='The Repair Stand on Birch Lane', prompt='the-repair-stand-on-birch-lane', session='3abf9a7f-9322-4971-a0de-00978590b780',
         followups=2, date='05 Dec 2026', build_min=55, kb=665,
         blurb='48 minutes first pass, then 2 follow-ups — 55 minutes of working time.'),
    dict(rel='Qwen 4 35B A3B/the-riding-lesson-at-fern-paddock.html', slug='qwen-4-35b-a3b-the-riding-lesson-at-fern-paddock', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='The Riding Lesson at Fern Paddock', prompt='the-riding-lesson-at-fern-paddock', session='9aa9139f-c94f-4124-b8bb-065ce86c56f1',
         followups=1, date='05 Dec 2026', build_min=45, kb=704,
         blurb='3 minutes first pass, then 1 follow-up — 45 minutes of working time.'),
    dict(rel='Qwen 4 35B A3B/the-sails-at-chalk-hill.html', slug='qwen-4-35b-a3b-the-sails-at-chalk-hill', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='The Sails at Chalk Hill', prompt='the-sails-at-chalk-hill', session='cd29b43e-04e6-40f5-95dc-f45ab743e4ee',
         followups=0, date='05 Dec 2026', build_min=23, kb=658,
         blurb='One pass, 23 minutes.'),
    dict(rel='Qwen 4 35B A3B/wash-day-behind-the-terraces.html', slug='qwen-4-35b-a3b-wash-day-behind-the-terraces', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='Wash Day Behind the Terraces', prompt='wash-day-behind-the-terraces', session='2edccb20-4c49-4964-89ed-3c3104c971a7',
         followups=1, date='05 Dec 2026', build_min=40, kb=692,
         blurb='36 minutes first pass, then 1 follow-up — 40 minutes of working time.'),
    dict(rel='Tinsel Alpha/sydney-opera-house.html', slug='tinsel-alpha-sydney-opera-house', model='Tinsel Alpha', group='Tinsel Alpha', harness='DeepSeek Harness',
         variant='', title='Sydney Opera House — Bennelong Point', prompt='sydney-opera-house', session='a3114a98-e0bc-4e2e-856e-89841784b161',
         followups=1, date='06 Dec 2026', build_min=230, kb=77,
         blurb='3 h 42 m first pass, then 1 follow-up — 3 h 50 m of working time.'),
    dict(rel='Qwen 4 Max/sydney-opera-house.html', slug='qwen-4-max-sydney-opera-house', model='Qwen 4 Max', group='Qwen 4 Max', harness='DeepSeek Harness',
         variant='', title='Sydney Opera House — Bennelong Point', prompt='sydney-opera-house', session='3744ea44-2754-4fa0-9d7a-a1f34856bab7',
         followups=0, date='05 Dec 2026', build_min=48, kb=687,
         blurb='One pass, 48 minutes.'),
    dict(rel='Tinsel Alpha/pagoda.html', slug='tinsel-alpha-pagoda', model='Tinsel Alpha', group='Tinsel Alpha', harness='DeepSeek Harness',
         variant='', title='Sky Temple — The Pagoda', prompt='pagoda', session='4b2694f1-2bfc-4939-b88c-e68df8504c6d',
         followups=12, date='06 Dec 2026', build_min=279, kb=707,
         blurb='2 h 16 m first pass, then 12 follow-ups — 4 h 39 m of working time.'),
    dict(rel='Qwen 4 35B A3B/rain-bells-of-the-hill-school.html', slug='qwen-4-35b-a3b-rain-bells-of-the-hill-school', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='Rain Bells of the Hill School', prompt='rain-bells-of-the-hill-school', session='418a8032-f264-47b8-b822-4c00b355ca25',
         followups=1, date='06 Dec 2026', build_min=35, kb=707,
         blurb='27 minutes first pass, then 1 follow-up — 35 minutes of working time.'),
    dict(rel='Qwen 4 35B A3B/swan-boats-at-the-reed-fair.html', slug='qwen-4-35b-a3b-swan-boats-at-the-reed-fair', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='Swan Boats at the Reed Fair', prompt='swan-boats-at-the-reed-fair', session='5e21ce08-b9c9-4e9f-8e09-b6aee898806a',
         followups=1, date='06 Dec 2026', build_min=59, kb=683,
         blurb='56 minutes first pass, then 1 follow-up — 59 minutes of working time.'),
    dict(rel='Qwen 4 35B A3B/the-flamingos-pink-lagoon.html', slug='qwen-4-35b-a3b-the-flamingos-pink-lagoon', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='The Flamingo’s Pink Lagoon', prompt='the-flamingo-s-pink-lagoon', session='4f4fe8b4-18f2-4a69-92a8-1435cef2a22f',
         followups=3, date='06 Dec 2026', build_min=44, kb=685,
         blurb='4 minutes first pass, then 3 follow-ups — 44 minutes of working time.'),
    dict(rel='Qwen 4 35B A3B/the-lavender-skep-yard.html', slug='qwen-4-35b-a3b-the-lavender-skep-yard', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='The Lavender Skep Yard', prompt='the-lavender-skep-yard', session='412aa857-54e0-47ce-83a0-72ed4c60f9e6',
         followups=0, date='06 Dec 2026', build_min=21, kb=688,
         blurb='One pass, 21 minutes.'),
    dict(rel='Tinsel Alpha/067-swan-boats.html', slug='tinsel-alpha-swan-boats', model='Tinsel Alpha', group='Tinsel Alpha', harness='DeepSeek Harness',
         variant='', title='Swan Boats at the Reed Fair', prompt='swan-boats-at-the-reed-fair', session='795208d1-475d-4497-b827-6061a43a86b2',
         followups=1, date='06 Dec 2026', build_min=66, kb=707,
         blurb='1 h 4 m first pass, then 1 follow-up — 1 h 6 m of working time.'),
    dict(rel='Tinsel Alpha/074-the-flamingos-pink-lagoon.html', slug='tinsel-alpha-the-flamingos-pink-lagoon', model='Tinsel Alpha', group='Tinsel Alpha', harness='DeepSeek Harness',
         variant='', title='The Flamingo’s Pink Lagoon', prompt='the-flamingo-s-pink-lagoon', session='a3091b1d-e99f-45fc-8127-8bfef177bfd7',
         followups=0, date='06 Dec 2026', build_min=41, kb=699,
         blurb='One pass, 41 minutes.'),
    dict(rel='Tinsel Alpha/colosseum.html', slug='tinsel-alpha-colosseum', model='Tinsel Alpha', group='Tinsel Alpha', harness='DeepSeek Harness',
         variant='', title='Colosseum — Rome, Italy', prompt='colosseum', session='9f249303-e1be-4461-a5f6-16557664b11e',
         followups=0, date='06 Dec 2026', build_min=142, kb=718,
         blurb='One pass, 2 h 22 m.'),
    dict(rel='Tinsel Alpha/great-wall.html', slug='tinsel-alpha-great-wall', model='Tinsel Alpha', group='Tinsel Alpha', harness='DeepSeek Harness',
         variant='', title='Great Wall of China — Mutianyu', prompt='great-wall', session='64290587-b520-42a8-8aca-516b956819e9',
         followups=0, date='06 Dec 2026', build_min=146, kb=695,
         blurb='One pass, 2 h 26 m.'),
    dict(rel='Tinsel Alpha/parthenon.html', slug='tinsel-alpha-parthenon', model='Tinsel Alpha', group='Tinsel Alpha', harness='DeepSeek Harness',
         variant='', title='Parthenon — Acropolis, Athens', prompt='parthenon', session='a5eaf506-a4e5-4389-83e9-ad11b5baa080',
         followups=1, date='06 Dec 2026', build_min=99, kb=717,
         blurb='1 h 27 m first pass, then 1 follow-up — 1 h 39 m of working time.'),
    dict(rel='Tinsel Alpha/rain-bells-hill-school.html', slug='tinsel-alpha-rain-bells-hill-school', model='Tinsel Alpha', group='Tinsel Alpha', harness='DeepSeek Harness',
         variant='', title='Rain Bells of the Hill School', prompt='rain-bells-of-the-hill-school', session='0f16bd02-4b97-49af-9d77-785ba874cf0b',
         followups=2, date='06 Dec 2026', build_min=69, kb=700,
         blurb='43 minutes first pass, then 2 follow-ups — 1 h 9 m of working time.'),
    dict(rel='Qwen 4 35B A3B/ice-rink.html', slug='qwen-4-35b-a3b-ice-rink', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='Ice Rink', prompt='ice-rink', session='2a45df8e-7274-4367-83b2-c8497ad3eddb',
         followups=1, date='07 Dec 2026', build_min=54, kb=700,
         blurb='52 minutes first pass, then 1 follow-up — 54 minutes of working time.'),
    dict(rel='Qwen 4 35B A3B/library.html', slug='qwen-4-35b-a3b-library', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='Library', prompt='library', session='80ae00d8-049f-41e7-ba6c-9548c156f09f',
         followups=1, date='07 Dec 2026', build_min=71, kb=768,
         blurb='1 h 2 m first pass, then 1 follow-up — 1 h 11 m of working time.'),
    dict(rel='Qwen 4 35B A3B/luggage-carousel.html', slug='qwen-4-35b-a3b-luggage-carousel', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='Luggage Carousel', prompt='luggage-carousel', session='82232b4e-4bb4-4827-8aa5-c89c991cee9a',
         followups=1, date='07 Dec 2026', build_min=56, kb=758,
         blurb='52 minutes first pass, then 1 follow-up — 56 minutes of working time.'),
    dict(rel='Qwen 4 35B A3B/newsstand.html', slug='qwen-4-35b-a3b-newsstand', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='Newsstand', prompt='newsstand', session='e1581cf7-3fcd-4d3c-ad51-e23e846a7f1c',
         followups=0, date='07 Dec 2026', build_min=37, kb=729,
         blurb='One pass, 37 minutes.'),
    dict(rel='Qwen 4 35B A3B/post-office.html', slug='qwen-4-35b-a3b-post-office', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='Post Office', prompt='post-office', session='f1bcf41a-4d2a-4353-8f85-575624d4520a',
         followups=0, date='07 Dec 2026', build_min=52, kb=762,
         blurb='One pass, 52 minutes.'),
    dict(rel='Qwen 4 35B A3B/radio-repair-shop.html', slug='qwen-4-35b-a3b-radio-repair-shop', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='Radio Repair Shop', prompt='radio-repair-shop', session='4488adbd-b03f-4265-916d-2fc0506d90bb',
         followups=0, date='07 Dec 2026', build_min=50, kb=735,
         blurb='One pass, 50 minutes.'),
    dict(rel='Tinsel Alpha/ice-rink.html', slug='tinsel-alpha-ice-rink', model='Tinsel Alpha', group='Tinsel Alpha', harness='DeepSeek Harness',
         variant='', title='Ice Rink', prompt='ice-rink', session='0c8a41ee-86df-48c3-8c7f-cd7af702f570',
         followups=2, date='07 Dec 2026', build_min=63, kb=723,
         blurb='46 minutes first pass, then 2 follow-ups — 1 h 3 m of working time.'),
    dict(rel='Tinsel Alpha/library.html', slug='tinsel-alpha-library', model='Tinsel Alpha', group='Tinsel Alpha', harness='DeepSeek Harness',
         variant='', title='Library', prompt='library', session='1f4a3cb0-6e23-473a-836c-6d3bf1e1f472',
         followups=1, date='07 Dec 2026', build_min=31, kb=713,
         blurb='23 minutes first pass, then 1 follow-up — 31 minutes of working time.'),
    dict(rel='Tinsel Alpha/science-lab.html', slug='tinsel-alpha-science-lab', model='Tinsel Alpha', group='Tinsel Alpha', harness='DeepSeek Harness',
         variant='', title='Science Lab', prompt='science-lab', session='dee19646-fdd2-4936-989a-5d7681e7413d',
         followups=1, date='07 Dec 2026', build_min=44, kb=69,
         blurb='34 minutes first pass, then 1 follow-up — 44 minutes of working time.'),
    dict(rel='GLM-5.4/sydney-opera-house.html', slug='glm-5-4-sydney-opera-house', model='GLM-5.4', group='GLM-5.4', harness='DeepSeek Harness',
         variant='', title='Sydney Opera House', prompt='sydney-opera-house', session='ce694c2b-3964-45f3-a69a-dcd6937c2673',
         followups=5, date='06 Dec 2026', build_min=109, kb=139,
         blurb='23 minutes first pass, then 5 follow-ups — 1 h 49 m of working time.'),
    dict(rel='Minimax M4/lavender-skep-yard.html', slug='minimax-m4-lavender-skep-yard', model='MiniMax M4', group='MiniMax M4', harness='DeepSeek Harness',
         variant='', title='The Lavender Skep Yard', prompt='lavender-skep-yard', session='f824b4d3-eb7a-4761-ac17-a4cd4eb2e2b1',
         followups=1, date='07 Dec 2026', build_min=134, kb=902,
         blurb='1 h 3 m first pass, then 1 follow-up — 2 h 14 m of working time.'),
    dict(rel='Minimax M4/library.html', slug='minimax-m4-library', model='MiniMax M4', group='MiniMax M4', harness='Qoder',
         variant='', title='Library', prompt='library', session='75f0f032-f39e-405f-9a1c-552f44179585',
         followups=2, date='08 Dec 2026', build_min=176, kb=715,
         blurb='reworked this morning and saved again at 12:50 — 2 h 56 m of working time in total.'),
    dict(rel='Minimax M4/lift-at-gull-steps.html', slug='minimax-m4-lift-at-gull-steps', model='MiniMax M4', group='MiniMax M4', harness='Qoder',
         variant='', title='The Lift at Gull Steps', prompt='lift-at-gull-steps', session='2de8342c-e341-40b8-b045-3f2b5771f3c1',
         followups=0, date='08 Dec 2026', build_min=65, kb=837,
         blurb='19 minutes to first saved file, then one pass — 70 minutes of working time.'),
    dict(rel='Minimax M4/science-lab.html', slug='minimax-m4-science-lab', model='MiniMax M4', group='MiniMax M4', harness='DeepSeek Harness',
         variant='', title='Science Lab', prompt='science-lab', session='11f4d139-2a31-4c37-8f6f-75f56b7a111a',
         followups=1, date='07 Dec 2026', build_min=141, kb=949,
         blurb='2 h 20 m first pass, then 1 follow-up — 2 h 21 m of working time.'),
    dict(rel='Minimax M4/stained-glass-studio.html', slug='minimax-m4-stained-glass-studio', model='MiniMax M4', group='MiniMax M4', harness='Qoder',
         variant='', title='Stained Glass Studio', prompt='stained-glass-studio', session='cde77a02-d316-4d3c-9b1e-326140009044',
         followups=0, date='08 Dec 2026', build_min=94, kb=865,
         blurb='52 minutes to first saved file, then one pass — 119 minutes of working time.'),
    dict(rel='Minimax M4/colosseum/colosseum.html', slug='minimax-m4-colosseum', model='MiniMax M4', group='MiniMax M4', harness='DeepSeek Harness',
         variant='', title='Colosseum', prompt='colosseum', session='6a36c8aa-0908-49ed-b9e6-388f2a3c0420',
         followups=7, date='07 Dec 2026', build_min=257, kb=983,
         blurb='0 minutes first pass, then 7 follow-ups — 4 h 17 m of working time.'),
    dict(rel='SubQ Savant 1.4/index.html', slug='subq-savant-1-4-index', model='SubQ Savant 1.4', group='SubQ Savant 1.4', harness='DeepSeek Harness',
         variant='', title='The Pagoda in the Sky', prompt='pagoda', session='c876c08f-e127-425c-96c7-aad002f05f0c',
         followups=9, date='07 Dec 2026', build_min=70, kb=697,
         blurb='3 minutes first pass, then 9 follow-ups — 42 minutes of working time.'),
    dict(rel='Minimax M4/newsstand.html', slug='minimax-m4-newsstand', model='MiniMax M4', group='MiniMax M4', harness='Qoder',
         variant='', title='Newsstand', prompt='newsstand', session='b3f1e7b1-0980-466d-925b-13182fd41e6c',
         followups=1, date='07 Dec 2026', build_min=134, kb=838,
         blurb='31 minutes to first saved file, then 1 follow-up — 57 minutes of working time.'),
    dict(rel='Minimax M4/radio-repair-shop.html', slug='minimax-m4-radio-repair-shop', model='MiniMax M4', group='MiniMax M4', harness='Qoder',
         variant='', title='Radio Repair Shop', prompt='radio-repair-shop', session='5ac0db6d-5518-4153-9afc-357939d5a79e',
         followups=1, date='07 Dec 2026', build_min=141, kb=867,
         blurb='28 minutes to first saved file, then 1 follow-up — 1 h 07 m of working time.'),
    dict(rel='Minimax M4/ice-rink.html', slug='minimax-m4-ice-rink', model='MiniMax M4', group='MiniMax M4', harness='Qoder',
         variant='', title='Ice Rink', prompt='ice-rink', session='b61d7479-525d-40ac-b823-ba1c3892c0c7',
         followups=1, date='07 Dec 2026', build_min=149, kb=857,
         blurb='11 minutes to first saved file, then 1 follow-up — 49 minutes of working time.'),
    dict(rel='Minimax M4/luggage-carousel.html', slug='minimax-m4-luggage-carousel', model='MiniMax M4', group='MiniMax M4', harness='Qoder',
         variant='', title='Luggage Carousel', prompt='luggage-carousel', session='d8b99d05-8898-48e8-9b61-6938657a08cb',
         followups=1, date='07 Dec 2026', build_min=151, kb=859,
         blurb='17 minutes to first saved file, then 1 follow-up — 1 h 14 m of working time.'),
    dict(rel='Minimax M4/post-office.html', slug='minimax-m4-post-office', model='MiniMax M4', group='MiniMax M4', harness='Qoder',
         variant='', title='Post Office', prompt='post-office', session='07379579-ae76-43b1-bdb3-4f273230cfa3',
         followups=1, date='07 Dec 2026', build_min=182, kb=870,
         blurb='28 minutes to first saved file, then 1 follow-up — 1 h 55 m of working time.'),
    dict(rel='Minimax M4/melon-house.html', slug='minimax-m4-melon-house', model='MiniMax M4', group='MiniMax M4', harness='Qoder',
         variant='', title='The Melon House at Noon', prompt='melon-house', session='607dc819-f03d-4c52-ae20-1618d893de96',
         followups=0, date='08 Dec 2026', build_min=91, kb=850,
         blurb='33 minutes to first saved file, then one pass — 100 minutes of working time.'),
    dict(rel='Minimax M4/pigeon-loft.html', slug='minimax-m4-pigeon-loft', model='MiniMax M4', group='MiniMax M4', harness='Qoder',
         variant='', title='The Hilltop Pigeon Loft', prompt='pigeon-loft', session='bd3e6df2-0e44-4d4b-82ef-91477b725827',
         followups=0, date='08 Dec 2026', build_min=98, kb=832,
         blurb='15 minutes to first saved file, then one pass — 113 minutes of working time.'),
    dict(rel='Minimax M4/dinosaur-gallery.html', slug='minimax-m4-dinosaur-gallery', model='MiniMax M4', group='MiniMax M4', harness='Qoder',
         variant='', title='Dinosaur Gallery', prompt='dinosaur-gallery', session='111bbcbe-05d1-4770-92f4-6e09f5ca6d9a',
         followups=0, date='08 Dec 2026', build_min=97, kb=873,
         blurb='51 minutes to first saved file, then one pass — 121 minutes of working time.'),
    dict(rel='Minimax M4/car-wash.html', slug='minimax-m4-car-wash', model='MiniMax M4', group='MiniMax M4', harness='Qoder',
         variant='', title='Car Wash', prompt='car-wash', session='90cb2be7-2dd2-44c2-a083-45f3d59058b1',
         followups=0, date='08 Dec 2026', build_min=98, kb=919,
         blurb='33 minutes to first saved file, then one pass — 278 minutes of working time.'),
    dict(rel='Minimax M4/sunflower-labyrinth.html', slug='minimax-m4-sunflower-labyrinth', model='MiniMax M4', group='MiniMax M4', harness='Qoder',
         variant='', title='The Sunflower Labyrinth', prompt='sunflower-labyrinth', session='a924f705-b491-4cc6-8b53-a6d2c9cdc5a1',
         followups=1, date='08 Dec 2026', build_min=115, kb=876,
         blurb='36 minutes to first saved file, then 1 follow-up — 2 h 07 m of working time.'),
        dict(rel='GLM-5.4/bakery-counter.html', slug='glm-5-4-bakery-counter', model='GLM-5.4', group='GLM-5.4', harness='DeepSeek Harness',
         variant='', title='Bakery Counter — a miniature in morning light', prompt='bakery-counter', session='84f9bfe0-eda6-41a4-a499-6e8dd1510601',
         followups=1, date='08 Dec 2026', build_min=99, kb=152,
         blurb='83 minutes first pass, then 1 follow-up — 1 h 39 m of working time.'),
    dict(rel='GLM-5.4/boat-on-the-docks.html', slug='glm-5-4-boat-on-the-docks', model='GLM-5.4', group='GLM-5.4', harness='DeepSeek Harness',
         variant='', title='Boat on the Docks', prompt='boat-on-the-docks-v2', session='f7327b67-4d53-4b26-8d9c-1891ee8b0fb2',
         followups=1, date='08 Dec 2026', build_min=98, kb=848,
         blurb='83 minutes first pass, then 1 follow-up — 1 h 38 m of working time.'),
    dict(rel='GLM-5.4/library.html', slug='glm-5-4-library', model='GLM-5.4', group='GLM-5.4', harness='DeepSeek Harness',
         variant='', title='Library — a reading room miniature', prompt='library', session='fde0b043-a6fb-40db-b988-fec784823ee3',
         followups=1, date='08 Dec 2026', build_min=126, kb=179,
         blurb='82 minutes first pass, then 1 follow-up — 2 h 06 m of working time.'),
    dict(rel='GLM-5.4/blacksmith-shop.html', slug='glm-5-4-blacksmith-shop', model='GLM-5.4', group='GLM-5.4', harness='DeepSeek Harness',
         variant='', title='Blacksmith Shop', prompt='blacksmith-shop', session='4e2a89cb-bd02-4c15-a7a6-3e558e6befd8',
         followups=1, date='08 Dec 2026', build_min=132, kb=828,
         blurb='82 minutes first pass, then 1 follow-up — 2 h 12 m of working time.'),
    dict(rel='GLM-5.4/aquarium-shop.html', slug='glm-5-4-aquarium-shop', model='GLM-5.4', group='GLM-5.4', harness='DeepSeek Harness',
         variant='', title='Aquarium Shop — miniature', prompt='aquarium-shop-v2', session='ae2df88e-cd7c-45b1-be0d-97a4c769cb1e',
         followups=1, date='08 Dec 2026', build_min=185, kb=831,
         blurb='85 minutes first pass, then 1 follow-up — 3 h 05 m of working time.'),
    dict(rel='GLM-5.4/science-lab.html', slug='glm-5-4-science-lab', model='GLM-5.4', group='GLM-5.4', harness='DeepSeek Harness',
         variant='', title='Science Lab — Photoelasticity Bench', prompt='science-lab-v2', session='7ade007d-e588-41fa-abb4-c5066f96af21',
         followups=3, date='08 Dec 2026', build_min=67, kb=778,
         blurb='paused after the first minute, resumed twice — 1 h 07 m of working time.'),
    dict(rel='Qwen 4 35B A3B/dinosaur-gallery.html', slug='qwen-4-35b-a3b-dinosaur-gallery', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='Dinosaur Gallery', prompt='dinosaur-gallery', session='8f7b3af8-46a2-4105-a387-dd275a6d3d9f',
         followups=3, date='08 Dec 2026', build_min=98, kb=762,
         blurb='50 minutes first pass, then 3 follow-ups — 1 h 38 m of working time.'),
    dict(rel='DeepSeek-V4.1-Flash-1017/boat-on-the-docks.html', slug='deepseek-v4-1-flash-boat-on-the-docks', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='DeepSeek Harness',
         variant='', title='Boat on the Docks', prompt='boat-on-the-docks-v2', session='69da24d3-6fc5-4416-92fd-f37d83c16d37',
         followups=5, date='10 Dec 2026', build_min=89, kb=831,
         blurb='66 minutes first pass, then 5 follow-ups — 1 h 29 m of working time, ending with a rework this morning.'),
    dict(rel='DeepSeek-V4.1-Flash-1017/easter-island-moai.html', slug='deepseek-v4-1-flash-easter-island-moai', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='DeepSeek Harness',
         variant='', title='easter-island-moai', prompt='easter-island-moai', session='b3983bb4-138a-4653-b114-2ed018c6d947',
         followups=0, date='10 Dec 2026', build_min=48, kb=794,
         blurb='One pass, 48 minutes.'),
    dict(rel='DeepSeek-V4.1-Flash-1017/fallen-soldier-at-the-broken-wall.html', slug='deepseek-v4-1-flash-fallen-soldier-at-the-broken-wall', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='DeepSeek Harness',
         variant='', title='fallen-soldier-at-the-broken-wall', prompt='fallen-soldier-at-the-broken-wall', session='19f60f0a-cc2d-4938-aefc-0a692106677c',
         followups=5, date='10 Dec 2026', build_min=72, kb=856,
         blurb='44 minutes first pass, then 5 follow-ups — 1 h 12 m of working time.'),
    dict(rel='DeepSeek-V4.1-Flash-1017/greenhouse.html', slug='deepseek-v4-1-flash-greenhouse', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='DeepSeek Harness',
         variant='', title='Greenhouse', prompt='greenhouse', session='e3418e12-102d-42ea-a1f3-fc04132ef46b',
         followups=15, date='10 Dec 2026', build_min=134, kb=856,
         blurb='50 minutes first pass, then 15 follow-ups — 2 h 14 m of working time, ending with a rework this morning.'),
    dict(rel='DeepSeek-V4.1-Flash-1017/library.html', slug='deepseek-v4-1-flash-library', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='DeepSeek Harness',
         variant='', title='Library', prompt='library', session='0714ed6b-596b-4d95-8b04-73548b2e0c7b',
         followups=2, date='10 Dec 2026', build_min=78, kb=832,
         blurb='58 minutes first pass, then 2 follow-ups — 1 h 18 m of working time, ending with a rework this morning.'),
    dict(rel='DeepSeek-V4.1-Flash-1017/mount-fuji.html', slug='deepseek-v4-1-flash-mount-fuji', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='DeepSeek Harness',
         variant='', title='mount-fuji', prompt='mount-fuji', session='119d7957-e40f-4259-8174-fc66d139cdc3',
         followups=0, date='10 Dec 2026', build_min=70, kb=864,
         blurb='One pass, 1 h 10 m.'),
    dict(rel='DeepSeek-V4.1-Flash-1017/tow-truck.html', slug='deepseek-v4-1-flash-tow-truck', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='DeepSeek Harness',
         variant='', title='tow-truck', prompt='tow-truck', session='8e50f32f-c0e2-43d3-86b6-831d903e6405',
         followups=0, date='10 Dec 2026', build_min=70, kb=831,
         blurb='One pass, 1 h 10 m.'),
    dict(rel='DeepSeek-V4.1-Flash-1017/victoria-falls.html', slug='deepseek-v4-1-flash-victoria-falls', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='DeepSeek Harness',
         variant='', title='victoria-falls', prompt='victoria-falls', session='6d288477-9ee2-410e-aa4b-3e6b3a58b8f6',
         followups=0, date='10 Dec 2026', build_min=83, kb=827,
         blurb='One pass, 1 h 23 m.'),
    dict(rel='DeepSeek-V4.1-Flash-1017/watch-repair-shop.html', slug='deepseek-v4-1-flash-watch-repair-shop', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='DeepSeek Harness',
         variant='', title='watch-repair-shop', prompt='watch-repair-shop', session='c0062595-33eb-47f6-a054-bf54a4537f7e',
         followups=0, date='10 Dec 2026', build_min=52, kb=826,
         blurb='One pass, 52 minutes.'),
    dict(rel='Muse Ember 1.1/Boat_on_the_Docks.html', slug='muse-ember-1-1-boat-on-the-docks', model='Muse Ember 1.1', group='Muse Ember 1.1', harness='DeepSeek Harness',
         variant='', title='Boat_on_the_Docks', prompt='boat-on-the-docks-v2', session='1bd25829-d93d-4e00-ba9b-4e2e39739435',
         followups=1, date='10 Dec 2026', build_min=19, kb=663,
         blurb='16 minutes first pass, then 1 follow-up — 19 minutes of working time.'),
    dict(rel='Muse Ember 1.1/Easter_Island_Moai.html', slug='muse-ember-1-1-easter-island-moai', model='Muse Ember 1.1', group='Muse Ember 1.1', harness='DeepSeek Harness',
         variant='', title='Easter_Island_Moai', prompt='easter-island-moai', session='4d2ef6ed-07cc-43e9-9577-b42c83021977',
         followups=1, date='10 Dec 2026', build_min=41, kb=656,
         blurb='34 minutes first pass, then 1 follow-up — 41 minutes of working time.'),
    dict(rel='Muse Ember 1.1/FALLEN_SOLDIER.html', slug='muse-ember-1-1-fallen-soldier', model='Muse Ember 1.1', group='Muse Ember 1.1', harness='DeepSeek Harness',
         variant='', title='FALLEN_SOLDIER', prompt='fallen-soldier-at-the-broken-wall', session='19e18a77-10a7-4b62-b7db-7456dfbf4480',
         followups=0, date='10 Dec 2026', build_min=15, kb=664,
         blurb='One pass, 15 minutes.'),
    dict(rel='Muse Ember 1.1/GREENHOUSE.html', slug='muse-ember-1-1-greenhouse', model='Muse Ember 1.1', group='Muse Ember 1.1', harness='DeepSeek Harness',
         variant='', title='GREENHOUSE', prompt='greenhouse', session='ba92c423-3b32-42ac-87b5-5da4d69a111c',
         followups=4, date='10 Dec 2026', build_min=33, kb=676,
         blurb='18 minutes first pass, then 4 follow-ups — 33 minutes of working time.'),
    dict(rel='Muse Ember 1.1/Library.html', slug='muse-ember-1-1-library', model='Muse Ember 1.1', group='Muse Ember 1.1', harness='DeepSeek Harness',
         variant='', title='Library', prompt='library', session='8b612e7c-ad9a-43b1-8fca-859c28a2c0dc',
         followups=4, date='10 Dec 2026', build_min=54, kb=649,
         blurb='16 minutes first pass, then 4 follow-ups — 54 minutes of working time.'),
    dict(rel='Muse Ember 1.1/mount-fuji.html', slug='muse-ember-1-1-mount-fuji', model='Muse Ember 1.1', group='Muse Ember 1.1', harness='DeepSeek Harness',
         variant='', title='mount-fuji', prompt='mount-fuji', session='2bdc2761-15a0-4a4f-bd60-72243fdbda6b',
         followups=0, date='10 Dec 2026', build_min=9, kb=67,
         blurb='One pass, 9 minutes.'),
    dict(rel='Muse Ember 1.1/SKY_TEMPLE_PAGODA.html', slug='muse-ember-1-1-sky-temple-pagoda', model='Muse Ember 1.1', group='Muse Ember 1.1', harness='DeepSeek Harness',
         variant='', title='THE PAGODA', prompt='pagoda', session='4272182e-867b-49d0-9a9a-f32afc89b766',
         followups=4, date='10 Dec 2026', build_min=31, kb=667,
         blurb='13 minutes first pass, then 4 follow-ups — 31 minutes of working time, the last one a rework this morning.'),
    dict(rel='Muse Ember 1.1/tow-truck.html', slug='muse-ember-1-1-tow-truck', model='Muse Ember 1.1', group='Muse Ember 1.1', harness='DeepSeek Harness',
         variant='', title='tow-truck', prompt='tow-truck', session='c536385f-d525-4349-84b4-80b0a6956508',
         followups=2, date='10 Dec 2026', build_min=19, kb=669,
         blurb='11 minutes first pass, then 2 follow-ups — 19 minutes of working time.'),
    dict(rel='Muse Ember 1.1/Victoria_Falls.html', slug='muse-ember-1-1-victoria-falls', model='Muse Ember 1.1', group='Muse Ember 1.1', harness='DeepSeek Harness',
         variant='', title='Victoria_Falls', prompt='victoria-falls', session='6dd54d57-90c3-465f-bc83-6a2991e51e87',
         followups=3, date='10 Dec 2026', build_min=55, kb=653,
         blurb='25 minutes first pass, then 3 follow-ups — 55 minutes of working time.'),
    dict(rel='Muse Ember 1.1/Watch_Repair_Shop.html', slug='muse-ember-1-1-watch-repair-shop', model='Muse Ember 1.1', group='Muse Ember 1.1', harness='DeepSeek Harness',
         variant='', title='Watch_Repair_Shop', prompt='watch-repair-shop', session='b1f8052f-dcf4-46a6-9d22-ea11fb006cd1',
         followups=3, date='10 Dec 2026', build_min=74, kb=695,
         blurb='22 minutes first pass, then 3 follow-ups — 1 h 14 m of working time.'),
    dict(rel='DeepSeek-V4.1-Flash-1017/olive-nets-on-the-headland.html', slug='deepseek-v4-1-flash-olive-nets-on-the-headland', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='DeepSeek Harness',
         variant='', title='Olive Nets on the Headland', prompt='olive-nets-on-the-headland', session='3a8db443-6528-474f-864e-ffb0a007ce55',
         followups=0, date='12 Dec 2026', build_min=388, kb=820,
         blurb='One pass, 6 h 28 m.'),
    dict(rel='DeepSeek-V4.1-Flash-1017/rain-hat-mesa.html', slug='deepseek-v4-1-flash-rain-hat-mesa', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='DeepSeek Harness',
         variant='', title='Rain Hat Mesa', prompt='rain-hat-mesa', session='b63aa69d-685f-415a-9bea-3bb96884493d',
         followups=0, date='12 Dec 2026', build_min=160, kb=776,
         blurb='One pass, 2 h 40 m.'),
    dict(rel='DeepSeek-V4.1-Flash-1017/rain-in-the-dovecote-court.html', slug='deepseek-v4-1-flash-rain-in-the-dovecote-court', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='DeepSeek Harness',
         variant='', title='Rain in the Dovecote Court', prompt='rain-in-the-dovecote-court', session='1524d618-054c-438a-83a9-f52d32259c59',
         followups=0, date='12 Dec 2026', build_min=618, kb=806,
         blurb='One pass, 10 h 18 m.'),
        dict(rel='Muse Ember 1.1/Olive_Nets_on_the_Headland.html', slug='muse-ember-1-1-olive-nets-on-the-headland', model='Muse Ember 1.1', group='Muse Ember 1.1', harness='DeepSeek Harness',
         variant='', title='Olive Nets on the Headland', prompt='olive-nets-on-the-headland', session='d426e52c-38a0-45b5-9ae1-5dd5e930dcda',
         followups=1, date='12 Dec 2026', build_min=18, kb=647,
         blurb='16 minutes first pass, then 1 follow-up — 18 minutes of working time.'),
    dict(rel='Muse Ember 1.1/Rain_Hat_Mesa.html', slug='muse-ember-1-1-rain-hat-mesa', model='Muse Ember 1.1', group='Muse Ember 1.1', harness='DeepSeek Harness',
         variant='', title='Rain Hat Mesa', prompt='rain-hat-mesa', session='324a7305-fc77-4747-b563-d01927a0e13d',
         followups=0, date='12 Dec 2026', build_min=10, kb=636,
         blurb='One pass, 10 minutes.'),
    dict(rel='Muse Ember 1.1/Rain_in_the_Dovecote_Court.html', slug='muse-ember-1-1-rain-in-the-dovecote-court', model='Muse Ember 1.1', group='Muse Ember 1.1', harness='DeepSeek Harness',
         variant='', title='Rain in the Dovecote Court', prompt='rain-in-the-dovecote-court', session='76028318-668d-43f6-b7f1-bced303fa2eb',
         followups=2, date='12 Dec 2026', build_min=10, kb=652,
         blurb='2 minutes first pass, then 2 follow-ups — 10 minutes of working time.'),
    dict(rel='Astra 6.3/Blacksmith Shop.html', slug='astra-6-3-mmc-blacksmith-shop', model='Astra 6.3', group='Astra 6.3', harness='MiniMax Code',
         variant='', title='Blacksmith Shop', prompt='blacksmith-shop', session='mvs_82b6a9003c96468383f85cfecdc6d231',
         followups=13, date='13 Dec 2026', build_min=9, kb=707,
         blurb='-1 minutes first pass, then 13 follow-ups — 9 minutes of working time.'),
    dict(rel='Astra 6.3/Caldera City.html', slug='astra-6-3-mmc-caldera-city', model='Astra 6.3', group='Astra 6.3', harness='MiniMax Code',
         variant='', title='The Four Signals of Caldera City', prompt='caldera-city', session='mvs_d71eb74192bc4d109cc889db21ee2aa6',
         followups=2, date='12 Dec 2026', build_min=57, kb=707,
         blurb='38 minutes first pass, then 2 follow-ups — 57 minutes of working time.'),
    dict(rel='Astra 6.3/Ice Yacht Club.html', slug='astra-6-3-mmc-ice-yacht-club', model='Astra 6.3', group='Astra 6.3', harness='MiniMax Code',
         variant='', title='The Ice Yacht Club', prompt='ice-yacht-club', session='mvs_f80b141872bb4de0bdba94822ab1beeb',
         followups=3, date='12 Dec 2026', build_min=4, kb=667,
         blurb='0 minutes first pass, then 3 follow-ups — 4 minutes of working time.'),
    dict(rel='Astra 6.3/Meadow.html', slug='astra-6-3-mmc-meadow', model='Astra 6.3', group='Astra 6.3', harness='MiniMax Code',
         variant='', title='A Meadow on a Tortoise', prompt='meadow', session='mvs_0bc15191088c407989f890a8d61229ac',
         followups=0, date='12 Dec 2026', build_min=3, kb=666,
         blurb='One pass, 3 minutes.'),
    dict(rel='DeepSeek V4.1 Flash 1017/bee-yard.html', slug='deepseek-v4-1-flash-mmc-bee-yard', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='MiniMax Code',
         variant='', title='The Bee Yard in Clover', prompt='the-bee-yard-in-clover', session='mvs_57a37185d4734bf286739ffaf0fab64e',
         followups=1, date='10 Dec 2026', build_min=43, kb=748,
         blurb='43 minutes first pass, then 1 follow-up — 43 minutes of working time.'),
    dict(rel='DeepSeek V4.1 Flash 1017/blacksmith-shop-078.html', slug='deepseek-v4-1-flash-mmc-blacksmith-shop-078', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='MiniMax Code',
         variant='', title='The Blacksmith’s Gate — Miniature Nº 078', prompt='blacksmith-shop-078', session='mvs_801eb750aa8a4aca820dbb89deb2dd4f',
         followups=2, date='13 Dec 2026', build_min=104, kb=813,
         blurb='32 minutes first pass, then 2 follow-ups — 1 h 44 m of working time.'),
    dict(rel='DeepSeek V4.1 Flash 1017/flamingo-lagoon-074.html', slug='deepseek-v4-1-flash-mmc-flamingo-lagoon-074', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='MiniMax Code',
         variant='', title='The Flamingo’s Pink Lagoon — 074', prompt='the-flamingo-s-pink-lagoon', session='mvs_0589b5390c7a4b6d8ff594355fe12c8c',
         followups=1, date='10 Dec 2026', build_min=48, kb=670,
         blurb='48 minutes first pass, then 1 follow-up — 48 minutes of working time.'),
    dict(rel='DeepSeek V4.1 Flash 1017/ice-yacht-club-075.html', slug='deepseek-v4-1-flash-mmc-ice-yacht-club-075', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='MiniMax Code',
         variant='', title='The Ice Yacht Club — Miniature Nº 075', prompt='ice-yacht-club', session='mvs_be8146a3e6db4c9abf0359f64348646e',
         followups=2, date='12 Dec 2026', build_min=58, kb=792,
         blurb='58 minutes first pass, then 2 follow-ups — 58 minutes of working time.'),
    dict(rel='DeepSeek V4.1 Flash 1017/lavender-skep-yard.html', slug='deepseek-v4-1-flash-mmc-lavender-skep-yard', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='MiniMax Code',
         variant='', title='The Lavender Skep Yard', prompt='the-lavender-skep-yard', session='mvs_550e142b37e14d74b9472b82001ed89e',
         followups=1, date='10 Dec 2026', build_min=45, kb=694,
         blurb='45 minutes first pass, then 1 follow-up — 45 minutes of working time.'),
    dict(rel='DeepSeek V4.1 Flash 1017/library.html', slug='deepseek-v4-1-flash-mmc-library', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='MiniMax Code',
         variant='', title='Library — A Reading Room in Daylight', prompt='library-deepseek-v4-1-flash-minimax-code', session='mvs_bf20af80e32f4c3096c07e73a90c9533',
         followups=1, date='10 Dec 2026', build_min=108, kb=808,
         blurb='1 h 48 m first pass, then 1 follow-up — 1 h 48 m of working time.'),
    dict(rel='DeepSeek V4.1 Flash 1017/meadow-tortoise-076.html', slug='deepseek-v4-1-flash-mmc-meadow-tortoise-076', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='MiniMax Code',
         variant='', title='A Meadow on a Tortoise — Miniature Nº 076', prompt='meadow', session='mvs_6aaed08d68f840f5a0dc8bb217ad233e',
         followups=1, date='12 Dec 2026', build_min=72, kb=810,
         blurb='1 h 12 m first pass, then 1 follow-up — 1 h 12 m of working time.'),
    dict(rel='DeepSeek V4.1 Flash 1017/sky-temple.html', slug='deepseek-v4-1-flash-mmc-sky-temple', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='MiniMax Code',
         variant='', title='SKY TEMPLE — a floating Japanese garden', prompt='pagoda', session='mvs_ef9835e93b194732b3e6e213038baa46',
         followups=2, date='10 Dec 2026', build_min=81, kb=799,
         blurb='1 h 21 m first pass, then 2 follow-ups — 1 h 21 m of working time.'),
    dict(rel='GLM-5.4/caldera-city.html', slug='glm-5-4-mmc-caldera-city', model='GLM-5.4', group='GLM-5.4', harness='MiniMax Code',
         variant='', title='Caldera City — The Four Signals', prompt='caldera-city', session='mvs_4f3fdb44f33542e198567ff2d4bd96ee',
         followups=1, date='13 Dec 2026', build_min=68, kb=780,
         blurb='1 h 8 m first pass, then 1 follow-up — 1 h 8 m of working time.'),
    dict(rel='MiniMax M4/blacksmith-shop.html', slug='minimax-m4-mmc-blacksmith-shop', model='MiniMax M4', group='MiniMax M4', harness='MiniMax Code',
         variant='', title='Blacksmith Shop', prompt='blacksmith-shop-minimax-m4-minimax-code', session='mvs_c24c813eed0e47f093067fcb8043735d',
         followups=0, date='13 Dec 2026', build_min=31, kb=824,
         blurb='One pass, 31 minutes.'),
    dict(rel='MiniMax M4/greenhouse.html', slug='minimax-m4-mmc-greenhouse', model='MiniMax M4', group='MiniMax M4', harness='MiniMax Code',
         variant='', title='Greenhouse', prompt='greenhouse-minimax-m4-minimax-code', session='mvs_7d1446e8ef53466a927b8a14947bcdcb',
         followups=0, date='11 Dec 2026', build_min=24, kb=191,
         blurb='One pass, 24 minutes.'),
    dict(rel='MiniMax M4/slot-car-track.html', slug='minimax-m4-mmc-slot-car-track', model='MiniMax M4', group='MiniMax M4', harness='MiniMax Code',
         variant='', title='Slot Car Track', prompt='slot-car-track', session='mvs_142945f3e6b04023970a5bd662f5b379',
         followups=0, date='11 Dec 2026', build_min=13, kb=1131,
         blurb='One pass, 13 minutes.'),
    dict(rel='MiniMax M4/watch-repair-shop.html', slug='minimax-m4-mmc-watch-repair-shop', model='MiniMax M4', group='MiniMax M4', harness='MiniMax Code',
         variant='', title='Watch Repair Shop', prompt='watch-repair-shop-minimax-m4-minimax-code', session='mvs_9276e38745cf4c939fc5b812ed061cd6',
         followups=0, date='11 Dec 2026', build_min=16, kb=254,
         blurb='One pass, 16 minutes.'),
    dict(rel='Muse 1.1/bee-yard.html', slug='muse-ember-1-1-mmc-bee-yard', model='Muse Ember 1.1', group='Muse Ember 1.1', harness='MiniMax Code',
         variant='', title='The Bee Yard in Clover — 60-second loop', prompt='the-bee-yard-in-clover', session='mvs_b5c72c2ec46c4d5c91a627a6f38e152e',
         followups=3, date='09 Dec 2026', build_min=59, kb=725,
         blurb='45 minutes first pass, then 3 follow-ups — 59 minutes of working time.'),
    dict(rel='Muse 1.1/blacksmith-shop.html', slug='muse-ember-1-1-mmc-blacksmith-shop', model='Muse Ember 1.1', group='Muse Ember 1.1', harness='MiniMax Code',
         variant='', title='Blacksmith Shop', prompt='blacksmith-shop-muse-ember-1-1-minimax-code', session='mvs_d1152a256f864bf6a130f0e69284c6dc',
         followups=3, date='12 Dec 2026', build_min=35, kb=732,
         blurb='29 minutes first pass, then 3 follow-ups — 35 minutes of working time.'),
    dict(rel='Muse 1.1/caldera-city.html', slug='muse-ember-1-1-mmc-caldera-city', model='Muse Ember 1.1', group='Muse Ember 1.1', harness='MiniMax Code',
         variant='', title='The Four Signals of Caldera City', prompt='caldera-city', session='mvs_dd481ac3b89a4ab8be14a59e3dc15c63',
         followups=1, date='13 Dec 2026', build_min=36, kb=713,
         blurb='36 minutes first pass, then 1 follow-up — 36 minutes of working time.'),
    dict(rel='Muse 1.1/flamingo-pink-lagoon.html', slug='muse-ember-1-1-mmc-flamingo-pink-lagoon', model='Muse Ember 1.1', group='Muse Ember 1.1', harness='MiniMax Code',
         variant='', title='The Flamingo’s Pink Lagoon', prompt='the-flamingo-s-pink-lagoon', session='mvs_412f352007dd4ec182a3728f4a10f7fe',
         followups=0, date='09 Dec 2026', build_min=15, kb=709,
         blurb='One pass, 15 minutes.'),
    dict(rel='Muse 1.1/lavender-skep-yard.html', slug='muse-ember-1-1-mmc-lavender-skep-yard', model='Muse Ember 1.1', group='Muse Ember 1.1', harness='MiniMax Code',
         variant='', title='The Lavender Skep Yard — a hillside miniature', prompt='the-lavender-skep-yard', session='mvs_7c25b6d9a37b44e5a5816a10e9c12a67',
         followups=1, date='09 Dec 2026', build_min=28, kb=720,
         blurb='23 minutes first pass, then 1 follow-up — 28 minutes of working time.'),
    dict(rel='Muse 1.1/library.html', slug='muse-ember-1-1-mmc-library', model='Muse Ember 1.1', group='Muse Ember 1.1', harness='MiniMax Code',
         variant='', title='Library — Reading Room Miniature', prompt='library-deepseek-v4-1-flash-minimax-code', session='mvs_93d7664b903c47ec8e9bb70b6c92d270',
         followups=3, date='09 Dec 2026', build_min=36, kb=754,
         blurb='29 minutes first pass, then 3 follow-ups — 36 minutes of working time.'),
    dict(rel='Muse 1.1/sky-temple.html', slug='muse-ember-1-1-mmc-sky-temple', model='Muse Ember 1.1', group='Muse Ember 1.1', harness='MiniMax Code',
         variant='', title='Sky Temple — A Floating Pagoda Garden', prompt='pagoda', session='mvs_73cc7f126e204bbaa9c6eef30d864db8',
         followups=4, date='09 Dec 2026', build_min=63, kb=748,
         blurb='45 minutes first pass, then 4 follow-ups — 1 h 3 m of working time.'),
    dict(rel='Qwen4 35B A3B/blacksmith-shop.html', slug='qwen-4-35b-a3b-mmc-blacksmith-shop', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='MiniMax Code',
         variant='', title='Blacksmith Shop', prompt='blacksmith-shop-078', session='mvs_4617e431455749d2a43c65ac209803ed',
         followups=2, date='13 Dec 2026', build_min=48, kb=743,
         blurb='37 minutes first pass, then 2 follow-ups — 48 minutes of working time.'),
    dict(rel='Qwen4 35B A3B/great-wall-of-china.html', slug='qwen-4-35b-a3b-mmc-great-wall-of-china', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='MiniMax Code',
         variant='', title='Great Wall of China — Mutianyu, Beijing', prompt='great-wall-of-china-qwen-4-35b-a3b-minimax-code', session='mvs_cf50da0b2fde475da76239b582e97073',
         followups=5, date='09 Dec 2026', build_min=105, kb=697,
         blurb='1 h 35 m first pass, then 5 follow-ups — 1 h 45 m of working time.'),
    dict(rel='Qwen4 35B A3B/ice-rink.html', slug='qwen-4-35b-a3b-mmc-ice-rink', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='MiniMax Code',
         variant='', title='Ice Rink', prompt='ice-rink-qwen-4-35b-a3b-minimax-code', session='mvs_6e72acb67e0f4718811f5821ac15a79a',
         followups=7, date='09 Dec 2026', build_min=70, kb=689,
         blurb='3 minutes first pass, then 7 follow-ups — 1 h 10 m of working time.'),
    dict(rel='Qwen4 35B A3B/lavender-skep-yard.html', slug='qwen-4-35b-a3b-mmc-lavender-skep-yard', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='MiniMax Code',
         variant='', title='The Lavender Skep Yard', prompt='the-lavender-skep-yard', session='mvs_ffd52452523745e3b24f395e80d6a935',
         followups=2, date='09 Dec 2026', build_min=38, kb=656,
         blurb='0 minutes first pass, then 2 follow-ups — 38 minutes of working time.'),
    dict(rel='Qwen4 35B A3B/sky-temple.html', slug='qwen-4-35b-a3b-mmc-sky-temple', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='MiniMax Code',
         variant='', title='SKY TEMPLE — a floating shrine in the evening sun', prompt='sky-temple-qwen-4-35b-a3b-minimax-code', session='mvs_a1ecc2efd49b492d83c076d089880bb6',
         followups=0, date='09 Dec 2026', build_min=13, kb=703,
         blurb='One pass, -8 minutes.'),
    dict(rel='DeepSeek V4.1 Flash 1017/caldera-city-079.html', slug='deepseek-v4-1-flash-mmc-caldera-city-079', model='DeepSeek V4.1 Flash 1017', group='DeepSeek V4.1 Flash 1017', harness='MiniMax Code',
         variant='', title='The Four Signals of Caldera City — Nº 079', prompt='caldera-city', session='mvs_b1acb0c73d364eb593cdd60c1b54a0ed',
         followups=14, date='13 Dec 2026', build_min=290, kb=817,
         blurb='3 h 48 m first pass, then 14 follow-ups — 4 h 50 m of working time.'),
    dict(rel='MiniMax M4/caldera-city.html', slug='minimax-m4-mmc-caldera-city', model='MiniMax M4', group='MiniMax M4', harness='MiniMax Code',
         variant='', title='The Four Signals of Caldera City', prompt='caldera-city', session='mvs_67b421131771444a8ea98751b52ac7c2',
         followups=0, date='13 Dec 2026', build_min=27, kb=920,
         blurb='One pass, 27 minutes.'),
    dict(rel='Qwen4 35B A3B/caldera-city.html', slug='qwen-4-35b-a3b-mmc-caldera-city', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='MiniMax Code',
         variant='', title='The Four Signals of Caldera City', prompt='caldera-city', session='mvs_d458e9e1656441d581bb63906c99795b',
         followups=0, date='13 Dec 2026', build_min=3, kb=704,
         blurb='The session store holds only the last 3 minutes of this build — a continuation run, so the earlier work is not recorded.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/acorn-harbour.html', slug='deepseek-v4-1-flash-1214-acorn-harbour', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='Acorn Harbour', prompt='acorn-harbour', session='694a700f-dddd-4d96-81cf-ac90b3907f97',
         followups=0, date='14 Dec 2026', build_min=72, kb=912,
         blurb='One pass, 1 h 12 m.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/bakery-blind.html', slug='deepseek-v4-1-flash-1214-bakery-blind', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='The Bakery Blind on Market Street', prompt='bakery-blind-deepseek-v4-1-flash-1017', session='9d057950-0c74-4d25-b89f-d88350227762',
         followups=0, date='14 Dec 2026', build_min=68, kb=894,
         blurb='One pass, 1 h 8 m.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/bell-practice-priory.html', slug='deepseek-v4-1-flash-1214-bell-practice-priory', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='Bell Practice at the Roofless Priory', prompt='the-roofless-priory', session='ce434c6e-cf8e-4007-833d-50035405afd8',
         followups=0, date='14 Dec 2026', build_min=73, kb=878,
         blurb='One pass, 1 h 13 m.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/camera-obscura.html', slug='deepseek-v4-1-flash-1214-camera-obscura', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='The Camera Obscura on the Promenade', prompt='camera-obscura-on-the-promenade', session='93840188-2f90-451c-bb43-21a8f285541b',
         followups=0, date='14 Dec 2026', build_min=69, kb=235,
         blurb='One pass, 1 h 9 m.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/fallen-soldier.html', slug='deepseek-v4-1-flash-1214-fallen-soldier', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='Fallen Soldier', prompt='fallen-soldier-at-the-broken-wall', session='f44f4af4-6444-442b-85dc-75ea5cc7ae60',
         followups=0, date='14 Dec 2026', build_min=68, kb=995,
         blurb='One pass, 1 h 8 m.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/first-hooves-at-the-ford.html', slug='deepseek-v4-1-flash-1214-first-hooves-at-the-ford', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='First Hooves at the Ford', prompt='first-hooves-at-the-ford', session='c858304f-8971-4000-82b1-1db45bb45b84',
         followups=0, date='14 Dec 2026', build_min=56, kb=822,
         blurb='One pass, 56 minutes.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/floating-classroom.html', slug='deepseek-v4-1-flash-1214-floating-classroom', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='The Floating Classroom', prompt='the-floating-classroom', session='734d7e5e-96a6-4d24-ba88-4879677f5145',
         followups=0, date='14 Dec 2026', build_min=97, kb=975,
         blurb='One pass, 1 h 37 m.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/great-wall-of-china.html', slug='deepseek-v4-1-flash-1214-great-wall-of-china', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='Great Wall of China', prompt='great-wall-of-china', session='a90cb434-24ef-44da-9507-8824b58a299b',
         followups=0, date='14 Dec 2026', build_min=45, kb=108,
         blurb='One pass, 45 minutes.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/honeycomb-water-meadow.html', slug='deepseek-v4-1-flash-1214-honeycomb-water-meadow', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='The Honeycomb Water Meadow', prompt='the-honeycomb-water-meadow', session='a712e8d7-756f-471d-a776-76f99a6e7eb5',
         followups=0, date='14 Dec 2026', build_min=66, kb=828,
         blurb='One pass, 1 h 6 m.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/linen-on-the-bleaching-green.html', slug='deepseek-v4-1-flash-1214-linen-on-the-bleaching-green', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='Linen on the Bleaching Green', prompt='linen-on-the-bleaching-green', session='308d9523-ea61-4bf7-b3db-7e699a39fd6a',
         followups=0, date='14 Dec 2026', build_min=73, kb=879,
         blurb='One pass, 1 h 13 m.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/Parthenon-Acropolis.html', slug='deepseek-v4-1-flash-1214-parthenon-acropolis', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='Parthenon', prompt='parthenon', session='3e632c7a-99b4-41c7-9bce-6433a80ee63e',
         followups=0, date='14 Dec 2026', build_min=68, kb=900,
         blurb='One pass, 1 h 8 m.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/sledge-track-at-birch-fold.html', slug='deepseek-v4-1-flash-1214-sledge-track-at-birch-fold', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='The Sledge Track at Birch Fold', prompt='the-sledge-track', session='1552c035-e4cf-49fa-ace8-87eed4bb9038',
         followups=0, date='14 Dec 2026', build_min=50, kb=830,
         blurb='One pass, 50 minutes.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/tea-at-the-canoe-bivouac.html', slug='deepseek-v4-1-flash-1214-tea-at-the-canoe-bivouac', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='Tea at the Canoe Bivouac', prompt='tea-at-the-canoe-bivouac', session='9b5a6b63-3982-4556-bb92-3def6b4d8a08',
         followups=0, date='14 Dec 2026', build_min=62, kb=882,
         blurb='One pass, 1 h 2 m.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/the-pagoda.html', slug='deepseek-v4-1-flash-1214-the-pagoda', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='THE PAGODA', prompt='pagoda', session='4be01a05-6b79-41f6-8f6d-81dd5ef54067',
         followups=0, date='14 Dec 2026', build_min=53, kb=872,
         blurb='One pass, 53 minutes.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/watch-repair-shop.html', slug='deepseek-v4-1-flash-1214-watch-repair-shop', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='Watch Repair Shop', prompt='watch-repair-shop', session='bf338e02-4ded-45da-b6fe-74ef822a4dff',
         followups=0, date='14 Dec 2026', build_min=94, kb=273,
         blurb='One pass, 1 h 34 m.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/library/Library.html', slug='deepseek-v4-1-flash-1214-library', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='Library', prompt='library', session='f58d28cc-e7c3-4262-a260-cfff1cb66673',
         followups=0, date='14 Dec 2026', build_min=81, kb=945,
         blurb='One pass, 1 h 21 m.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/racks-at-cod-sound.html', slug='deepseek-v4-1-flash-1214-racks-at-cod-sound', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='The Racks at Cod Sound', prompt='the-racks-at-cod-sound', session='6d3aa3a3-2ff3-4b2e-947a-3ce91a811f74',
         followups=0, date='15 Dec 2026', build_min=53, kb=924,
         blurb='One pass, 53 minutes.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/ropemakers-mile.html', slug='deepseek-v4-1-flash-1214-ropemakers-mile', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='The Ropemaker’s Mile', prompt='the-ropemaker-s-mile', session='253ee460-4313-42ad-88d5-430c669f7532',
         followups=0, date='15 Dec 2026', build_min=63, kb=968,
         blurb='One pass, 1 h 3 m.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/sunflower-labyrinth.html', slug='deepseek-v4-1-flash-1214-sunflower-labyrinth', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='The Sunflower Labyrinth', prompt='sunflower-labyrinth', session='573272aa-2c02-4ab5-a020-c1a50fb04091',
         followups=0, date='15 Dec 2026', build_min=52, kb=913,
         blurb='One pass, 52 minutes.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/the-indigomakers-kasbah.html', slug='deepseek-v4-1-flash-1214-the-indigomakers-kasbah', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='The Indigomakers’ Kasbah', prompt='the-indigomakers-kasbah', session='113233d7-7f0b-44e0-b444-9c0473be69d3',
         followups=0, date='15 Dec 2026', build_min=71, kb=973,
         blurb='One pass, 1 h 11 m.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/the-peloton-at-lake-aveline.html', slug='deepseek-v4-1-flash-1214-the-peloton-at-lake-aveline', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='The Peloton at Lake Aveline', prompt='the-peloton-at-lake-aveline', session='87125b22-1bcd-45d8-813b-7232f8751e1a',
         followups=0, date='15 Dec 2026', build_min=99, kb=926,
         blurb='One pass, 1 h 39 m.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/the-river-hippodrome.html', slug='deepseek-v4-1-flash-1214-the-river-hippodrome', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='The River Hippodrome', prompt='the-river-hippodrome', session='c558cf85-a07c-4c2b-afdc-4845e6846b2c',
         followups=0, date='15 Dec 2026', build_min=64, kb=917,
         blurb='One pass, 1 h 4 m.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/wind-farm-service-run.html', slug='deepseek-v4-1-flash-1214-wind-farm-service-run', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='The Wind-Farm Service Run', prompt='the-wind-farm-service-run', session='7b5ba0e2-93aa-4273-b653-d15ea7d058a5',
         followups=0, date='15 Dec 2026', build_min=50, kb=867,
         blurb='One pass, 50 minutes.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/wind-wheels-at-the-soda-flats.html', slug='deepseek-v4-1-flash-1214-wind-wheels-at-the-soda-flats', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='Wind Wheels at the Soda Flats', prompt='wind-wheels-at-the-soda-flats', session='403eb702-b54b-44f9-9165-dcb5104778f1',
         followups=0, date='15 Dec 2026', build_min=79, kb=848,
         blurb='One pass, 1 h 19 m.'),
    dict(rel='DeepSeek 1214 Maya XS/sky-temple.html', slug='deepseek-1214-maya-xs-sky-temple', model='DeepSeek 1214', group='DeepSeek 1214', harness='DeepSeek Harness',
         variant='Maya XS', title='THE PAGODA', prompt='pagoda', session='4cae89ca-a548-4b1a-87fd-8b9934919c16',
         followups=0, date='16 Dec 2026', build_min=282, kb=811,
         blurb='One pass, 4 h 42 m.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/airport-boarding-gates.mp4', slug='deepseek-v4-1-flash-1214-airport-boarding-gates', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='Airport Boarding Gates', prompt='airport-boarding-gates', session='f6fb489c-2f99-4d48-8241-84df622d6043',
         followups=4, date='16 Dec 2026', build_min=828, kb=58439,
         blurb='9 h 11 m first pass, then 4 follow-ups — 13 h 48 m of working time.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/aquarium-tunnel.mp4', slug='deepseek-v4-1-flash-1214-aquarium-tunnel', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='Aquarium Tunnel', prompt='aquarium-tunnel', session='2e03b015-6485-4cc9-bded-34c04678c071',
         followups=9, date='17 Dec 2026', build_min=672, kb=66918,
         blurb='4 h 12 m first pass, then 9 follow-ups — 11 h 12 m of working time.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/castle-great-hall.mp4', slug='deepseek-v4-1-flash-1214-castle-great-hall', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='Castle Great Hall', prompt='castle-great-hall', session='c570de86-283a-4956-a1dc-2893a8c53982',
         followups=17, date='16 Dec 2026', build_min=559, kb=54431,
         blurb='3 h 59 m first pass, then 17 follow-ups — 9 h 19 m of working time.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/grand-railway-station.mp4', slug='deepseek-v4-1-flash-1214-grand-railway-station', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='Grand Railway Station', prompt='grand-railway-station', session='35c3c2e6-5ea0-45fb-9e35-cafa8e370b5a',
         followups=6, date='17 Dec 2026', build_min=429, kb=44955,
         blurb='2 h 10 m first pass, then 6 follow-ups — 7 h 9 m of working time.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/indoor-shopping-centre.mp4', slug='deepseek-v4-1-flash-1214-indoor-shopping-centre', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='Indoor Shopping Centre', prompt='indoor-shopping-centre', session='20c4550c-bfae-467a-a338-c53598e99cf7',
         followups=3, date='17 Dec 2026', build_min=611, kb=48641,
         blurb='5 h 41 m first pass, then 3 follow-ups — 10 h 11 m of working time.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/medieval-cloth-market.mp4', slug='deepseek-v4-1-flash-1214-medieval-cloth-market', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='Medieval Cloth Market', prompt='medieval-cloth-market', session='92a819c3-742a-46bb-a09f-649427008232',
         followups=2, date='16 Dec 2026', build_min=394, kb=71302,
         blurb='3 h 6 m first pass, then 2 follow-ups — 6 h 34 m of working time.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/restaurant-street.mp4', slug='deepseek-v4-1-flash-1214-restaurant-street', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='Restaurant Street', prompt='restaurant-street', session='f4ce0eed-35c3-46cd-bd93-e491606b852c',
         followups=3, date='16 Dec 2026', build_min=591, kb=69361,
         blurb='5 h 37 m first pass, then 3 follow-ups — 9 h 51 m of working time.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/cyberpunk-city.mp4', slug='deepseek-v4-1-flash-1214-cyberpunk-city', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='Cyberpunk City', prompt='cyberpunk-city', session='8cb95ba8-561c-4e1e-b9f6-ed59ac338437',
         followups=5, date='17 Dec 2026', build_min=818, kb=35512,
         blurb='6 h 44 m first pass, then 5 follow-ups — 13 h 38 m of working time.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/army-base.mp4', slug='deepseek-v4-1-flash-1214-army-base', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='Army Base', prompt='army-base', session='50e44715-beff-45e0-b1d3-d567284ad8b3',
         followups=5, date='17 Dec 2026', build_min=610, kb=85690,
         blurb='6 h 45 m first pass, then 5 follow-ups — 10 h 10 m of working time.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/backstage-at-the-opera.mp4', slug='deepseek-v4-1-flash-1214-backstage-at-the-opera', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='Backstage at the Opera', prompt='backstage-at-the-opera', session='aafea967-44ba-445a-baac-82e7c3194170',
         followups=3, date='17 Dec 2026', build_min=524, kb=39762,
         blurb='2 h 58 m first pass, then 3 follow-ups — 8 h 44 m of working time.'),
    dict(rel='Mistral 5 Flash/sky-temple.html', slug='mistral-5-flash-sky-temple', model='Mistral 5 Flash', group='Mistral 5 Flash', harness='DeepSeek Harness',
         variant='', title='THE PAGODA', prompt='pagoda', session='89a461ce-4bce-4815-8565-ace733bb9095',
         followups=0, date='17 Dec 2026', build_min=53, kb=687,
         blurb='One pass, 53 minutes.'),
    dict(rel='Mistral 5 Nano/sky-temple.html', slug='mistral-5-nano-sky-temple', model='Mistral 5 Nano', group='Mistral 5 Nano', harness='DeepSeek Harness',
         variant='', title='THE PAGODA', prompt='pagoda', session='2920480c-5865-4bd7-bd7d-0dd22af76ef9',
         followups=0, date='17 Dec 2026', build_min=89, kb=665,
         blurb='One pass, 1 h 29 m.'),
    dict(rel='DeepSeek 1214 Maya XS/honeycomb-water-meadow.html', slug='deepseek-1214-maya-xs-honeycomb-water-meadow', model='DeepSeek 1214', group='DeepSeek 1214', harness='DeepSeek Harness',
         variant='Maya XS', title='The Honeycomb Water Meadow', prompt='the-honeycomb-water-meadow', session='fe389811-e8db-4bdb-874f-c6027006c9fb',
         followups=0, date='17 Dec 2026', build_min=193, kb=757,
         blurb='One pass, 3 h 13 m.'),
    dict(rel='DeepSeek 1214 Maya XS/tea-at-the-canoe-bivouac.html', slug='deepseek-1214-maya-xs-tea-at-the-canoe-bivouac', model='DeepSeek 1214', group='DeepSeek 1214', harness='DeepSeek Harness',
         variant='Maya XS', title='Tea at the Canoe Bivouac', prompt='tea-at-the-canoe-bivouac', session='15bef22a-ee8c-4e3b-93a3-e5ab10756c64',
         followups=0, date='17 Dec 2026', build_min=268, kb=787,
         blurb='One pass, 4 h 28 m.'),
    dict(rel='Mistral 5 Flash/indigomakers-kasbah.html', slug='mistral-5-flash-indigomakers-kasbah', model='Mistral 5 Flash', group='Mistral 5 Flash', harness='DeepSeek Harness',
         variant='', title='The Indigomakers’ Kasbah', prompt='the-indigomakers-kasbah', session='f80539a2-914a-437c-a18d-ab911369358d',
         followups=1, date='17 Dec 2026', build_min=181, kb=724,
         blurb='2 h 32 m first pass, then 1 follow-up — 3 h 1 m of working time.'),
    dict(rel='Mistral 5 Flash/lake-aveline.html', slug='mistral-5-flash-lake-aveline', model='Mistral 5 Flash', group='Mistral 5 Flash', harness='DeepSeek Harness',
         variant='', title='The Peloton at Lake Aveline', prompt='the-peloton-at-lake-aveline', session='950eedcc-cf55-40d9-9cfb-f9ed5f2516bb',
         followups=4, date='18 Dec 2026', build_min=194, kb=729,
         blurb='1 h 35 m first pass, then 4 follow-ups — 3 h 14 m of working time.'),
    dict(rel='Mistral 5 Flash/sunflower-labyrinth.html', slug='mistral-5-flash-sunflower-labyrinth', model='Mistral 5 Flash', group='Mistral 5 Flash', harness='DeepSeek Harness',
         variant='', title='The Sunflower Labyrinth', prompt='sunflower-labyrinth', session='7f65f822-6909-47f0-9067-8ab019d1b851',
         followups=3, date='17 Dec 2026', build_min=116, kb=710,
         blurb='1 h 24 m first pass, then 3 follow-ups — 1 h 56 m of working time.'),
    dict(rel='Mistral 5 Nano/indigomakers-kasbah.html', slug='mistral-5-nano-indigomakers-kasbah', model='Mistral 5 Nano', group='Mistral 5 Nano', harness='DeepSeek Harness',
         variant='', title='The Indigomakers’ Kasbah', prompt='the-indigomakers-kasbah', session='266a5b24-206d-4d43-b170-6e03ac2b905f',
         followups=1, date='17 Dec 2026', build_min=70, kb=662,
         blurb='49 minutes first pass, then 1 follow-up — 1 h 10 m of working time.'),
    dict(rel='Mistral 5 Nano/peloton-lake-aveline.html', slug='mistral-5-nano-peloton-lake-aveline', model='Mistral 5 Nano', group='Mistral 5 Nano', harness='DeepSeek Harness',
         variant='', title='The Peloton at Lake Aveline', prompt='the-peloton-at-lake-aveline', session='4a4785da-1554-455d-b1ae-51591d8044b1',
         followups=1, date='17 Dec 2026', build_min=118, kb=661,
         blurb='1 h 21 m first pass, then 1 follow-up — 1 h 58 m of working time.'),
    dict(rel='Mistral 5 Nano/sunflower-labyrinth.html', slug='mistral-5-nano-sunflower-labyrinth', model='Mistral 5 Nano', group='Mistral 5 Nano', harness='DeepSeek Harness',
         variant='', title='The Sunflower Labyrinth', prompt='sunflower-labyrinth', session='810a476c-c4d4-44ee-b7de-a19e50009dc2',
         followups=1, date='17 Dec 2026', build_min=151, kb=666,
         blurb='1 h 56 m first pass, then 1 follow-up — 2 h 31 m of working time.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/clapwater-bastion.html', slug='deepseek-v4-1-flash-1214-clapwater-bastion', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='Clapwater Bastion', prompt='clapwater-bastion', session='6ba4347e-db89-4721-8c93-c62ee6a4dbc4',
         followups=0, date='19 Dec 2026', build_min=90, kb=834,
         blurb='One pass, 1 h 30 m.'),
    dict(rel='Muse Glimmer 1.5/Lavender-Skep-Yard.html', slug='muse-glimmer-1-5-lavender-skep-yard', model='Muse Glimmer 1.5', group='Muse Glimmer 1.5', harness='DeepSeek Harness',
         variant='', title='The Lavender Skep Yard', prompt='lavender-skep-yard', session='870df1a2-f890-47b6-aaf0-ab0e20047b39',
         followups=1, date='19 Dec 2026', build_min=22, kb=695,
         blurb='18 minutes first pass, then 1 follow-up — 22 minutes of working time.'),
    dict(rel='Muse Glimmer 1.5/Rain-in-the-Dovecote-Court.html', slug='muse-glimmer-1-5-rain-in-the-dovecote-court', model='Muse Glimmer 1.5', group='Muse Glimmer 1.5', harness='DeepSeek Harness',
         variant='', title='Rain in the Dovecote Court', prompt='rain-in-the-dovecote-court', session='380db7af-7123-49f3-a921-4979922b3a16',
         followups=3, date='19 Dec 2026', build_min=31, kb=701,
         blurb='15 minutes first pass, then 3 follow-ups — 31 minutes of working time.'),
    dict(rel='Muse Glimmer 1.5/sky-temple.html', slug='muse-glimmer-1-5-sky-temple', model='Muse Glimmer 1.5', group='Muse Glimmer 1.5', harness='DeepSeek Harness',
         variant='', title='THE PAGODA', prompt='pagoda', session='e4c9a531-2421-48cb-8fc7-f51b9478f546',
         followups=11, date='19 Dec 2026', build_min=55, kb=703,
         blurb='14 minutes first pass, then 11 follow-ups — 55 minutes of working time.'),
    dict(rel='Muse Glimmer 1.5/The-Meander-That-Changed-Its-Mind.html', slug='muse-glimmer-1-5-the-meander-that-changed-its-mind', model='Muse Glimmer 1.5', group='Muse Glimmer 1.5', harness='DeepSeek Harness',
         variant='', title='The Meander That Changed Its Mind', prompt='the-meander-that-changed-its-mind', session='23c80123-cade-46f9-b576-e288fb2c26f7',
         followups=2, date='19 Dec 2026', build_min=22, kb=695,
         blurb='14 minutes first pass, then 2 follow-ups — 22 minutes of working time.'),
    dict(rel='Qwen 4 35B A3B/acorn-harbour.html', slug='qwen-4-35b-a3b-acorn-harbour', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='Acorn Harbour', prompt='acorn-harbour', session='0e659632-ca09-436a-b96a-6123f2d4bbac',
         followups=0, date='19 Dec 2026', build_min=113, kb=716,
         blurb='One pass, 1 h 53 m.'),
    dict(rel='Qwen 4 35B A3B/alder-island-chain-ferry.html', slug='qwen-4-35b-a3b-alder-island-chain-ferry', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='Alder Island Chain Ferry', prompt='alder-island-chain-ferry', session='c3d9ab45-d58d-4999-89b0-73b0e4705d65',
         followups=0, date='19 Dec 2026', build_min=63, kb=678,
         blurb='One pass, 1 h 3 m.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/attic-railway.mp4', slug='deepseek-v4-1-flash-1214-attic-railway', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='Attic Railway', prompt='attic-railway', session='e652df8c-ea1a-4c6d-928d-3ac1f3b3204d',
         followups=3, date='19 Dec 2026', build_min=248, kb=40996,
         blurb='40 minutes first pass, then 3 follow-ups — 4 h 8 m of working time.'),
    dict(rel='Minimax M4/m4 cloud-garden.mp4', slug='minimax-m4-m4-cloud-garden', model='MiniMax M4', group='MiniMax M4', harness='DeepSeek Harness',
         variant='', title='Cloud Garden', prompt='cloud-garden', session='676ed279-b485-431f-acd6-9d7137c11f59',
         followups=20, date='19 Dec 2026', build_min=564, kb=38054,
         blurb='2 h 53 m first pass, then 20 follow-ups — 9 h 24 m of working time.'),
    dict(rel='Mistral 5 Nano/nano cloud-garden.mp4', slug='mistral-5-nano-nano-cloud-garden', model='Mistral 5 Nano', group='Mistral 5 Nano', harness='DeepSeek Harness',
         variant='', title='nano cloud-garden', prompt='nano-cloud-garden', session='6cce7fbd-0bb5-43d7-b2fc-3d3478172508',
         followups=0, date='19 Dec 2026', build_min=4, kb=41016,
         blurb='One pass, 4 minutes.'),
    dict(rel='Qwen 4 35B A3B/butterfly-winter-garden.mp4', slug='qwen-4-35b-a3b-butterfly-winter-garden', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='Butterfly Winter Garden', prompt='butterfly-winter-garden', session='4325cd95-5b40-49d4-a159-60632703ad2a',
         followups=22, date='19 Dec 2026', build_min=507, kb=24644,
         blurb='2 h 15 m first pass, then 22 follow-ups — 8 h 27 m of working time.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/alder-island-chain-ferry.html', slug='deepseek-v4-1-flash-1214-alder-island-chain-ferry', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='Alder Island Chain Ferry', prompt='alder-island-chain-ferry', session='89ea5700-1e4c-4b3d-b5fc-4a86a9eb54e3',
         followups=1, date='20 Dec 2026', build_min=64, kb=845,
         blurb='1 h first pass, then 1 follow-up — 1 h 4 m of working time.'),
    dict(rel='Muse Glimmer 1.5/Alder-Island-Chain-Ferry.html', slug='muse-glimmer-1-5-alder-island-chain-ferry', model='Muse Glimmer 1.5', group='Muse Glimmer 1.5', harness='DeepSeek Harness',
         variant='', title='Alder Island Chain Ferry', prompt='alder-island-chain-ferry', session='1887e66a-7f77-40b0-b284-f114a1770304',
         followups=3, date='20 Dec 2026', build_min=65, kb=700,
         blurb='28 minutes first pass, then 3 follow-ups — 1 h 5 m of working time.'),
    dict(rel='Muse Glimmer 1.5/clapwater-bastion.html', slug='muse-glimmer-1-5-clapwater-bastion', model='Muse Glimmer 1.5', group='Muse Glimmer 1.5', harness='DeepSeek Harness',
         variant='', title='Clapwater Bastion', prompt='clapwater-bastion', session='5d92b835-4723-45e7-a001-5f4690d7ad2b',
         followups=3, date='20 Dec 2026', build_min=27, kb=1277,
         blurb='13 minutes first pass, then 3 follow-ups — 27 minutes of working time.'),
    dict(rel='Qwen 4 35B A3B/clapwater-bastion.html', slug='qwen-4-35b-a3b-clapwater-bastion', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='Clapwater Bastion', prompt='clapwater-bastion', session='2adbe001-ad21-42b5-8275-1285b8b48eb4',
         followups=2, date='20 Dec 2026', build_min=64, kb=664,
         blurb='42 minutes first pass, then 2 follow-ups — 1 h 4 m of working time.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/chapel-on-the-quaking-bog.html', slug='deepseek-v4-1-flash-1214-chapel-on-the-quaking-bog', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='The Chapel on the Quaking Bog', prompt='the-chapel-on-the-quaking-bog', session='54c0bb1a-f198-4c9e-81fb-15a06c696921',
         followups=0, date='20 Dec 2026', build_min=118, kb=886,
         blurb='One pass, 1 h 58 m.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/cranberry-corral.html', slug='deepseek-v4-1-flash-1214-cranberry-corral', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='The Cranberry Corral', prompt='the-cranberry-corral', session='c8713041-bd6f-4b33-9a79-3439bcadd7a5',
         followups=0, date='20 Dec 2026', build_min=117, kb=827,
         blurb='One pass, 1 h 57 m.'),
    dict(rel='Mistral 5 Nano/chapel-quaking-bog.html', slug='mistral-5-nano-chapel-quaking-bog', model='Mistral 5 Nano', group='Mistral 5 Nano', harness='DeepSeek Harness',
         variant='', title='The Chapel on the Quaking Bog', prompt='the-chapel-on-the-quaking-bog', session='5ca6a233-a342-4e4e-b48c-74b1b68fdb29',
         followups=1, date='20 Dec 2026', build_min=18, kb=658,
         blurb='10 minutes first pass, then 1 follow-up — 18 minutes of working time.'),
    dict(rel='Mistral 5 Nano/cranberry-corral.html', slug='mistral-5-nano-cranberry-corral', model='Mistral 5 Nano', group='Mistral 5 Nano', harness='DeepSeek Harness',
         variant='', title='The Cranberry Corral', prompt='the-cranberry-corral', session='30d05fa9-acab-41dd-84f6-6568ade9cae9',
         followups=1, date='20 Dec 2026', build_min=23, kb=641,
         blurb='13 minutes first pass, then 1 follow-up — 23 minutes of working time.'),
    dict(rel='Muse Glimmer 1.5/Chapel-on-Quaking-Bog.html', slug='muse-glimmer-1-5-chapel-on-quaking-bog', model='Muse Glimmer 1.5', group='Muse Glimmer 1.5', harness='DeepSeek Harness',
         variant='', title='The Chapel on the Quaking Bog', prompt='the-chapel-on-the-quaking-bog', session='bee616a0-284b-4040-a200-ed7ed83caf08',
         followups=6, date='20 Dec 2026', build_min=50, kb=705,
         blurb='35 minutes first pass, then 6 follow-ups — 50 minutes of working time.'),
    dict(rel='Muse Glimmer 1.5/The-Cranberry-Corral.html', slug='muse-glimmer-1-5-the-cranberry-corral', model='Muse Glimmer 1.5', group='Muse Glimmer 1.5', harness='DeepSeek Harness',
         variant='', title='The Cranberry Corral', prompt='the-cranberry-corral', session='1877e7bd-84ea-4da9-a946-420a1b7e3981',
         followups=5, date='20 Dec 2026', build_min=76, kb=704,
         blurb='57 minutes first pass, then 5 follow-ups — 1 h 16 m of working time.'),
    dict(rel='Qwen 4 35B A3B/cranberry-corral.html', slug='qwen-4-35b-a3b-cranberry-corral', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='The Cranberry Corral', prompt='the-cranberry-corral', session='628e198a-a400-4c0f-8ef2-e12190498fe1',
         followups=0, date='20 Dec 2026', build_min=78, kb=673,
         blurb='One pass, 1 h 18 m.'),
    dict(rel='Qwen 4 35B A3B/the-chapel-on-the-quaking-bog.html', slug='qwen-4-35b-a3b-the-chapel-on-the-quaking-bog', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='The Chapel on the Quaking Bog', prompt='the-chapel-on-the-quaking-bog', session='3763f9e9-73b4-4361-9afa-b59ed2becc23',
         followups=5, date='20 Dec 2026', build_min=94, kb=676,
         blurb='39 minutes first pass, then 5 follow-ups — 1 h 34 m of working time.'),
    dict(rel='Mistral 5 Nano/clover-amphitheatre.html', slug='mistral-5-nano-clover-amphitheatre', model='Mistral 5 Nano', group='Mistral 5 Nano', harness='DeepSeek Harness',
         variant='', title='Clover in the Amphitheatre', prompt='clover-in-the-amphitheatre', session='fb29786e-8fe1-4f25-a1da-3437c73b0ca3',
         followups=1, date='21 Dec 2026', build_min=48, kb=658,
         blurb='36 minutes first pass, then 1 follow-up — 48 minutes of working time.'),
    dict(rel='Mistral 5 Nano/island-that-makes-its-own-weather.html', slug='mistral-5-nano-island-that-makes-its-own-weather', model='Mistral 5 Nano', group='Mistral 5 Nano', harness='DeepSeek Harness',
         variant='', title='The Island That Makes Its Own Weather', prompt='the-island-that-makes-its-own-weather', session='72a18056-6e8a-4d2e-9b3a-5440b676085c',
         followups=1, date='21 Dec 2026', build_min=112, kb=651,
         blurb='1 h 21 m first pass, then 1 follow-up — 1 h 52 m of working time.'),
    dict(rel='Mistral 5 Nano/kites-over-the-jute-bank.html', slug='mistral-5-nano-kites-over-the-jute-bank', model='Mistral 5 Nano', group='Mistral 5 Nano', harness='DeepSeek Harness',
         variant='', title='Kites over the Jute Bank', prompt='kites-over-the-jute-bank', session='7ae1c341-ae98-4e37-b16b-01767326572b',
         followups=0, date='20 Dec 2026', build_min=35, kb=647,
         blurb='One pass, 35 minutes.'),
    dict(rel='Mistral 5 Nano/little-flag-fen-regatta.html', slug='mistral-5-nano-little-flag-fen-regatta', model='Mistral 5 Nano', group='Mistral 5 Nano', harness='DeepSeek Harness',
         variant='', title='Little Flag Fen Regatta', prompt='little-flag-fen-regatta', session='80eec0ee-dd72-44af-9c59-6d020df68095',
         followups=2, date='21 Dec 2026', build_min=92, kb=655,
         blurb='50 minutes first pass, then 2 follow-ups — 1 h 32 m of working time.'),
    dict(rel='Mistral 5 Nano/nine-yards-of-links.html', slug='mistral-5-nano-nine-yards-of-links', model='Mistral 5 Nano', group='Mistral 5 Nano', harness='DeepSeek Harness',
         variant='', title='Nine Yards of Links', prompt='nine-yards-of-links', session='e9ae77b0-0dfa-4dd8-ab88-22e084a87b84',
         followups=0, date='20 Dec 2026', build_min=46, kb=654,
         blurb='One pass, 46 minutes.'),
    dict(rel='Mistral 5 Nano/ochre-potters-bank.html', slug='mistral-5-nano-ochre-potters-bank', model='Mistral 5 Nano', group='Mistral 5 Nano', harness='DeepSeek Harness',
         variant='', title='Ochre Potter’s Bank', prompt='ochre-potter-s-bank', session='20497e85-445a-4a61-8f61-948d1fdfbf6d',
         followups=1, date='21 Dec 2026', build_min=98, kb=662,
         blurb='46 minutes first pass, then 1 follow-up — 1 h 38 m of working time.'),
    dict(rel='Mistral 5 Nano/sunflower-bowl.html', slug='mistral-5-nano-sunflower-bowl', model='Mistral 5 Nano', group='Mistral 5 Nano', harness='DeepSeek Harness',
         variant='', title='Hail at the Sunflower Bowl', prompt='hail-at-the-sunflower-bowl', session='c5561130-478d-42ed-875a-c33d22ec420b',
         followups=0, date='20 Dec 2026', build_min=39, kb=655,
         blurb='One pass, 39 minutes.'),
    dict(rel='Mistral 5 Nano/swan-boats-reed-fair.html', slug='mistral-5-nano-swan-boats-reed-fair', model='Mistral 5 Nano', group='Mistral 5 Nano', harness='DeepSeek Harness',
         variant='', title='Swan Boats at the Reed Fair', prompt='swan-boats-at-the-reed-fair', session='2f884f0c-81ae-4401-afc3-bcc64d8e7ec0',
         followups=0, date='20 Dec 2026', build_min=75, kb=653,
         blurb='One pass, 1 h 15 m.'),
    dict(rel='Mistral 5 Nano/the-glass-minnow-spring.html', slug='mistral-5-nano-the-glass-minnow-spring', model='Mistral 5 Nano', group='Mistral 5 Nano', harness='DeepSeek Harness',
         variant='', title='The Glass Minnow Spring', prompt='the-glass-minnow-spring-mistral-5-nano', session='ae9740c4-77a5-4b4f-b2dc-3f2b71ad26b5',
         followups=1, date='21 Dec 2026', build_min=43, kb=661,
         blurb='27 minutes first pass, then 1 follow-up — 43 minutes of working time.'),
    dict(rel='Mistral 5 Nano/bee-yard-in-clover.html', slug='mistral-5-nano-bee-yard-in-clover', model='Mistral 5 Nano', group='Mistral 5 Nano', harness='DeepSeek Harness',
         variant='', title='The Bee Yard in Clover', prompt='the-bee-yard-in-clover', session='0ebc2e7b-2905-490d-9f3c-b362fd2ac2d7',
         followups=1, date='21 Dec 2026', build_min=25, kb=649,
         blurb='17 minutes first pass, then 1 follow-up — 25 minutes of working time.'),
    dict(rel='Mistral 5 Nano/canal-bridge.html', slug='mistral-5-nano-canal-bridge', model='Mistral 5 Nano', group='Mistral 5 Nano', harness='DeepSeek Harness',
         variant='', title='Canal Bridge', prompt='canal-bridge', session='50f92bf1-7b67-4dfe-b2f2-cad4164cbf16',
         followups=1, date='21 Dec 2026', build_min=83, kb=661,
         blurb='1 h 11 m first pass, then 1 follow-up — 1 h 23 m of working time.'),
    dict(rel='Mistral 5 Nano/gull-steps.html', slug='mistral-5-nano-gull-steps', model='Mistral 5 Nano', group='Mistral 5 Nano', harness='DeepSeek Harness',
         variant='', title='The Lift at Gull Steps', prompt='lift-at-gull-steps', session='a8b1ff99-7252-43cc-85a9-455413ea6121',
         followups=1, date='21 Dec 2026', build_min=35, kb=640,
         blurb='20 minutes first pass, then 1 follow-up — 35 minutes of working time.'),
    dict(rel='Mistral 5 Nano/melon-house.html', slug='mistral-5-nano-melon-house', model='Mistral 5 Nano', group='Mistral 5 Nano', harness='DeepSeek Harness',
         variant='', title='The Melon House at Noon', prompt='melon-house', session='d58b39bf-99d6-4504-a90c-cf74f6676689',
         followups=0, date='21 Dec 2026', build_min=21, kb=648,
         blurb='One pass, 21 minutes.'),
    dict(rel='Mistral 5 Nano/public-phone.html', slug='mistral-5-nano-public-phone', model='Mistral 5 Nano', group='Mistral 5 Nano', harness='DeepSeek Harness',
         variant='', title='Public Phone', prompt='public-phone', session='baed98fc-1497-463e-b66f-81b3a7213f02',
         followups=2, date='21 Dec 2026', build_min=30, kb=682,
         blurb='1 minute first pass, then 2 follow-ups — 30 minutes of working time.'),
    dict(rel='Mistral 5 Nano/satellite-dish.html', slug='mistral-5-nano-satellite-dish', model='Mistral 5 Nano', group='Mistral 5 Nano', harness='DeepSeek Harness',
         variant='', title='Satellite Dish', prompt='satellite-dish', session='6effd079-397c-413b-9707-47900c13022e',
         followups=1, date='21 Dec 2026', build_min=58, kb=659,
         blurb='45 minutes first pass, then 1 follow-up — 58 minutes of working time.'),
    dict(rel='Mistral 5 Nano/signal-box.html', slug='mistral-5-nano-signal-box', model='Mistral 5 Nano', group='Mistral 5 Nano', harness='DeepSeek Harness',
         variant='', title='Signal Box', prompt='signal-box', session='e7b65ba7-d4e1-4b9d-b08b-1e47196a17ce',
         followups=3, date='21 Dec 2026', build_min=54, kb=721,
         blurb='1 minute first pass, then 3 follow-ups — 54 minutes of working time.'),
    dict(rel='Mistral 5 Nano/steam-under-the-chestnuts.html', slug='mistral-5-nano-steam-under-the-chestnuts', model='Mistral 5 Nano', group='Mistral 5 Nano', harness='DeepSeek Harness',
         variant='', title='Steam Under the Chestnuts', prompt='steam-under-the-chestnuts', session='a1b1a37c-a2a2-4edc-a000-064bc7a84131',
         followups=0, date='21 Dec 2026', build_min=19, kb=636,
         blurb='One pass, 19 minutes.'),
    dict(rel='Mistral 5 Nano/sunday-tennis-rally.html', slug='mistral-5-nano-sunday-tennis-rally', model='Mistral 5 Nano', group='Mistral 5 Nano', harness='DeepSeek Harness',
         variant='', title='The Sunday Tennis Rally', prompt='tennis-rally', session='1d74970d-cd7a-4fba-a344-3729b29342b7',
         followups=1, date='21 Dec 2026', build_min=19, kb=655,
         blurb='14 minutes first pass, then 1 follow-up — 19 minutes of working time.'),
    dict(rel='Mistral 5 Nano/the-sails-at-chalk-hill.html', slug='mistral-5-nano-the-sails-at-chalk-hill', model='Mistral 5 Nano', group='Mistral 5 Nano', harness='DeepSeek Harness',
         variant='', title='The Sails at Chalk Hill', prompt='the-sails-at-chalk-hill', session='5f2c16cc-e5f3-448a-9899-d643ec5f5e02',
         followups=1, date='21 Dec 2026', build_min=22, kb=649,
         blurb='16 minutes first pass, then 1 follow-up — 22 minutes of working time.'),
    dict(rel='Mistral 5 Nano/victoria-falls.html', slug='mistral-5-nano-victoria-falls', model='Mistral 5 Nano', group='Mistral 5 Nano', harness='DeepSeek Harness',
         variant='', title='Victoria Falls', prompt='victoria-falls', session='535a0937-21f5-4a78-be25-91245e381b42',
         followups=1, date='21 Dec 2026', build_min=148, kb=671,
         blurb='1 h 26 m first pass, then 1 follow-up — 2 h 28 m of working time.'),
    dict(rel='Mistral 5 Nano/barge-horse-towpath.html', slug='mistral-5-nano-barge-horse-towpath', model='Mistral 5 Nano', group='Mistral 5 Nano', harness='DeepSeek Harness',
         variant='', title='The Barge Horse’s Towpath', prompt='the-barge-horse-s-towpath', session='88d278c4-9154-41ee-8b87-98eee2f9ccb1',
         followups=3, date='21 Dec 2026', build_min=77, kb=651,
         blurb='33 minutes first pass, then 3 follow-ups — 1 h 17 m of working time.'),
    dict(rel='Muse Glimmer 1.5/Acorn-Harbour.html', slug='muse-glimmer-1-5-acorn-harbour', model='Muse Glimmer 1.5', group='Muse Glimmer 1.5', harness='DeepSeek Harness',
         variant='', title='Acorn Harbour', prompt='acorn-harbour', session='41b24d2e-e6e3-48ef-b810-bb341c9a429a',
         followups=0, date='19 Dec 2026', build_min=7, kb=699,
         blurb='One pass, 7 minutes.'),
    dict(rel='Muse Glimmer 1.5/floating-classroom.html', slug='muse-glimmer-1-5-floating-classroom', model='Muse Glimmer 1.5', group='Muse Glimmer 1.5', harness='DeepSeek Harness',
         variant='', title='The Floating Classroom', prompt='the-floating-classroom', session='62014a98-b948-4726-ae67-69705527fd0a',
         followups=2, date='19 Dec 2026', build_min=21, kb=1343,
         blurb='18 minutes first pass, then 2 follow-ups — 21 minutes of working time.'),
    dict(rel='Muse Glimmer 1.5/pagoda.html', slug='muse-glimmer-1-5-pagoda', model='Muse Glimmer 1.5', group='Muse Glimmer 1.5', harness='DeepSeek Harness',
         variant='', title='THE PAGODA', prompt='pagoda', session='d4b2bc9c-3340-47bd-8e5e-f8b4516d6708',
         followups=0, date='19 Dec 2026', build_min=21, kb=1340,
         blurb='One pass, 21 minutes.'),
    dict(rel='Qwen 4 35B A3B/canal-bridge.html', slug='qwen-4-35b-a3b-canal-bridge', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='Canal Bridge', prompt='canal-bridge', session='3d3c1296-5610-4639-8daf-a598c44747ae',
         followups=1, date='21 Dec 2026', build_min=52, kb=720,
         blurb='4 minutes first pass, then 1 follow-up — 52 minutes of working time.'),
    dict(rel='Qwen 4 35B A3B/clover-in-the-amphitheatre.html', slug='qwen-4-35b-a3b-clover-in-the-amphitheatre', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='Clover in the Amphitheatre', prompt='clover-in-the-amphitheatre', session='ae9c1634-ca77-4094-9a4b-0ec8eaa5611c',
         followups=1, date='21 Dec 2026', build_min=47, kb=659,
         blurb='43 minutes first pass, then 1 follow-up — 47 minutes of working time.'),
    dict(rel='Qwen 4 35B A3B/hail-at-the-sunflower-bowl.html', slug='qwen-4-35b-a3b-hail-at-the-sunflower-bowl', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='Hail at the Sunflower Bowl', prompt='hail-at-the-sunflower-bowl', session='03db0853-713a-4363-9f9a-129792dab696',
         followups=0, date='21 Dec 2026', build_min=54, kb=749,
         blurb='One pass, 54 minutes.'),
    dict(rel='Qwen 4 35B A3B/kites-over-the-jute-bank.html', slug='qwen-4-35b-a3b-kites-over-the-jute-bank', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='Kites over the Jute Bank', prompt='kites-over-the-jute-bank', session='6239a937-af29-427b-8fd0-1dc240d6e7ff',
         followups=0, date='21 Dec 2026', build_min=71, kb=665,
         blurb='One pass, 1 h 11 m.'),
    dict(rel='Qwen 4 35B A3B/little-flag-fen-regatta.html', slug='qwen-4-35b-a3b-little-flag-fen-regatta', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='Little Flag Fen Regatta', prompt='little-flag-fen-regatta', session='d7bebd89-b4a9-41e2-a766-8c721a8930d0',
         followups=0, date='21 Dec 2026', build_min=43, kb=685,
         blurb='One pass, 43 minutes.'),
    dict(rel='Qwen 4 35B A3B/ochre-potters-bank.html', slug='qwen-4-35b-a3b-ochre-potters-bank', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='Ochre Potter’s Bank', prompt='ochre-potter-s-bank', session='0244f025-6389-4152-a080-fcb9da8c1e39',
         followups=0, date='21 Dec 2026', build_min=54, kb=700,
         blurb='One pass, 54 minutes.'),
    dict(rel='Qwen 4 35B A3B/public-phone.html', slug='qwen-4-35b-a3b-public-phone', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='Public Phone', prompt='public-phone', session='df373865-290d-4b91-8a4f-637ab03f79e0',
         followups=0, date='21 Dec 2026', build_min=67, kb=755,
         blurb='One pass, 1 h 7 m.'),
    dict(rel='Qwen 4 35B A3B/satellite-dish.html', slug='qwen-4-35b-a3b-satellite-dish', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='Satellite Dish', prompt='satellite-dish', session='c4953b14-bc50-4537-8673-e0892d2017bd',
         followups=0, date='21 Dec 2026', build_min=35, kb=699,
         blurb='One pass, 35 minutes.'),
    dict(rel='Qwen 4 35B A3B/signal-box.html', slug='qwen-4-35b-a3b-signal-box', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='Signal Box', prompt='signal-box', session='1cb8b552-9a6f-473d-acc7-2bfe4c8c5730',
         followups=0, date='21 Dec 2026', build_min=89, kb=712,
         blurb='One pass, 1 h 29 m.'),
    dict(rel='Qwen 4 35B A3B/steam-under-the-chestnuts.html', slug='qwen-4-35b-a3b-steam-under-the-chestnuts', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='Steam Under the Chestnuts', prompt='steam-under-the-chestnuts', session='0a56a9ea-6d54-49d7-8107-ef8336d3fe73',
         followups=0, date='21 Dec 2026', build_min=54, kb=727,
         blurb='One pass, 54 minutes.'),
    dict(rel='Qwen 4 35B A3B/the-glass-minnow-spring.html', slug='qwen-4-35b-a3b-the-glass-minnow-spring', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='The Glass Minnow Spring', prompt='the-glass-minnow-spring-mistral-5-nano', session='809b3691-0d17-4d82-8e5b-fbe9ab11a522',
         followups=1, date='21 Dec 2026', build_min=52, kb=677,
         blurb='8 minutes first pass, then 1 follow-up — 52 minutes of working time.'),
    dict(rel='Qwen 4 35B A3B/the-island-that-makes-its-own-weather.html', slug='qwen-4-35b-a3b-the-island-that-makes-its-own-weather', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='The Island That Makes Its Own Weather', prompt='the-island-that-makes-its-own-weather', session='77e5dd73-69c0-4ee3-9f81-531d1030b263',
         followups=0, date='21 Dec 2026', build_min=67, kb=677,
         blurb='One pass, 1 h 7 m.'),
    dict(rel='Qwen 4 35B A3B/the-lift-at-gull-steps.html', slug='qwen-4-35b-a3b-the-lift-at-gull-steps', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='The Lift at Gull Steps', prompt='lift-at-gull-steps', session='b6047aeb-87f1-4a4f-b206-44fe5240b18f',
         followups=0, date='21 Dec 2026', build_min=54, kb=688,
         blurb='One pass, 54 minutes.'),
    dict(rel='Qwen 4 35B A3B/the-melon-house-at-noon.html', slug='qwen-4-35b-a3b-the-melon-house-at-noon', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='The Melon House at Noon', prompt='melon-house', session='2ddf01d0-4c61-4a7c-a036-d03cf0da0bfb',
         followups=0, date='21 Dec 2026', build_min=39, kb=699,
         blurb='One pass, 39 minutes.'),
    dict(rel='Mistral 5 Nano/great-wall-of-china.html', slug='mistral-5-nano-great-wall-of-china', model='Mistral 5 Nano', group='Mistral 5 Nano', harness='DeepSeek Harness',
         variant='', title='Great Wall of China', prompt='great-wall', session='a49fadd7-e846-4310-9ebe-31a6b811a932',
         followups=3, date='21 Dec 2026', build_min=257, kb=667,
         blurb='1 h 26 m first pass, then 3 follow-ups — 4 h 17 m of working time.'),
    dict(rel='Kimi K3.2 Flash/sunflower-labyrinth.html', slug='kimi-k3-2-flash-sunflower-labyrinth', model='Kimi K3.2 Flash', group='Kimi K3.2 Flash', harness='Kimi Code',
         variant='', title='The Sunflower Labyrinth', prompt='sunflower-labyrinth', session='428368391ca7c733d6e960de',
         followups=1, date='22 Dec 2026', build_min=78, kb=761,
         blurb='2 minutes first pass, then 1 follow-up — 1 h 18 m of working time.'),
    dict(rel='Kimi K3.2 Flash/great-wall.html', slug='kimi-k3-2-flash-great-wall', model='Kimi K3.2 Flash', group='Kimi K3.2 Flash', harness='Kimi Code',
         variant='', title='Great Wall of China', prompt='great-wall-of-china', session='0d0073baf76444d9e89a3f53',
         followups=1, date='22 Dec 2026', build_min=125, kb=63,
         blurb='1 h 38 m first pass, then 1 follow-up — 2 h 5 m of working time.'),
    dict(rel='Kimi K3.2 Flash/the-pagoda.html', slug='kimi-k3-2-flash-the-pagoda', model='Kimi K3.2 Flash', group='Kimi K3.2 Flash', harness='Kimi Code',
         variant='', title='THE PAGODA', prompt='pagoda', session='53ca535f5d17ba0454e4ac79',
         followups=1, date='22 Dec 2026', build_min=153, kb=708,
         blurb='1 h 38 m first pass, then 1 follow-up — 2 h 33 m of working time.'),
    dict(rel='Kimi K3.2 Flash/the-island-that-makes-its-own-weather.html', slug='kimi-k3-2-flash-the-island-that-makes-its-own-weather', model='Kimi K3.2 Flash', group='Kimi K3.2 Flash', harness='Kimi Code',
         variant='', title='The Island That Makes Its Own Weather', prompt='the-island-that-makes-its-own-weather', session='0f01290c32eaea5bbbdc2dc7',
         followups=2, date='22 Dec 2026', build_min=397, kb=712,
         blurb='55 minutes first pass, then 2 follow-ups — 6 h 37 m of working time.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/alderwick-village.html', slug='deepseek-v4-1-flash-1214-alderwick-village', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='alderwick-village', prompt='medieval-village', session='471c1836-a248-4a7a-a098-fea6138bc66c',
         followups=0, date='22 Dec 2026', build_min=105, kb=289,
         blurb='One pass, 1 h 45 m.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/the-island-that-makes-its-own-weather.html', slug='deepseek-v4-1-flash-1214-the-island-that-makes-its-own-weather', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='The Island That Makes Its Own Weather', prompt='the-island-that-makes-its-own-weather', session='8e33d6cf-10d3-46de-9813-46bb4277830a',
         followups=0, date='22 Dec 2026', build_min=102, kb=964,
         blurb='One pass, 1 h 42 m.'),
    dict(rel='Kimi K3.2 Flash/medieval-village.html', slug='kimi-k3-2-flash-medieval-village', model='Kimi K3.2 Flash', group='Kimi K3.2 Flash', harness='Kimi Code',
         variant='', title='medieval-village', prompt='medieval-village', session='0e0847ebee30813a8b3ebf7d',
         followups=3, date='22 Dec 2026', build_min=253, kb=371,
         blurb='1 h 16 m first pass, then 3 follow-ups — 4 h 13 m of working time.'),
    dict(rel='Kimi K3.2 Flash/hail-at-the-sunflower-bowl.html', slug='kimi-k3-2-flash-hail-at-the-sunflower-bowl', model='Kimi K3.2 Flash', group='Kimi K3.2 Flash', harness='Kimi Code',
         variant='', title='Hail at the Sunflower Bowl', prompt='hail-at-the-sunflower-bowl', session='c0723a8e64a15b306f6dab3e',
         followups=1, date='22 Dec 2026', build_min=64, kb=634,
         blurb='4 minutes first pass, then 1 follow-up — 1 h 4 m of working time.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/apricot-cove.html', slug='deepseek-v4-1-flash-1214-apricot-cove', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='The Divers of Apricot Cove', prompt='the-divers-of-apricot-cove', session='ac658104-1df0-429f-8fe4-35a8187ed839',
         followups=0, date='22 Dec 2026', build_min=104, kb=979,
         blurb='One pass, 1 h 44 m.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/hail-at-the-sunflower-bowl.html', slug='deepseek-v4-1-flash-1214-hail-at-the-sunflower-bowl', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='Hail at the Sunflower Bowl', prompt='hail-at-the-sunflower-bowl', session='8a56be37-3bfa-45c2-aa33-c15194bf9d58',
         followups=0, date='22 Dec 2026', build_min=56, kb=912,
         blurb='One pass, 56 minutes.'),
    dict(rel='Kimi K3.2 Flash/the-divers-of-apricot-cove.html', slug='kimi-k3-2-flash-the-divers-of-apricot-cove', model='Kimi K3.2 Flash', group='Kimi K3.2 Flash', harness='Kimi Code',
         variant='', title='The Divers of Apricot Cove', prompt='the-divers-of-apricot-cove', session='baf6f6a519d320f3ab5130f8',
         followups=5, date='22 Dec 2026', build_min=358, kb=886,
         blurb='35 minutes first pass, then 5 follow-ups — 5 h 58 m of working time.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/the-chestnut-and-the-switchbacks.html', slug='deepseek-v4-1-flash-1214-the-chestnut-and-the-switchbacks', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='The Chestnut and the Switchbacks', prompt='the-chestnut-and-the-switchbacks', session='6c2ddc2a-5a5a-486a-b97e-db2127a73ca3',
         followups=2, date='23 Dec 2026', build_min=92, kb=886,
         blurb='21 minutes first pass, then 2 follow-ups — 1 h 32 m of working time.'),
    dict(rel='Kimi K3.2 Flash/The-Chestnut-and-the-Switchbacks.html', slug='kimi-k3-2-flash-the-chestnut-and-the-switchbacks', model='Kimi K3.2 Flash', group='Kimi K3.2 Flash', harness='DeepSeek Harness',
         variant='', title='The Chestnut and the Switchbacks', prompt='the-chestnut-and-the-switchbacks', session='98332c65-4464-4f4c-b8c2-3c2ff9593e27',
         followups=1, date='23 Dec 2026', build_min=54, kb=889,
         blurb='21 minutes first pass, then 1 follow-up — 54 minutes of working time.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/butterfly-winter-garden.mp4', slug='deepseek-v4-1-flash-1214-butterfly-winter-garden', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='Butterfly Winter Garden', prompt='butterfly-winter-garden', session='7324cdf0-9ecc-4160-a2d2-15ce1e451b10',
         followups=2, date='23 Dec 2026', build_min=312, kb=49286,
         blurb='2 h 37 m first pass, then 2 follow-ups — 5 h 12 m of working time.'),
    dict(rel='Kimi K3.2 Flash/attic-railway.mp4', slug='kimi-k3-2-flash-attic-railway', model='Kimi K3.2 Flash', group='Kimi K3.2 Flash', harness='Kimi Code',
         variant='', title='attic-railway', prompt='attic-railway-kimi-k3-2-flash', session='012b2a92ca28b4861ab4e4d1',
         followups=10, date='23 Dec 2026', build_min=951, kb=37365,
         blurb='14 minutes first pass, then 10 follow-ups — 15 h 51 m of working time.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/caldera-city.html', slug='deepseek-v4-1-flash-1214-caldera-city', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='The Four Signals of Caldera City', prompt='caldera-city', session='77fc0aa3-a0df-4b72-a47f-f1f44a9edf53',
         followups=1, date='23 Dec 2026', build_min=190, kb=1675,
         blurb='2 h 57 m first pass, then 1 follow-up — 3 h 10 m of working time.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/the-cycad-delta.html', slug='deepseek-v4-1-flash-1214-the-cycad-delta', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='The Cycad Delta', prompt='the-cycad-delta', session='202c2c6a-3e03-44b4-9d44-312e4689560e',
         followups=1, date='23 Dec 2026', build_min=219, kb=1077,
         blurb='3 h 12 m first pass, then 1 follow-up — 3 h 39 m of working time.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/the-horn-road-of-weissgrund.html', slug='deepseek-v4-1-flash-1214-the-horn-road-of-weissgrund', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='The Horn Road of Weissgrund', prompt='the-horn-road-of-weissgrund', session='95ffc4f9-f78d-43d8-bc5d-f164de09e3f9',
         followups=1, date='23 Dec 2026', build_min=181, kb=890,
         blurb='2 h 29 m first pass, then 1 follow-up — 3 h 1 m of working time.'),
    dict(rel='Kimi K3.2 Flash/The-Cycad-Delta.html', slug='kimi-k3-2-flash-the-cycad-delta', model='Kimi K3.2 Flash', group='Kimi K3.2 Flash', harness='DeepSeek Harness',
         variant='', title='The Cycad Delta', prompt='the-cycad-delta', session='80efe791-d6c8-41ae-8127-1968db0d9d06',
         followups=1, date='23 Dec 2026', build_min=148, kb=832,
         blurb='2 h 20 m first pass, then 1 follow-up — 2 h 28 m of working time.'),
    dict(rel='Kimi K3.2 Flash/The-Four-Signals-of-Caldera-City.html', slug='kimi-k3-2-flash-the-four-signals-of-caldera-city', model='Kimi K3.2 Flash', group='Kimi K3.2 Flash', harness='DeepSeek Harness',
         variant='', title='The Four Signals of Caldera City', prompt='caldera-city', session='9c81695e-94db-43da-a4b4-49f7be6a02fc',
         followups=1, date='23 Dec 2026', build_min=115, kb=647,
         blurb='1 h 55 m first pass, then 1 follow-up — 1 h 55 m of working time.'),
    dict(rel='Kimi K3.2 Flash/The-Horn-Road-of-Weissgrund.html', slug='kimi-k3-2-flash-the-horn-road-of-weissgrund', model='Kimi K3.2 Flash', group='Kimi K3.2 Flash', harness='DeepSeek Harness',
         variant='', title='The Horn Road of Weissgrund', prompt='the-horn-road-of-weissgrund', session='df7ba91a-20e1-4388-b057-35dcbe97a2d9',
         followups=1, date='23 Dec 2026', build_min=209, kb=781,
         blurb='3 h 15 m first pass, then 1 follow-up — 3 h 29 m of working time.'),
    dict(rel='Kimi K3.2 Flash/clover-in-the-amphitheatre.html', slug='kimi-k3-2-flash-clover-in-the-amphitheatre', model='Kimi K3.2 Flash', group='Kimi K3.2 Flash', harness='Kimi Code',
         variant='', title='Clover in the Amphitheatre', prompt='clover-in-the-amphitheatre', session='9afeddd04a34b90b078cc357',
         followups=1, date='24 Dec 2026', build_min=67, kb=747,
         blurb='2 minutes first pass, then 1 follow-up — 1 h 7 m of working time.'),
    dict(rel='Kimi K3.2 Flash/ship-engine-room.html', slug='kimi-k3-2-flash-ship-engine-room', model='Kimi K3.2 Flash', group='Kimi K3.2 Flash', harness='Kimi Code',
         variant='', title='Ship Engine Room', prompt='ship-engine-room', session='eb7201af2dd645b7c9a9d221',
         followups=1, date='24 Dec 2026', build_min=39, kb=800,
         blurb='39 minutes first pass, then 1 follow-up — 39 minutes of working time.'),
    dict(rel='Kimi K3.2 Flash/snow-globe-shop.html', slug='kimi-k3-2-flash-snow-globe-shop', model='Kimi K3.2 Flash', group='Kimi K3.2 Flash', harness='Kimi Code',
         variant='', title='Snow Globe Shop', prompt='snow-globe-shop', session='4d4a1a987c4bb940d9bbfb47',
         followups=1, date='24 Dec 2026', build_min=117, kb=621,
         blurb='7 minutes first pass, then 1 follow-up — 1 h 57 m of working time.'),
    dict(rel='Kimi K3.2 Flash/the-cloud-shadow-sundial.html', slug='kimi-k3-2-flash-the-cloud-shadow-sundial', model='Kimi K3.2 Flash', group='Kimi K3.2 Flash', harness='Kimi Code',
         variant='', title='The Cloud Shadow Sundial', prompt='the-cloud-shadow-sundial', session='c516073c662b77b7b9151837',
         followups=1, date='24 Dec 2026', build_min=55, kb=578,
         blurb='55 minutes first pass, then 1 follow-up — 55 minutes of working time.'),
    dict(rel='Kimi K3.2 Flash/the-croft-at-the-wrack-line.html', slug='kimi-k3-2-flash-the-croft-at-the-wrack-line', model='Kimi K3.2 Flash', group='Kimi K3.2 Flash', harness='Kimi Code',
         variant='', title='The Croft at the Wrack Line', prompt='croft-at-the-wrack-line', session='5c1727c2a86e8ddcf3b75c41',
         followups=1, date='24 Dec 2026', build_min=75, kb=1419,
         blurb='1 minute first pass, then 1 follow-up — 1 h 15 m of working time.'),
    dict(rel='Kimi K3.2 Flash/the-four-signals-of-caldera-city-kc.html', slug='kimi-k3-2-flash-the-four-signals-of-caldera-city-kc', model='Kimi K3.2 Flash', group='Kimi K3.2 Flash', harness='Kimi Code',
         variant='', title='The Four Signals of Caldera City', prompt='caldera-city', session='fe9d351c0cbdfe64b7e0bba9',
         followups=2, date='24 Dec 2026', build_min=226, kb=1078,
         blurb='1 minute first pass, then 2 follow-ups — 3 h 46 m of working time.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/cyberpunk-alley.mp4', slug='deepseek-v4-1-flash-1214-cyberpunk-alley', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='Cyberpunk Alley', prompt='cyberpunk-alley', session='8199cfd3-4058-478b-937a-6164f05629a8',
         followups=3, date='26 Dec 2026', build_min=142, kb=30802,
         blurb='10 minutes first pass, then 3 follow-ups — 2 h 22 m of working time.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/victorian-mill-town.mp4', slug='deepseek-v4-1-flash-1214-victorian-mill-town', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='Victorian Mill Town', prompt='victorian-mill-town', session='4731683a-110e-4378-b476-6c088b6d892f',
         followups=0, date='26 Dec 2026', build_min=156, kb=27334,
         blurb='One pass, 2 h 36 m.'),
    dict(rel='Kimi K3.2 Flash/cyberpunk-alley.mp4', slug='kimi-k3-2-flash-cyberpunk-alley', model='Kimi K3.2 Flash', group='Kimi K3.2 Flash', harness='Kimi Code',
         variant='', title='cyberpunk-alley', prompt='cyberpunk-alley-kimi-k3-2-flash', session='ae010acf3f88189e39abd364',
         followups=1, date='26 Dec 2026', build_min=306, kb=27371,
         blurb='1 h 9 m first pass, then 1 follow-up — 5 h 6 m of working time.'),
    dict(rel='Kimi K3.2 Flash/victorian-mill-town.mp4', slug='kimi-k3-2-flash-victorian-mill-town', model='Kimi K3.2 Flash', group='Kimi K3.2 Flash', harness='Kimi Code',
         variant='', title='Victorian Mill Town', prompt='victorian-mill-town', session='b9f156dc1638565c4716ede0',
         followups=1, date='26 Dec 2026', build_min=318, kb=23885,
         blurb='44 minutes first pass, then 1 follow-up — 5 h 18 m of working time.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/mars-settlement.mp4', slug='deepseek-v4-1-flash-1214-mars-settlement', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='Mars Settlement', prompt='mars-settlement', session='e8816f74-874e-41c9-8574-ae85c4c57a0c',
         followups=0, date='26 Dec 2026', build_min=168, kb=21394,
         blurb='One pass, 2 h 48 m.'),
    dict(rel='Qwen 4 35B A3B/mars-settlement.mp4', slug='qwen-4-35b-a3b-mars-settlement', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='Mars Settlement', prompt='mars-settlement', session='dec90532-162c-4aa6-9cc1-9cbb045d6c01',
         followups=5, date='26 Dec 2026', build_min=200, kb=17780,
         blurb='30 minutes first pass, then 5 follow-ups — 3 h 20 m of working time.'),
    dict(rel='Qwen 4 35B A3B/victorian-mill-town.mp4', slug='qwen-4-35b-a3b-victorian-mill-town', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='Victorian Mill Town', prompt='victorian-mill-town', session='f0739026-f9a0-4383-8116-33d750931e1d',
         followups=1, date='26 Dec 2026', build_min=308, kb=15736,
         blurb='2 h 50 m first pass, then 1 follow-up — 5 h 8 m of working time.'),
    dict(rel='Hy4.1 flash (sanitised)/beach-under-the-glacier.html', slug='hy4-1-flash-beach-under-the-glacier', model='Hy4.1 flash', group='Hy4.1 flash', harness='DeepSeek Harness',
         variant='', title='The Beach under the Glacier', prompt='the-beach-under-the-glacier', session='afeb4c92-1620-41ba-b0fa-baf37913a28a',
         followups=3, date='26 Dec 2026', build_min=120, kb=742,
         blurb='1 h 7 m first pass, then 3 follow-ups — 2 h of working time.'),
    dict(rel='Hy4.1 flash (sanitised)/ceibas-blue-window.html', slug='hy4-1-flash-ceibas-blue-window', model='Hy4.1 flash', group='Hy4.1 flash', harness='DeepSeek Harness',
         variant='', title='The Ceiba’s Blue Window', prompt='the-ceiba-s-blue-window', session='6592a962-563b-4d5a-a124-61411e384f36',
         followups=2, date='26 Dec 2026', build_min=112, kb=752,
         blurb='1 h 15 m first pass, then 2 follow-ups — 1 h 52 m of working time.'),
    dict(rel='Hy4.1 flash (sanitised)/chestnut-switchbacks.html', slug='hy4-1-flash-chestnut-switchbacks', model='Hy4.1 flash', group='Hy4.1 flash', harness='DeepSeek Harness',
         variant='', title='The Chestnut and the Switchbacks', prompt='the-chestnut-and-the-switchbacks', session='cbaac466-cada-4118-a07a-d465c2b097ec',
         followups=1, date='26 Dec 2026', build_min=56, kb=749,
         blurb='46 minutes first pass, then 1 follow-up — 56 minutes of working time.'),
    dict(rel='Hy4.1 flash (sanitised)/clapwater-bastion.html', slug='hy4-1-flash-clapwater-bastion', model='Hy4.1 flash', group='Hy4.1 flash', harness='DeepSeek Harness',
         variant='', title='Clapwater Bastion', prompt='clapwater-bastion', session='63a26b32-e42c-4db0-8156-997beeec4723',
         followups=1, date='26 Dec 2026', build_min=48, kb=719,
         blurb='41 minutes first pass, then 1 follow-up — 48 minutes of working time.'),
    dict(rel='Hy4.1 flash (sanitised)/clover-amphitheatre.html', slug='hy4-1-flash-clover-amphitheatre', model='Hy4.1 flash', group='Hy4.1 flash', harness='DeepSeek Harness',
         variant='', title='Clover in the Amphitheatre', prompt='clover-in-the-amphitheatre', session='7405ec4a-1a59-4d4f-ac69-f526f8f79c6e',
         followups=1, date='26 Dec 2026', build_min=47, kb=740,
         blurb='42 minutes first pass, then 1 follow-up — 47 minutes of working time.'),
    dict(rel='Hy4.1 flash (sanitised)/croft.html', slug='hy4-1-flash-croft', model='Hy4.1 flash', group='Hy4.1 flash', harness='DeepSeek Harness',
         variant='', title='The Croft at the Wrack Line', prompt='croft-at-the-wrack-line', session='10fc3603-fe0f-427d-b30c-f99d0c88ef71',
         followups=0, date='26 Dec 2026', build_min=42, kb=737,
         blurb='One pass, 42 minutes.'),
    dict(rel='Hy4.1 flash (sanitised)/flying-boat-picnic.html', slug='hy4-1-flash-flying-boat-picnic', model='Hy4.1 flash', group='Hy4.1 flash', harness='DeepSeek Harness',
         variant='', title='The Flying Boat Picnic', prompt='the-flying-boat-picnic', session='70dcdf42-f536-4497-b35c-58aa872c6fa0',
         followups=2, date='26 Dec 2026', build_min=64, kb=750,
         blurb='41 minutes first pass, then 2 follow-ups — 1 h 4 m of working time.'),
    dict(rel='Hy4.1 flash (sanitised)/golden-hour-village.html', slug='hy4-1-flash-golden-hour-village', model='Hy4.1 flash', group='Hy4.1 flash', harness='DeepSeek Harness',
         variant='', title='Alderglen — A Medieval Village at Golden Hour', prompt='golden-hour-village', session='a2e30432-5172-4e80-84de-6a615dccd43e',
         followups=6, date='26 Dec 2026', build_min=128, kb=126,
         blurb='53 minutes first pass, then 6 follow-ups — 2 h 8 m of working time.'),
    dict(rel='Hy4.1 flash (sanitised)/island-weather.html', slug='hy4-1-flash-island-weather', model='Hy4.1 flash', group='Hy4.1 flash', harness='DeepSeek Harness',
         variant='', title='The Island That Makes Its Own Weather', prompt='the-island-that-makes-its-own-weather', session='66063c7f-ee2e-489a-944e-e5317edba537',
         followups=1, date='26 Dec 2026', build_min=119, kb=769,
         blurb='1 h 31 m first pass, then 1 follow-up — 1 h 59 m of working time.'),
    dict(rel='Hy4.1 flash (sanitised)/lifeguard-hut.html', slug='hy4-1-flash-lifeguard-hut', model='Hy4.1 flash', group='Hy4.1 flash', harness='DeepSeek Harness',
         variant='', title='Lifeguard Hut', prompt='lifeguard-hut', session='a50b2961-221d-4ca5-9c8c-2c33e11183ab',
         followups=1, date='26 Dec 2026', build_min=73, kb=751,
         blurb='1 h 2 m first pass, then 1 follow-up — 1 h 13 m of working time.'),
    dict(rel='Hy4.1 flash (sanitised)/rain-bells-of-the-hill-school.html', slug='hy4-1-flash-rain-bells-of-the-hill-school', model='Hy4.1 flash', group='Hy4.1 flash', harness='DeepSeek Harness',
         variant='', title='Rain Bells of the Hill School', prompt='rain-bells-of-the-hill-school', session='68aac2a7-387f-478c-b950-c76c00fdb39f',
         followups=1, date='26 Dec 2026', build_min=59, kb=757,
         blurb='40 minutes first pass, then 1 follow-up — 59 minutes of working time.'),
    dict(rel='Hy4.1 flash (sanitised)/ship-engine-room.html', slug='hy4-1-flash-ship-engine-room', model='Hy4.1 flash', group='Hy4.1 flash', harness='DeepSeek Harness',
         variant='', title='Ship Engine Room', prompt='ship-engine-room', session='744f36b1-4481-4b66-b958-1baee8b15588',
         followups=1, date='26 Dec 2026', build_min=58, kb=749,
         blurb='51 minutes first pass, then 1 follow-up — 58 minutes of working time.'),
    dict(rel='Hy4.1 flash (sanitised)/sky-temple.html', slug='hy4-1-flash-sky-temple', model='Hy4.1 flash', group='Hy4.1 flash', harness='DeepSeek Harness',
         variant='', title='SKY TEMPLE — A Floating Japanese Sanctuary', prompt='pagoda', session='da35f455-40de-48eb-b352-fb531902b810',
         followups=1, date='26 Dec 2026', build_min=159, kb=776,
         blurb='2 h 13 m first pass, then 1 follow-up — 2 h 39 m of working time.'),
    dict(rel='Hy4.1 flash (sanitised)/medieval-london-bridge.mp4', slug='hy4-1-flash-medieval-london-bridge', model='Hy4.1 flash', group='Hy4.1 flash', harness='DeepSeek Harness',
         variant='', title='Medieval London Bridge', prompt='medieval-london-bridge', session='3426e512-7c4e-48f0-9c22-0de6fa051202',
         followups=0, date='27 Dec 2026', build_min=219, kb=16315,
         blurb='One pass, 3 h 40 m.'),
    dict(rel='Hy4.1 flash (sanitised)/orbital-space-station.mp4', slug='hy4-1-flash-orbital-space-station', model='Hy4.1 flash', group='Hy4.1 flash', harness='DeepSeek Harness',
         variant='', title='Orbital Space Station', prompt='orbital-space-station', session='133bc260-a103-4832-92e6-bfd391c85455',
         followups=0, date='27 Dec 2026', build_min=245, kb=16251,
         blurb='One pass, 4 h 5 m.'),
    dict(rel='Hy4.1 flash (sanitised)/park-pond.mp4', slug='hy4-1-flash-park-pond', model='Hy4.1 flash', group='Hy4.1 flash', harness='DeepSeek Harness',
         variant='', title='Park Pond', prompt='park-pond', session='d4358832-6b1b-48e4-acb0-bc2075287f37',
         followups=4, date='27 Dec 2026', build_min=801, kb=58813,
         blurb='1 h 6 m first pass, then 4 follow-ups — 13 h 21 m of working time.'),
    dict(rel='Hy4.1 flash (sanitised)/wizards-market.mp4', slug='hy4-1-flash-wizards-market', model='Hy4.1 flash', group='Hy4.1 flash', harness='DeepSeek Harness',
         variant='', title='Wizard’s Market', prompt='wizard-s-market', session='386fe1ad-ded5-4519-8d95-e315346d4c55',
         followups=0, date='27 Dec 2026', build_min=216, kb=17315,
         blurb='One pass, 3 h 36 m.'),
    dict(rel='Kimi K3.2 Flash (new)/the_ceibas_blue_window.html', slug='kimi-k3-2-flash-the-ceibas-blue-window', model='Kimi K3.2 Flash', group='Kimi K3.2 Flash', harness='Kimi Code',
         variant='', title='The Ceiba’s Blue Window', prompt='the-ceiba-s-blue-window', session='306d7d3825c4981c54489d84',
         followups=2, date='28 Dec 2026', build_min=288, kb=811,
         blurb='20 minutes first pass, then 2 follow-ups — 4 h 48 m of working time.'),
    dict(rel='Kimi K3.2 Flash - Kimi Code/great-wall-native.html', slug='kimi-k3-2-flash-great-wall-native', model='Kimi K3.2 Flash', group='Kimi K3.2 Flash', harness='Kimi Code',
         variant='', title='Great Wall of China', prompt='great-wall-of-china', session='0d0073baf76444d9e89a3f53',
         followups=1, date='22 Dec 2026', build_min=125, kb=63,
         blurb='1 h 38 m first pass, then 1 follow-up — 2 h 5 m of working time.'),
    dict(rel='Minimax M4/dino/shots/test-aniso1.html', slug='minimax-m4-test-aniso1', model='MiniMax M4', group='MiniMax M4', harness='DeepSeek Harness',
         variant='', title='Dinosaur Gallery', prompt='dinosaur-gallery', session='',
         followups=None, date='08 Dec 2026', build_min=None, kb=871,
         blurb='Session log for this build is not in the harness store, so its timings, step counts and follow-ups are not recorded.'),
    dict(rel='Minimax M4/dino/shots/test-dbg.html', slug='minimax-m4-test-dbg', model='MiniMax M4', group='MiniMax M4', harness='DeepSeek Harness',
         variant='', title='Dinosaur Gallery', prompt='dinosaur-gallery', session='',
         followups=None, date='08 Dec 2026', build_min=None, kb=871,
         blurb='Session log for this build is not in the harness store, so its timings, step counts and follow-ups are not recorded.'),
    dict(rel='Minimax M4/dino/shots/test-dbg2.html', slug='minimax-m4-test-dbg2', model='MiniMax M4', group='MiniMax M4', harness='DeepSeek Harness',
         variant='', title='Dinosaur Gallery', prompt='dinosaur-gallery', session='',
         followups=None, date='08 Dec 2026', build_min=None, kb=871,
         blurb='Session log for this build is not in the harness store, so its timings, step counts and follow-ups are not recorded.'),
    dict(rel='Minimax M4/dino/shots/test-noaa.html', slug='minimax-m4-test-noaa', model='MiniMax M4', group='MiniMax M4', harness='DeepSeek Harness',
         variant='', title='Dinosaur Gallery', prompt='dinosaur-gallery', session='',
         followups=None, date='08 Dec 2026', build_min=None, kb=871,
         blurb='Session log for this build is not in the harness store, so its timings, step counts and follow-ups are not recorded.'),
    dict(rel='Minimax M4/dino/shots/test-noshadow.html', slug='minimax-m4-test-noshadow', model='MiniMax M4', group='MiniMax M4', harness='DeepSeek Harness',
         variant='', title='Dinosaur Gallery', prompt='dinosaur-gallery', session='',
         followups=None, date='08 Dec 2026', build_min=None, kb=871,
         blurb='Session log for this build is not in the harness store, so its timings, step counts and follow-ups are not recorded.'),
    dict(rel='Qwen 4 35B A3B/sydney-opera-house.html', slug='qwen-4-35b-a3b-sydney-opera-house', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='Sydney Opera House', prompt='sydney-opera-house', session='',
         followups=None, date='05 Dec 2026', build_min=None, kb=705,
         blurb='Session log for this build is not in the harness store, so its timings, step counts and follow-ups are not recorded.'),
    dict(rel='Step 5/bakery.html', slug='step-5-bakery', model='Step 5', group='Step 5', harness='DeepSeek Harness',
         variant='', title='The Bakery Blind on Market Street', prompt='bakery-blind-deepseek-v4-1-flash-1017', session='',
         followups=None, date='01 Dec 2026', build_min=None, kb=696,
         blurb='Session log for this build is not in the harness store, so its timings, step counts and follow-ups are not recorded.'),
    dict(rel='Qwen 4 35B A3B/science-lab.html', slug='qwen-4-35b-a3b-science-lab', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='Science Lab', prompt='science-lab', session='',
         followups=None, date='07 Dec 2026', build_min=None, kb=676,
         blurb='Session log for this build is not in the harness store, so its timings, step counts and follow-ups are not recorded.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/lifeguard-hut.html', slug='deepseek-v4-1-flash-1214-lifeguard-hut', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='Lifeguard Hut', prompt='lifeguard-hut', session='5dbaf8be-e178-4780-82c7-7d522912c4bf',
         followups=2, date='28 Dec 2026', build_min=171, kb=975,
         blurb='1 h 51 m first pass, then 2 follow-ups — 2 h 51 m of working time.'),
    dict(rel='Kimi K3.2 Flash/beach-under-the-glacier.html', slug='kimi-k3-2-flash-beach-under-the-glacier', model='Kimi K3.2 Flash', group='Kimi K3.2 Flash', harness='DeepSeek Harness',
         variant='', title='The Beach under the Glacier', prompt='the-beach-under-the-glacier', session='5a75632c-7c7a-4da4-8394-7d2a3f8bb600',
         followups=1, date='28 Dec 2026', build_min=152, kb=804,
         blurb='2 h 25 m first pass, then 1 follow-up — 2 h 32 m of working time.'),
    dict(rel='Kimi K3.2 Flash/lifeguard-hut.html', slug='kimi-k3-2-flash-lifeguard-hut', model='Kimi K3.2 Flash', group='Kimi K3.2 Flash', harness='DeepSeek Harness',
         variant='', title='Lifeguard Hut', prompt='lifeguard-hut', session='a2ed344f-0a58-4555-8e01-6ddea7da858e',
         followups=2, date='28 Dec 2026', build_min=224, kb=858,
         blurb='4 minutes first pass, then 2 follow-ups — 3 h 44 m of working time.'),
    dict(rel='Minimax M4/beach-under-the-glacier.html', slug='minimax-m4-beach-under-the-glacier', model='MiniMax M4', group='MiniMax M4', harness='DeepSeek Harness',
         variant='', title='The Beach under the Glacier', prompt='the-beach-under-the-glacier', session='545a0bbe-c8ac-4bcb-a59a-43c1712b94ca',
         followups=1, date='28 Dec 2026', build_min=112, kb=683,
         blurb='1 h 44 m first pass, then 1 follow-up — 1 h 52 m of working time.'),
    dict(rel='Minimax M4/lifeguard-hut.html', slug='minimax-m4-lifeguard-hut', model='MiniMax M4', group='MiniMax M4', harness='DeepSeek Harness',
         variant='', title='Lifeguard Hut', prompt='lifeguard-hut', session='de6482e1-f8c7-42da-a40c-814476974083',
         followups=4, date='28 Dec 2026', build_min=154, kb=269,
         blurb='1 h 14 m first pass, then 4 follow-ups — 2 h 34 m of working time.'),
    dict(rel='Mistral 5 Nano/beach-under-the-glacier.html', slug='mistral-5-nano-beach-under-the-glacier', model='Mistral 5 Nano', group='Mistral 5 Nano', harness='DeepSeek Harness',
         variant='', title='The Beach under the Glacier', prompt='the-beach-under-the-glacier', session='6183b2bd-f02c-457f-b7e4-2f87d91f7870',
         followups=1, date='28 Dec 2026', build_min=109, kb=674,
         blurb='22 minutes first pass, then 1 follow-up — 1 h 49 m of working time.'),
    dict(rel='Mistral 5 Nano/lifeguard-hut.html', slug='mistral-5-nano-lifeguard-hut', model='Mistral 5 Nano', group='Mistral 5 Nano', harness='DeepSeek Harness',
         variant='', title='Lifeguard Hut', prompt='lifeguard-hut', session='5c6f792f-0693-4218-a8c3-d205fcdfd6ad',
         followups=3, date='28 Dec 2026', build_min=119, kb=69,
         blurb='1 h 31 m first pass, then 3 follow-ups — 1 h 59 m of working time.'),
    dict(rel='Qwen 4 35B A3B/glacier-beach-diorama.html', slug='qwen-4-35b-a3b-glacier-beach-diorama', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='The Beach under the Glacier', prompt='the-beach-under-the-glacier', session='aa9d47f8-b9ba-413a-a8c0-c0e0780256b3',
         followups=1, date='28 Dec 2026', build_min=212, kb=717,
         blurb='3 h 22 m first pass, then 1 follow-up — 3 h 32 m of working time.'),
    dict(rel='Qwen 4 35B A3B/lifeguard-hut.html', slug='qwen-4-35b-a3b-lifeguard-hut', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='Lifeguard Hut', prompt='lifeguard-hut', session='3e54a710-950f-444d-8d9b-0aa7723aa732',
         followups=1, date='28 Dec 2026', build_min=175, kb=744,
         blurb='2 h 40 m first pass, then 1 follow-up — 2 h 55 m of working time.'),
    dict(rel='Step 5/lavender-skep-yard.html', slug='step-5-lavender-skep-yard', model='Step 5', group='Step 5', harness='Step Code',
         variant='', title='The Lavender Skep Yard', prompt='lavender-skep-yard', session='01a2be9e-21d7-78e3-a66c-756cbda60803',
         followups=2, date='28 Dec 2026', build_min=39, kb=746,
         blurb='22 minutes first pass, then 2 follow-ups — 39 minutes of working time.'),
    dict(rel='Step 5/mosaic-at-half-tide.html', slug='step-5-mosaic-at-half-tide', model='Step 5', group='Step 5', harness='Step Code',
         variant='', title='The Mosaic at Half Tide', prompt='the-mosaic-at-half-tide', session='01a2bea0-2662-7db0-882e-1bf27237a38b',
         followups=1, date='28 Dec 2026', build_min=21, kb=728,
         blurb='12 minutes first pass, then 1 follow-up — 21 minutes of working time.'),
    dict(rel='Step 5/oasis.html', slug='step-5-oasis', model='Step 5', group='Step 5', harness='Step Code',
         variant='', title='The Oasis beneath the Arch', prompt='the-oasis-beneath-the-arch', session='01a2be9e-5141-7403-bd91-4bf091317935',
         followups=0, date='28 Dec 2026', build_min=13, kb=717,
         blurb='One pass, 13 minutes.'),
    dict(rel='Step 5/sky-temple.html', slug='step-5-sky-temple', model='Step 5', group='Step 5', harness='Step Code',
         variant='', title='THE PAGODA', prompt='pagoda', session='01a2be9d-ca3e-7db5-91c4-0f0a8989be05',
         followups=1, date='28 Dec 2026', build_min=128, kb=731,
         blurb='17 minutes first pass, then 1 follow-up — 2 h 8 m of working time.'),
    dict(rel='Step 5/the-mound-with-two-horizons.html', slug='step-5-the-mound-with-two-horizons', model='Step 5', group='Step 5', harness='Step Code',
         variant='', title='The Mound with Two Horizons', prompt='the-mound-with-two-horizons', session='01a2bea0-7294-78a2-bed7-a8b454887619',
         followups=0, date='28 Dec 2026', build_min=64, kb=743,
         blurb='One pass, 1 h 4 m.'),
    dict(rel='Step 5/factory-line.html', slug='step-5-factory-line', model='Step 5', group='Step 5', harness='Step Code',
         variant='', title='Factory Line', prompt='factory-line', session='01a2c237-e838-705d-b3ce-c4b004cbea63',
         followups=0, date='29 Dec 2026', build_min=21, kb=724,
         blurb='One pass, 21 minutes.'),
    dict(rel='Step 5/ship-engine-room.html', slug='step-5-ship-engine-room', model='Step 5', group='Step 5', harness='Step Code',
         variant='', title='Ship Engine Room', prompt='ship-engine-room', session='01a2c240-4ecf-758f-80e0-280161c56d11',
         followups=0, date='29 Dec 2026', build_min=69, kb=735,
         blurb='One pass, 1 h 9 m.'),
    dict(rel='Step 5/shoe-repair-shop.html', slug='step-5-shoe-repair-shop', model='Step 5', group='Step 5', harness='Step Code',
         variant='', title='Shoe Repair Shop', prompt='shoe-repair-shop', session='01a2c241-97ed-7d71-942c-a2dc8d9bc27e',
         followups=2, date='29 Dec 2026', build_min=66, kb=714,
         blurb='43 minutes first pass, then 2 follow-ups — 1 h 6 m of working time.'),
    dict(rel='Qwen 4 35B A3B/organ-promenade.html', slug='qwen-4-35b-a3b-organ-promenade', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='The Organ Under Gale Promenade', prompt='the-organ-under-gale-promenade', session='9e8a7021-d53e-4da8-b965-7b2af3b56e4a',
         followups=3, date='29 Dec 2026', build_min=66, kb=710,
         blurb='8 minutes first pass, then 3 follow-ups — 1 h 6 m of working time.'),
    dict(rel='DeepSeek V4.1 Flash 1214/meadow-of-balanced-stones.html', slug='deepseek-v4-1-flash-1214-meadow-of-balanced-stones', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='Step Code',
         variant='', title='The Meadow of Balanced Stones', prompt='the-meadow-of-balanced-stones', session='01a2c234-463f-734f-b678-5164685d429a',
         followups=4, date='30 Dec 2026', build_min=214, kb=965,
         blurb='1 h 58 m first pass, then 4 follow-ups — 3 h 34 m of working time.'),
    dict(rel='Qwen 4 35B - UD3.5 Q8 K XL + BF16 ngram/organ-under-gale.html', slug='qwen-4-35b-a3b-organ-under-gale', model='Qwen 4 35B A3B', group='Qwen 4 35B A3B', harness='DeepSeek Harness',
         variant='', title='The Organ Under Gale Promenade', prompt='the-organ-under-gale-promenade', session='ce044511-0fe4-4099-b051-6dd4a73440db',
         followups=0, date='29 Dec 2026', build_min=48, kb=711,
         blurb='One pass, 48 minutes.'),
    dict(rel='DeepSeek V4.1 Flash 1214/index.html', slug='deepseek-v4-1-flash-1214-index', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='Step Code',
         variant='', title='The Organ Under Gale Promenade', prompt='the-organ-under-gale-promenade', session='01a2c234-b12c-7366-a4ae-f63512bcdd2e',
         followups=2, date='29 Dec 2026', build_min=121, kb=925,
         blurb='1 h 40 m first pass, then 2 follow-ups — 2 h 1 m of working time.'),
    dict(rel='DeepSeek V4.1 Flash 1214/redwood-reach.html', slug='deepseek-v4-1-flash-1214-redwood-reach', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='Step Code',
         variant='', title='The High Walks of Redwood Reach', prompt='the-high-walks-of-redwood-reach', session='01a2c730-3913-7a9d-9726-d81064c73769',
         followups=4, date='30 Dec 2026', build_min=170, kb=953,
         blurb='1 h 13 m first pass, then 4 follow-ups — 2 h 50 m of working time.'),
    dict(rel='Step 5/cloud-combing-saddle.html', slug='step-5-cloud-combing-saddle', model='Step 5', group='Step 5', harness='Step Code',
         variant='', title='The Cloud-Combing Saddle', prompt='the-cloud-combing-saddle', session='01a2c732-084f-7f8e-88c4-c989222c4c30',
         followups=0, date='30 Dec 2026', build_min=31, kb=731,
         blurb='One pass, 31 minutes.'),
    dict(rel='Step 5/cloud-shadow-sundial.html', slug='step-5-cloud-shadow-sundial', model='Step 5', group='Step 5', harness='Step Code',
         variant='', title='The Cloud Shadow Sundial', prompt='the-cloud-shadow-sundial', session='01a2c732-45b2-795b-8a94-1a035110a1eb',
         followups=3, date='30 Dec 2026', build_min=65, kb=712,
         blurb='22 minutes first pass, then 3 follow-ups — 1 h 5 m of working time.'),
    dict(rel='Step 5/jackdaws-chimney.html', slug='step-5-jackdaws-chimney', model='Step 5', group='Step 5', harness='Step Code',
         variant='', title='The Jackdaw’s Chimney', prompt='the-jackdaw-s-chimney', session='01a2c732-7c94-7590-aab6-5e645a5c89ea',
         followups=3, date='30 Dec 2026', build_min=84, kb=751,
         blurb='39 minutes first pass, then 3 follow-ups — 1 h 24 m of working time.'),
    dict(rel='Step 5/medieval-village.html', slug='step-5-medieval-village', model='Step 5', group='Step 5', harness='Step Code',
         variant='', title='medieval-village', prompt='medieval-village-step-5', session='01a2c731-4388-75c5-a65d-ee4eb8c04332',
         followups=5, date='30 Dec 2026', build_min=86, kb=724,
         blurb='32 minutes first pass, then 5 follow-ups — 1 h 26 m of working time.'),
    dict(rel='Step 5/the-last-light.html', slug='step-5-the-last-light', model='Step 5', group='Step 5', harness='Step Code',
         variant='', title='THE LAST LIGHT', prompt='the-last-light', session='01a2c731-6101-7c4a-9035-1870177b1eec',
         followups=6, date='30 Dec 2026', build_min=81, kb=731,
         blurb='46 minutes first pass, then 6 follow-ups — 1 h 21 m of working time.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/redwood-reach.html', slug='deepseek-v4-1-flash-1214-redwood-reach-dsh', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='The High Walks of Redwood Reach', prompt='the-high-walks-of-redwood-reach', session='af5cad6f-59fe-4bcd-83bf-f7fb548aa9b8',
         followups=3, date='31 Dec 2026', build_min=113, kb=934,
         blurb='1 h 19 m first pass, then 3 follow-ups — 1 h 53 m of working time.'),
    dict(rel='Kimi K3.2 Flash/redwood-reach.html', slug='kimi-k3-2-flash-redwood-reach', model='Kimi K3.2 Flash', group='Kimi K3.2 Flash', harness='DeepSeek Harness',
         variant='', title='The High Walks of Redwood Reach', prompt='the-high-walks-of-redwood-reach', session='ef026a3b-df38-4c46-93d1-2208aa18e2f3',
         followups=2, date='31 Dec 2026', build_min=303, kb=921,
         blurb='1 h 59 m first pass, then 2 follow-ups — 5 h 3 m of working time.'),
    dict(rel='Kimi K3.2 Flash/the-organ-under-gale-promenade.html', slug='kimi-k3-2-flash-the-organ-under-gale-promenade', model='Kimi K3.2 Flash', group='Kimi K3.2 Flash', harness='DeepSeek Harness',
         variant='', title='The Organ Under Gale Promenade', prompt='the-organ-under-gale-promenade', session='dcfaaf06-fb88-45a4-ac1c-bc4d994daf90',
         followups=2, date='31 Dec 2026', build_min=121, kb=892,
         blurb='1 h 15 m first pass, then 2 follow-ups — 2 h 1 m of working time.'),
    dict(rel='Minimax M4/high-walks-of-redwood-reach.html', slug='minimax-m4-high-walks-of-redwood-reach', model='MiniMax M4', group='MiniMax M4', harness='DeepSeek Harness',
         variant='', title='The High Walks of Redwood Reach', prompt='the-high-walks-of-redwood-reach', session='e8015485-c1a0-4709-b3e8-80452b122a9e',
         followups=4, date='31 Dec 2026', build_min=224, kb=1068,
         blurb='1 h 30 m first pass, then 4 follow-ups — 3 h 44 m of working time.'),
    dict(rel='Minimax M4/organ-under-gale-promenade.html', slug='minimax-m4-organ-under-gale-promenade', model='MiniMax M4', group='MiniMax M4', harness='DeepSeek Harness',
         variant='', title='The Organ Under Gale Promenade', prompt='the-organ-under-gale-promenade', session='0e677d36-8d0c-4628-96e9-0a615d8db305',
         followups=3, date='31 Dec 2026', build_min=265, kb=1169,
         blurb='1 h 34 m first pass, then 3 follow-ups — 4 h 25 m of working time.'),
    dict(rel='Step 5/barrel-organ.html', slug='step-5-barrel-organ', model='Step 5', group='Step 5', harness='Step Code',
         variant='', title='The Barrel Organ at Chestnut Square', prompt='the-barrel-organ-at-chestnut-square', session='01a2c97e-85ab-7610-b06c-0b4b9f2d79d9',
         followups=2, date='31 Dec 2026', build_min=91, kb=742,
         blurb='56 minutes first pass, then 2 follow-ups — 1 h 31 m of working time.'),
    dict(rel='Step 5/fern-paddock.html', slug='step-5-fern-paddock', model='Step 5', group='Step 5', harness='Step Code',
         variant='', title='The Riding Lesson at Fern Paddock', prompt='the-riding-lesson-at-fern-paddock', session='01a2c980-5172-7040-974a-e1094b33fbac',
         followups=0, date='31 Dec 2026', build_min=35, kb=728,
         blurb='One pass, 31 minutes.'),
    dict(rel='Step 5/hilltop-pigeon-loft.html', slug='step-5-hilltop-pigeon-loft', model='Step 5', group='Step 5', harness='Step Code',
         variant='', title='The Hilltop Pigeon Loft', prompt='pigeon-loft', session='01a2c97e-c454-77b5-9e46-b6a1bf0c73d0',
         followups=1, date='31 Dec 2026', build_min=106, kb=736,
         blurb='1 h 31 m first pass, then 1 follow-up — 1 h 46 m of working time.'),
    dict(rel='Step 5/skipping-rope.html', slug='step-5-skipping-rope', model='Step 5', group='Step 5', harness='Step Code',
         variant='', title='Skipping Rope at Daisybank School', prompt='daisybank-skipping-rope', session='01a2c97d-cee2-7314-a58e-e3dab52e6063',
         followups=0, date='31 Dec 2026', build_min=38, kb=721,
         blurb='One pass, 38 minutes.'),
    dict(rel='Step 5/sledge-track-at-birch-fold.html', slug='step-5-sledge-track-at-birch-fold', model='Step 5', group='Step 5', harness='Step Code',
         variant='', title='The Sledge Track at Birch Fold', prompt='the-sledge-track', session='01a2c980-97f3-7695-a5f7-7270fc4eff57',
         followups=1, date='31 Dec 2026', build_min=58, kb=733,
         blurb='46 minutes first pass, then 1 follow-up — 58 minutes of working time.'),
    dict(rel='Step 5/tea-at-canoe-bivouac.html', slug='step-5-tea-at-canoe-bivouac', model='Step 5', group='Step 5', harness='Step Code',
         variant='', title='Tea at the Canoe Bivouac', prompt='tea-at-the-canoe-bivouac', session='01a2c97e-356c-7620-ad9f-c79949c9d526',
         followups=1, date='31 Dec 2026', build_min=100, kb=732,
         blurb='1 h 23 m first pass, then 1 follow-up — 1 h 40 m of working time.'),
    dict(rel='Step 5/the-bee-yard-in-clover.html', slug='step-5-the-bee-yard-in-clover', model='Step 5', group='Step 5', harness='Step Code',
         variant='', title='The Bee Yard in Clover', prompt='the-bee-yard-in-clover', session='01a2c97e-a8c1-706d-9cf6-5c3626f39082',
         followups=0, date='31 Dec 2026', build_min=57, kb=735,
         blurb='One pass, 57 minutes.'),
    dict(rel='Step 5/lift-at-gull-steps.html', slug='step-5-lift-at-gull-steps', model='Step 5', group='Step 5', harness='Step Code',
         variant='', title='The Lift at Gull Steps', prompt='lift-at-gull-steps', session='01a2ca78-e9c4-7f98-b794-6d396fb48d9d',
         followups=4, date='31 Dec 2026', build_min=105, kb=737,
         blurb='31 minutes first pass, then 4 follow-ups — 1 h 45 m of working time.'),
    dict(rel='Step 5/melon-house.html', slug='step-5-melon-house', model='Step 5', group='Step 5', harness='Step Code',
         variant='', title='The Melon House at Noon', prompt='melon-house', session='01a2ca92-6033-7121-875e-dcf74b9043d9',
         followups=3, date='31 Dec 2026', build_min=56, kb=727,
         blurb='27 minutes first pass, then 3 follow-ups — 56 minutes of working time.'),
    dict(rel='Step 5/milk-float.html', slug='step-5-milk-float', model='Step 5', group='Step 5', harness='Step Code',
         variant='', title='The Milk Float at Pear Tree Crossing', prompt='milk-float-crossing', session='01a2ca7a-3fde-7b85-94d8-3677eaf4d429',
         followups=0, date='31 Dec 2026', build_min=33, kb=727,
         blurb='One pass, 33 minutes.'),
    dict(rel='Step 5/pot-boat-at-peel-quay.html', slug='step-5-pot-boat-at-peel-quay', model='Step 5', group='Step 5', harness='Step Code',
         variant='', title='The Pot Boat at Peel Quay', prompt='the-pot-boat-at-peel-quay', session='01a2ca7a-7df0-7d2d-8027-13771e4845b3',
         followups=1, date='31 Dec 2026', build_min=46, kb=735,
         blurb='27 minutes first pass, then 1 follow-up — 46 minutes of working time.'),
    dict(rel='Step 5/reed-cut.html', slug='step-5-reed-cut', model='Step 5', group='Step 5', harness='Step Code',
         variant='', title='The Limekilns at Reed Cut', prompt='the-limekilns-at-reed-cut', session='01a2ca79-bee6-7cb1-a1d1-4aac5ef05dae',
         followups=2, date='31 Dec 2026', build_min=61, kb=743,
         blurb='29 minutes first pass, then 2 follow-ups — 1 h 1 m of working time.'),
    dict(rel='Step 5/repair-stand-birch-lane.html', slug='step-5-repair-stand-birch-lane', model='Step 5', group='Step 5', harness='Step Code',
         variant='', title='The Repair Stand on Birch Lane', prompt='the-repair-stand-on-birch-lane', session='01a2ca93-0f71-7ab4-8f07-6fe0fdafd209',
         followups=0, date='31 Dec 2026', build_min=41, kb=741,
         blurb='One pass, 41 minutes.'),
    dict(rel='Step 5/steam-under-the-chestnuts.html', slug='step-5-steam-under-the-chestnuts-step-code', model='Step 5', group='Step 5', harness='Step Code',
         variant='', title='Steam Under the Chestnuts', prompt='steam-under-the-chestnuts', session='01a2c97d-e912-75e5-9122-d39fa58e2f55',
         followups=2, date='31 Dec 2026', build_min=66, kb=736,
         blurb='50 minutes first pass, then 2 follow-ups — 1 h 6 m of working time.'),
    dict(rel='Step 5/sunday-at-the-tether-boat-pond.html', slug='step-5-sunday-at-the-tether-boat-pond-step-code', model='Step 5', group='Step 5', harness='Step Code',
         variant='', title='Sunday at the Tether Boat Pond', prompt='sunday-at-the-tether-boat-pond', session='01a2c97e-085a-7573-93d9-43088185265d',
         followups=2, date='31 Dec 2026', build_min=112, kb=723,
         blurb='38 minutes first pass, then 2 follow-ups — 1 h 52 m of working time.'),
    dict(rel='Step 5/sunday-tennis-rally.html', slug='step-5-sunday-tennis-rally', model='Step 5', group='Step 5', harness='Step Code',
         variant='', title='The Sunday Tennis Rally', prompt='tennis-rally', session='01a2ca7a-bd54-792f-b95c-ee0e3ccbf63a',
         followups=0, date='31 Dec 2026', build_min=36, kb=734,
         blurb='One pass, 36 minutes.'),
    dict(rel='Step 5/the-sails-at-chalk-hill.html', slug='step-5-the-sails-at-chalk-hill', model='Step 5', group='Step 5', harness='Step Code',
         variant='', title='The Sails at Chalk Hill', prompt='the-sails-at-chalk-hill', session='01a2ca96-4e3b-7c3e-ab40-7fb8c4bb4f01',
         followups=1, date='31 Dec 2026', build_min=36, kb=724,
         blurb='28 minutes first pass, then 1 follow-up — 36 minutes of working time.'),
    dict(rel='Step 5/wash-day.html', slug='step-5-wash-day', model='Step 5', group='Step 5', harness='Step Code',
         variant='', title='Wash Day Behind the Terraces', prompt='wash-day-behind-the-terraces', session='01a2ca7b-0924-7dbc-ac49-c369843abd4c',
         followups=3, date='31 Dec 2026', build_min=37, kb=725,
         blurb='20 minutes first pass, then 3 follow-ups — 37 minutes of working time.'),
    dict(rel='DeepSeek-V4.1-Flash-1214/index.html', slug='deepseek-v4-1-flash-1214-index-dsh', model='DeepSeek V4.1 Flash 1214', group='DeepSeek V4.1 Flash 1214', harness='DeepSeek Harness',
         variant='', title='The Organ under Gale Promenade', prompt='the-organ-under-gale-promenade', session='d0ca6430-c37b-46fc-bde5-d8a93d187cf7',
         followups=0, date='31 Dec 2026', build_min=17, kb=1206,
         blurb='One pass, 17 minutes.'),
    dict(rel='Step 5/aircraft-hangar.html', slug='step-5-aircraft-hangar', model='Step 5', group='Step 5', harness='Step Code',
         variant='', title='Aircraft Hangar', prompt='aircraft-hangar', session='01a2ce2b-d1d4-789c-a7e7-1ed7cd431bf8',
         followups=2, date='31 Dec 2026', build_min=61, kb=709,
         blurb='33 minutes first pass, then 2 follow-ups — 1 h 1 m of working time.'),
    dict(rel='Step 5/fruit-market.html', slug='step-5-fruit-market', model='Step 5', group='Step 5', harness='Step Code',
         variant='', title='Fruit Market', prompt='fruit-market', session='01a2ce37-bcec-7531-8dd9-0e051572f73b',
         followups=1, date='31 Dec 2026', build_min=88, kb=730,
         blurb='1 h 21 m first pass, then 1 follow-up — 1 h 28 m of working time.'),
    dict(rel='Step 5/lunar-drill.html', slug='step-5-lunar-drill', model='Step 5', group='Step 5', harness='Step Code',
         variant='', title='Lunar Drill Site', prompt='lunar-drill-site', session='01a2ce2d-9f83-789c-ab30-e75234a35024',
         followups=4, date='31 Dec 2026', build_min=42, kb=724,
         blurb='29 minutes first pass, then 4 follow-ups — 42 minutes of working time.'),
    dict(rel='Step 5/map-room.html', slug='step-5-map-room', model='Step 5', group='Step 5', harness='Step Code',
         variant='', title='Map Room', prompt='map-room', session='01a2ce35-5396-7418-8281-9d3dcacad92d',
         followups=2, date='31 Dec 2026', build_min=57, kb=722,
         blurb='47 minutes first pass, then 2 follow-ups — 57 minutes of working time.'),
    dict(rel='Step 5/music-classroom.html', slug='step-5-music-classroom', model='Step 5', group='Step 5', harness='Step Code',
         variant='', title='Music Classroom', prompt='music-classroom', session='01a2ce36-215c-7289-80c2-fedfd2c3499d',
         followups=0, date='31 Dec 2026', build_min=65, kb=733,
         blurb='One pass, 1 h 5 m.'),
    dict(rel='Step 5/rescue-robot.html', slug='step-5-rescue-robot', model='Step 5', group='Step 5', harness='Step Code',
         variant='', title='Rescue Robot', prompt='rescue-robot', session='01a2ce36-dbd6-755b-a4c3-0b5455ccd6a8',
         followups=1, date='31 Dec 2026', build_min=71, kb=729,
         blurb='1 h 7 m first pass, then 1 follow-up — 1 h 11 m of working time.'),
    dict(rel='Step 5/roadside-diner.html', slug='step-5-roadside-diner', model='Step 5', group='Step 5', harness='Step Code',
         variant='', title='Roadside Diner', prompt='roadside-diner', session='01a2ce38-8a58-74ec-85bd-278ab0f33e52',
         followups=0, date='31 Dec 2026', build_min=55, kb=719,
         blurb='One pass, 55 minutes.'),
    dict(rel='Kimi K3.2 Flash (fixed prompts)/bird-flying-above-its-nest.html', slug='kimi-k3-2-flash-bird-flying-above-its-nest', model='Kimi K3.2 Flash', group='Kimi K3.2 Flash', harness='Kimi Code',
         variant='', title='Bird Flying Above Its Nest', prompt='bird-flying-above-its-nest', session='ebca11caa9e7b78cadd4f59e',
         followups=1, date='01 Jan 2027', build_min=70, kb=568,
         blurb='2 minutes first pass, then 1 follow-up — 1 h 10 m of working time.'),
    dict(rel='Kimi K3.2 Flash (fixed prompts)/bird-nests-in-a-riverbank.html', slug='kimi-k3-2-flash-bird-nests-in-a-riverbank', model='Kimi K3.2 Flash', group='Kimi K3.2 Flash', harness='Kimi Code',
         variant='', title='Bird Nests in a Riverbank', prompt='bird-nests-in-a-riverbank', session='bbf47cefdc56af5f4aac90c9',
         followups=1, date='01 Jan 2027', build_min=64, kb=783,
         blurb='36 minutes first pass, then 1 follow-up — 1 h 4 m of working time.'),
    dict(rel='Kimi K3.2 Flash (fixed prompts)/floating-flower-market.html', slug='kimi-k3-2-flash-floating-flower-market', model='Kimi K3.2 Flash', group='Kimi K3.2 Flash', harness='Kimi Code',
         variant='', title='Floating Flower Market', prompt='floating-flower-market', session='18f79dede2ab4a48894590f8',
         followups=1, date='01 Jan 2027', build_min=70, kb=680,
         blurb='56 minutes first pass, then 1 follow-up — 1 h 10 m of working time.'),
    dict(rel='Kimi K3.2 Flash (fixed prompts)/freezing-beach-with-floating-ice.html', slug='kimi-k3-2-flash-freezing-beach-with-floating-ice', model='Kimi K3.2 Flash', group='Kimi K3.2 Flash', harness='Kimi Code',
         variant='', title='Freezing Beach with Floating Ice', prompt='freezing-beach-with-floating-ice', session='e381505c85e28efe8ac7460c',
         followups=3, date='01 Jan 2027', build_min=61, kb=742,
         blurb='57 minutes first pass, then 3 follow-ups — 1 h 1 m of working time.'),
    dict(rel='Kimi K3.2 Flash (fixed prompts)/the-plovers-shingle-spit.html', slug='kimi-k3-2-flash-the-plovers-shingle-spit', model='Kimi K3.2 Flash', group='Kimi K3.2 Flash', harness='Kimi Code',
         variant='', title='The Plover’s Shingle Spit', prompt='the-plover-s-shingle-spit', session='85a2f91a57fe7fef456a14d1',
         followups=1, date='01 Jan 2027', build_min=65, kb=755,
         blurb='54 minutes first pass, then 1 follow-up — 1 h 5 m of working time.'),
    dict(rel='Kimi K3.2 Flash (fixed prompts)/the-poppy-seed-astronomer.html', slug='kimi-k3-2-flash-the-poppy-seed-astronomer', model='Kimi K3.2 Flash', group='Kimi K3.2 Flash', harness='Kimi Code',
         variant='', title='The Poppy Seed Astronomer', prompt='the-poppy-seed-astronomer', session='eaadfe5c36e3c98f0ee58c13',
         followups=1, date='01 Jan 2027', build_min=34, kb=749,
         blurb='34 minutes first pass, then 1 follow-up — 34 minutes of working time.'),
    dict(rel='Kimi K3.2 Flash (fixed prompts)/two-rivers-one-bell-tower.html', slug='kimi-k3-2-flash-two-rivers-one-bell-tower', model='Kimi K3.2 Flash', group='Kimi K3.2 Flash', harness='Kimi Code',
         variant='', title='Two Rivers, One Bell Tower', prompt='two-rivers-one-bell-tower', session='4c2db8af9cc5071b32c7b1cc',
         followups=2, date='01 Jan 2027', build_min=108, kb=776,
         blurb='16 minutes first pass, then 2 follow-ups — 1 h 48 m of working time.'),
    dict(rel='Kimi K3.2 Flash (fixed prompts)/bird-on-giant-lily-pad.html', slug='kimi-k3-2-flash-bird-on-giant-lily-pad', model='Kimi K3.2 Flash', group='Kimi K3.2 Flash', harness='Kimi Code',
         variant='', title='Bird on Giant Lily Pad', prompt='bird-on-giant-lily-pad', session='bc32e1343b278803defeda3c',
         followups=1, date='01 Jan 2027', build_min=261, kb=855,
         blurb='1 h 10 m first pass, then 1 follow-up — 4 h 21 m of working time.'),
    dict(rel='Kimi K3.2 Flash (fixed prompts)/coral-island-and-beach.html', slug='kimi-k3-2-flash-coral-island-and-beach', model='Kimi K3.2 Flash', group='Kimi K3.2 Flash', harness='Kimi Code',
         variant='', title='Coral Island and Beach', prompt='coral-island-and-beach', session='4cfdff30d7a5251edc8265d7',
         followups=2, date='02 Jan 2027', build_min=99, kb=560,
         blurb='37 minutes first pass, then 2 follow-ups — 1 h 39 m of working time.'),
    dict(rel='Kimi K3.2 Flash (fixed prompts)/crab-holes-at-low-tide.html', slug='kimi-k3-2-flash-crab-holes-at-low-tide', model='Kimi K3.2 Flash', group='Kimi K3.2 Flash', harness='Kimi Code',
         variant='', title='Crab Holes at Low Tide', prompt='crab-holes-at-low-tide', session='da28c613be2fe8f3d441a368',
         followups=2, date='02 Jan 2027', build_min=60, kb=766,
         blurb='58 minutes first pass, then 2 follow-ups — 1 h of working time.'),
    dict(rel='Kimi K3.2 Flash (fixed prompts)/desert-courtyard.html', slug='kimi-k3-2-flash-desert-courtyard', model='Kimi K3.2 Flash', group='Kimi K3.2 Flash', harness='Kimi Code',
         variant='', title='Desert Courtyard and Underground Water', prompt='desert-courtyard-and-underground-water', session='f6360e5c56756f954b6ca387',
         followups=1, date='01 Jan 2027', build_min=90, kb=774,
         blurb='16 minutes first pass, then 1 follow-up — 1 h 30 m of working time.'),
    dict(rel='Kimi K3.2 Flash (fixed prompts)/desert-garden-under-rock-arch.html', slug='kimi-k3-2-flash-desert-garden-under-rock-arch', model='Kimi K3.2 Flash', group='Kimi K3.2 Flash', harness='Kimi Code',
         variant='', title='Desert Garden Under Rock Arch', prompt='desert-garden-under-rock-arch', session='fac26e9b825a3dc04944a8a3',
         followups=2, date='02 Jan 2027', build_min=85, kb=806,
         blurb='35 minutes first pass, then 2 follow-ups — 1 h 25 m of working time.'),
    dict(rel='Kimi K3.2 Flash (fixed prompts)/dutch-fields-below-river-level.html', slug='kimi-k3-2-flash-dutch-fields-below-river-level', model='Kimi K3.2 Flash', group='Kimi K3.2 Flash', harness='Kimi Code',
         variant='', title='Dutch Fields Below River Level', prompt='dutch-fields-below-river-level', session='b07b31f0ca1079915d1ba10f',
         followups=1, date='01 Jan 2027', build_min=103, kb=896,
         blurb='35 minutes first pass, then 1 follow-up — 1 h 43 m of working time.'),
    dict(rel='Kimi K3.2 Flash (fixed prompts)/fallen-logs-blocking-a-stream.html', slug='kimi-k3-2-flash-fallen-logs-blocking-a-stream', model='Kimi K3.2 Flash', group='Kimi K3.2 Flash', harness='Kimi Code',
         variant='', title='Fallen Logs Blocking a Stream', prompt='fallen-logs-blocking-a-stream', session='733d599145f3143be7d3c631',
         followups=2, date='02 Jan 2027', build_min=91, kb=770,
         blurb='39 minutes first pass, then 2 follow-ups — 1 h 31 m of working time.'),
    dict(rel='Kimi K3.2 Flash (fixed prompts)/flock-of-birds-over-mudflats.html', slug='kimi-k3-2-flash-flock-of-birds-over-mudflats', model='Kimi K3.2 Flash', group='Kimi K3.2 Flash', harness='Kimi Code',
         variant='', title='Flock of Birds over Mudflats', prompt='flock-of-birds-over-mudflats', session='d9fc0caacd2ba83d475e623f',
         followups=1, date='02 Jan 2027', build_min=128, kb=781,
         blurb='22 minutes first pass, then 1 follow-up — 2 h 8 m of working time.'),
    dict(rel='Kimi K3.2 Flash (fixed prompts)/frosty-pear-orchard.html', slug='kimi-k3-2-flash-frosty-pear-orchard', model='Kimi K3.2 Flash', group='Kimi K3.2 Flash', harness='Kimi Code',
         variant='', title='Frosty Pear Orchard', prompt='frosty-pear-orchard', session='3fe4a4b4bbe3c7e2854d5c45',
         followups=1, date='02 Jan 2027', build_min=50, kb=596,
         blurb='20 minutes first pass, then 1 follow-up — 50 minutes of working time.'),
    dict(rel='Kimi K3.2 Flash (fixed prompts)/garden-observatory-in-poppy-field.html', slug='kimi-k3-2-flash-garden-observatory-in-poppy-field', model='Kimi K3.2 Flash', group='Kimi K3.2 Flash', harness='Kimi Code',
         variant='', title='Garden Observatory in Poppy Field', prompt='garden-observatory-in-poppy-field', session='e5796a29808f1df1cabcb108',
         followups=1, date='02 Jan 2027', build_min=38, kb=760,
         blurb='35 minutes first pass, then 1 follow-up — 38 minutes of working time.'),
    dict(rel='Kimi K3.2 Flash (fixed prompts)/garden-on-a-natural-bridge.html', slug='kimi-k3-2-flash-garden-on-a-natural-bridge', model='Kimi K3.2 Flash', group='Kimi K3.2 Flash', harness='Kimi Code',
         variant='', title='Garden on a Natural Bridge', prompt='garden-on-a-natural-bridge', session='95e383fd9084380b12a1d2b7',
         followups=0, date='02 Jan 2027', build_min=100, kb=785,
         blurb='One pass, 58 minutes.'),
    dict(rel='Kimi K3.2 Flash (fixed prompts)/hop-drying-house-and-garden.html', slug='kimi-k3-2-flash-hop-drying-house-and-garden', model='Kimi K3.2 Flash', group='Kimi K3.2 Flash', harness='Kimi Code',
         variant='', title='Hop Drying House and Garden', prompt='hop-drying-house-and-garden', session='932ac94c41a14090635dc737',
         followups=1, date='02 Jan 2027', build_min=56, kb=801,
         blurb='18 minutes first pass, then 1 follow-up — 56 minutes of working time.'),
    dict(rel='Kimi K3.2 Flash (fixed prompts)/hot-spring-bath-in-snow.html', slug='kimi-k3-2-flash-hot-spring-bath-in-snow', model='Kimi K3.2 Flash', group='Kimi K3.2 Flash', harness='Kimi Code',
         variant='', title='Hot Spring Bath in Snow', prompt='hot-spring-bath-in-snow', session='69aba3e89def04a11cd7f573',
         followups=1, date='02 Jan 2027', build_min=65, kb=756,
         blurb='20 minutes first pass, then 1 follow-up — 1 h 5 m of working time.'),
    dict(rel='Kimi K3.2 Flash (fixed prompts)/insects-walking-on-pond-water.html', slug='kimi-k3-2-flash-insects-walking-on-pond-water', model='Kimi K3.2 Flash', group='Kimi K3.2 Flash', harness='Kimi Code',
         variant='', title='Insects Walking on Pond Water', prompt='insects-walking-on-pond-water', session='40753728d207d6c5378ca68d',
         followups=2, date='02 Jan 2027', build_min=50, kb=753,
         blurb='33 minutes first pass, then 2 follow-ups — 50 minutes of working time.'),
    dict(rel='Kimi K3.2 Flash (fixed prompts)/island-path-covered-by-tide.html', slug='kimi-k3-2-flash-island-path-covered-by-tide', model='Kimi K3.2 Flash', group='Kimi K3.2 Flash', harness='Kimi Code',
         variant='', title='Island Path Covered by Tide', prompt='island-path-covered-by-tide', session='fdf036dc03463e5f9d302a9d',
         followups=1, date='02 Jan 2027', build_min=59, kb=598,
         blurb='41 minutes first pass, then 1 follow-up — 59 minutes of working time.'),
    dict(rel='Kimi K3.2 Flash (fixed prompts)/kayaking-down-a-mountain-stream.html', slug='kimi-k3-2-flash-kayaking-down-a-mountain-stream', model='Kimi K3.2 Flash', group='Kimi K3.2 Flash', harness='Kimi Code',
         variant='', title='Kayaking Down a Mountain Stream', prompt='kayaking-down-a-mountain-stream', session='928693dc706df1334ad425e3',
         followups=1, date='02 Jan 2027', build_min=53, kb=739,
         blurb='53 minutes first pass, then 1 follow-up — 53 minutes of working time.'),
            ]

# owner-set reading order (26 Nov): most-used models first. Groups not named here fall to the end,
# so a new model still appears without editing this list.
# A workspace often keeps the same build twice — <name>.html at the root and a copy in build-<x>/ —
# and both land on one slug, which would put two identical cards side by side. Keep the first
# (workspace-root) record; report the rest so a genuine clash is visible in the log.
_seen_slugs, _unique = set(), []
for _b in BUILDS:
    if _b["slug"] in _seen_slugs:
        print(f"   duplicate build ignored: {_b['rel']} (slug {_b['slug']} already taken)", flush=True)
        continue
    _seen_slugs.add(_b["slug"])
    _unique.append(_b)
BUILDS = _unique


# display label for a section heading only — the group key, the model field on every card and the
# slugs stay exactly as they are
GROUP_LABEL = {"HungerG": "HungerG (Step 5)"}

GROUP_ORDER = ['DeepSeek V4.1 Flash 1214', 'DeepSeek V4.1 Flash 1214 — MiniMax Code', 'DeepSeek V4.1 Flash 1017', 'Mistral 5 Flash', 'Mistral 5 Nano', 'Qwen 4 Max', 'Qwen 4 35B A3B', 'Muse Ember 1.1', 'MiniMax M4', 'GLM-5.4', 'Step 5', 'Inkling-2-Mini', 'Ling-3.2-Air', 'Hy4 Flash - API', 'Hy4 Flash - Maya', 'Qwen3.8 Flash-Next', 'Qwen3.8-27B', 'HY4', 'Qwen 4 Preview', 'HungerG', 'SubQ Savant 1.4', 'Tinsel Alpha', 'Astra 6.3', 'DeepSeek 1214', 'Muse Glimmer 1.5', 'Kimi K3.2 Flash', 'Hy4.1 flash']

sess = json.load(open(DOCS / "model-testing-prompts.json"))
pack = json.load(open(DOCS / "pack-prompts.json"))
SERVING = json.load(open(DOCS / "model-testing-serving.json"))


def pack_prompt(name):
    for k, v in pack.items():
        if k.lower().startswith(name.lower()):
            return re.sub(r"^```text\n", "", re.sub(r"\n```$", "", v)).strip()
    raise KeyError(name)


def prompt_for(key):
    if key is None:
        return None
    if key.startswith("pack:"):
        n = key.split(":", 1)[1]
        return pack_prompt("Sky Temple" if n == "sky-temple" else "Dusk Cityline")
    return sess["spec_prompts"][key]


CARDS = {(c["rel"].replace("\\", "/")): c for c in json.load(open(DOCS / "model-testing-cards.json"))}
STATS = json.load(open(DOCS / "model-testing-build-stats.json"))


def meta(b):
    """Size and the ORIGINAL build date — the files were copied into the repo, so mtime lies."""
    p = DEMOS / b["rel"]
    kb = b.get("kb") or max(1, round(p.stat().st_size / 1024))
    c = CARDS.get(b["rel"].replace("\\", "/"), {})
    return kb, b.get("date") or c.get("date", "")


STYLE = """<style>
:root{
  --bg:#15130F; --ink:#EDE5D8; --dim:#9A9184; --mute:#8C8377;
  --line:#332E27; --line-2:#4a4132; --accent:#D8A73C;
  --display:'Franklin Gothic Demi Cond','Franklin Gothic Medium Cond','Franklin Gothic Medium','Franklin Gothic','Arial Narrow','Liberation Sans Narrow','Nimbus Sans Narrow',Arial,sans-serif;
  --sans:ui-sans-serif,system-ui,-apple-system,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;
  --mono:'DejaVu Sans Mono',ui-monospace,SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace;
  --ease-out:cubic-bezier(.22,.61,.36,1);
  --ease-out2:cubic-bezier(.16,1,.3,1);
}
*,*::before,*::after{box-sizing:border-box;margin:0;padding:0}
html{scroll-behavior:smooth;overflow-x:clip;scrollbar-color:var(--line-2) var(--bg)}
body{background:var(--bg);color:var(--ink);font-family:var(--sans);line-height:1.62;font-size:16px;-webkit-font-smoothing:antialiased;overflow-x:clip;position:relative}
body::before{content:"";position:fixed;inset:0;z-index:0;pointer-events:none;opacity:.06;
  background-image:url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='160' height='160'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='2' stitchTiles='stitch'/><feColorMatrix type='saturate' values='0'/></filter><rect width='160' height='160' filter='url(%23n)'/></svg>");
  background-size:160px 160px}
body>*{position:relative;z-index:1}
.fx-bg{position:fixed;inset:0;z-index:0;pointer-events:none;background-image:url("data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSI2MDAiIGhlaWdodD0iNjAwIiB2aWV3Qm94PSIwIDAgNjAwIDYwMCI+PGcgZmlsbD0ibm9uZSIgc3Ryb2tlPSIjRDhBNzNDIiBzdHJva2Utd2lkdGg9IjEuNiIgc3Ryb2tlLWxpbmVjYXA9InJvdW5kIiBzdHJva2UtbGluZWpvaW49InJvdW5kIiBzdHJva2Utb3BhY2l0eT0iLjE3Ij48cGF0aCBkPSJNMzYgNzAgSDEyMCBMMTYwIDExMCBIMjUwIi8+PHBhdGggZD0iTTM2IDkyIEgxMTIgTDE1MCAxMzAgSDIxNCIvPjxwYXRoIGQ9Ik0zMzAgNTIgSDQxMiBMNDU4IDk4IFYxODQiLz48cGF0aCBkPSJNNDg2IDQ2IFYxMzIgTDQ0NiAxNzIgSDM4NCIvPjxwYXRoIGQ9Ik01MjggMzAwIFYzOTYgTDQ4OCA0MzYgSDM4NiIvPjxwYXRoIGQ9Ik01NCAzMDAgSDE1MCBMMTk2IDM0NiBIMzEwIEwzNDQgMzgwIEg0NDgiLz48cGF0aCBkPSJNODIgNDg2IEgxOTAgTDIzMiA0NDQgSDMxOCIvPjxwYXRoIGQ9Ik00MDAgNTIwIEg0NzIgTDUxNiA0NzYgVjQxNCIvPjxjaXJjbGUgY3g9IjM2IiBjeT0iNzAiIHI9IjUiIGZpbGw9IiMxNTEzMEYiLz48Y2lyY2xlIGN4PSIyNTAiIGN5PSIxMTAiIHI9IjUiIGZpbGw9IiMxNTEzMEYiLz48Y2lyY2xlIGN4PSIzNiIgY3k9IjkyIiByPSI1IiBmaWxsPSIjMTUxMzBGIi8+PGNpcmNsZSBjeD0iMjE0IiBjeT0iMTMwIiByPSI1IiBmaWxsPSIjMTUxMzBGIi8+PGNpcmNsZSBjeD0iMzMwIiBjeT0iNTIiIHI9IjUiIGZpbGw9IiMxNTEzMEYiLz48Y2lyY2xlIGN4PSI0NTgiIGN5PSIxODQiIHI9IjUiIGZpbGw9IiMxNTEzMEYiLz48Y2lyY2xlIGN4PSI0ODYiIGN5PSI0NiIgcj0iNSIgZmlsbD0iIzE1MTMwRiIvPjxjaXJjbGUgY3g9IjM4NCIgY3k9IjE3MiIgcj0iNSIgZmlsbD0iIzE1MTMwRiIvPjxjaXJjbGUgY3g9IjUyOCIgY3k9IjMwMCIgcj0iNSIgZmlsbD0iIzE1MTMwRiIvPjxjaXJjbGUgY3g9IjM4NiIgY3k9IjQzNiIgcj0iNSIgZmlsbD0iIzE1MTMwRiIvPjxjaXJjbGUgY3g9IjU0IiBjeT0iMzAwIiByPSI1IiBmaWxsPSIjMTUxMzBGIi8+PGNpcmNsZSBjeD0iNDQ4IiBjeT0iMzgwIiByPSI1IiBmaWxsPSIjMTUxMzBGIi8+PGNpcmNsZSBjeD0iODIiIGN5PSI0ODYiIHI9IjUiIGZpbGw9IiMxNTEzMEYiLz48Y2lyY2xlIGN4PSIzMTgiIGN5PSI0NDQiIHI9IjUiIGZpbGw9IiMxNTEzMEYiLz48Y2lyY2xlIGN4PSI0MDAiIGN5PSI1MjAiIHI9IjUiIGZpbGw9IiMxNTEzMEYiLz48Y2lyY2xlIGN4PSI0MTQiIGN5PSI0NzYiIHI9IjUiIGZpbGw9IiMxNTEzMEYiLz48Y2lyY2xlIGN4PSIxMjAiIGN5PSI3MCIgcj0iMy40IiBmaWxsPSIjRDhBNzNDIiBzdHJva2U9Im5vbmUiLz48Y2lyY2xlIGN4PSI0MTIiIGN5PSI1MiIgcj0iMy40IiBmaWxsPSIjRDhBNzNDIiBzdHJva2U9Im5vbmUiLz48Y2lyY2xlIGN4PSIxOTYiIGN5PSIzNDYiIHI9IjMuNCIgZmlsbD0iI0Q4QTczQyIgc3Ryb2tlPSJub25lIi8+PGNpcmNsZSBjeD0iMjMyIiBjeT0iNDQ0IiByPSIzLjQiIGZpbGw9IiNEOEE3M0MiIHN0cm9rZT0ibm9uZSIvPjwvZz48L3N2Zz4=");background-size:600px 600px;background-repeat:repeat}
::selection{background:rgba(216,167,60,.28);color:var(--ink)}
a{color:var(--ink);text-decoration:underline;text-decoration-color:var(--line-2);text-underline-offset:3px;text-decoration-thickness:1px;transition:color .2s,text-decoration-color .2s}
a:hover{color:var(--accent);text-decoration-color:var(--accent)}
a:focus-visible,button:focus-visible,summary:focus-visible{outline:2px solid var(--accent);outline-offset:3px}
code{font-family:var(--mono);font-size:.9em;background:#1d1a14;padding:1px 5px;color:var(--ink)}
.skip{position:absolute;left:-9999px;top:0}
.skip:focus{left:16px;top:12px;z-index:70;background:var(--bg);padding:8px 14px}
.wrap{max-width:1240px;margin:0 auto;padding:0 32px}
.wrap.gal-wrap{background:#191611;border:1px solid var(--line-2);margin-top:24px;padding-bottom:34px}
.progress{position:fixed;left:0;right:0;top:0;height:2px;z-index:60;pointer-events:none}
.progress i{display:block;height:100%;background:var(--accent);transform:scaleX(0);transform-origin:0 50%}

/* top + heading */
.gal-top{padding:26px 0 0;display:flex;justify-content:space-between;align-items:center;gap:16px}
.gal-back{font-family:var(--display);font-size:17px;font-weight:600;letter-spacing:.09em;text-transform:uppercase;color:var(--ink);text-decoration:none}
.gal-back:hover{color:var(--accent)}
.gal-top-r{font-size:12.5px;color:var(--mute)}
.gal-h1{font-family:var(--display);font-weight:600;font-size:clamp(40px,7.4vw,112px);line-height:.88;letter-spacing:.004em;text-transform:uppercase;color:var(--accent);margin-top:clamp(22px,5vh,56px)}
.gal-lede{font-size:16.5px;line-height:1.6;color:var(--dim);margin-top:18px;max-width:68ch}
.gal-meta{font-size:12.5px;color:var(--mute);margin-top:14px;line-height:1.8}

/* sections (gallery index) */
.gal-sec-m{border-top:1px solid var(--line)}
.gal-sec-m:first-of-type{margin-top:46px}
.gal-sec-m:last-of-type{border-bottom:1px solid var(--line)}
.gal-sec-m>summary{display:flex;align-items:baseline;gap:18px;cursor:pointer;list-style:none;padding:16px 0}
.gal-sec-m>summary::-webkit-details-marker{display:none}
.gal-sec-t{font-family:var(--display);font-weight:600;font-size:clamp(24px,3.2vw,44px);line-height:1;letter-spacing:.005em;text-transform:uppercase;color:var(--ink);transition:color .2s}
.gal-sec-m>summary:hover .gal-sec-t{color:var(--accent)}
.gal-sec-c{font-size:13px;color:var(--mute);white-space:nowrap;margin-left:auto}
.gal-sec-m>summary::after{content:"+";margin-left:8px;font-family:var(--sans);font-size:24px;font-weight:300;line-height:1;color:var(--accent);width:22px;text-align:right}
.gal-sec-m[open]>summary::after{content:"\\2212"}
.gal-sec-s{font-size:14.5px;color:var(--dim);margin:0 0 22px;max-width:74ch}

/* harness subsection */
.gal-h{margin:26px 0 0}
.gal-h>summary{display:flex;align-items:baseline;gap:12px;cursor:pointer;list-style:none;padding:0 0 10px;border-bottom:1px solid var(--line)}
.gal-h>summary::-webkit-details-marker{display:none}
.gal-h-t{font-size:13px;color:var(--dim)}
.gal-h-c{font-size:12.5px;color:var(--mute);margin-left:auto}
.gal-h>summary::after{content:"+";font-family:var(--sans);font-size:16px;line-height:1;color:var(--mute);width:13px;text-align:center}
.gal-h[open]>summary::after{content:"\\2212";color:var(--accent)}
.gal-h .gal-grid{margin-top:22px}

/* cards */
.gal-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:14px;margin-top:18px;padding:0 0 26px}
.gal-card{display:flex;flex-direction:column;min-width:0;background:transparent;border:1px solid var(--line);color:inherit;transition:border-color .18s ease}
.gal-card:hover{border-color:var(--accent)}
.gal-card:focus-visible{border-color:var(--accent);outline:1px solid var(--accent);outline-offset:2px}
.gal-thumbwrap{display:block;aspect-ratio:4/3;overflow:hidden;border-bottom:1px solid var(--line);background:#0c0b08}
.gal-thumbwrap img{display:block;width:100%;height:100%;object-fit:cover;filter:saturate(.96) brightness(.94);transition:filter .25s var(--ease-out)}
.gal-card:hover .gal-thumbwrap img{filter:saturate(1.04) brightness(1)}
.gal-thumbwrap.empty{background:#12100c}
.gal-body{padding:14px 16px 16px;display:flex;flex-direction:column;gap:6px;flex:1;min-width:0}
.gal-t{font-family:var(--display);font-size:19px;font-weight:600;line-height:1.15;letter-spacing:.005em;color:var(--ink)}
.gal-m{font-family:var(--mono);font-size:11px;letter-spacing:.06em;text-transform:uppercase;color:var(--dim);margin-top:2px}
.gal-time{font-family:var(--mono);font-size:10.5px;letter-spacing:.1em;text-transform:uppercase;color:var(--dim)}
.gal-go{font-family:var(--mono);font-size:11px;letter-spacing:.06em;color:var(--accent);margin-top:auto;padding-top:12px;transition:transform .2s var(--ease-out)}
.gal-card:hover .gal-go{transform:translateX(3px)}
.gal-chip{align-self:flex-start;display:inline-block;font-family:var(--mono);font-size:9.5px;letter-spacing:.13em;text-transform:uppercase;padding:3px 8px;border:1px solid var(--line-2);color:var(--dim);margin-top:2px}
.gal-chip.local{color:var(--accent);border-color:rgba(216,167,60,.45)}
.gal-chip.cloud{color:var(--mute)}
.gal-chip.unknown{color:var(--mute);border-style:dashed}

/* build page */
.gal-sec{margin-top:84px}
.gal-sec .gal-sec-t{display:block;margin-bottom:10px}
.gal-stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:14px 24px;margin-top:26px;padding:16px 0;border-top:1px solid var(--line);border-bottom:1px solid var(--line)}
.gal-stat{display:flex;flex-direction:column;gap:4px;min-width:0}
.gal-stat-k{font-size:12px;color:var(--mute)}
.gal-stat-v{font-family:var(--mono);font-size:12.5px;color:var(--ink);white-space:nowrap}
.gal-hero{margin:34px 0 6px;border:1px solid var(--line);background:#0c0b08;overflow:hidden}
.gal-hero img{display:block;width:100%;height:auto;transition:transform 1.2s var(--ease-out2)}
.gal-hero:hover img{transform:scale(1.02)}
.gal-hero figcaption{font-size:12.5px;color:var(--mute);padding:10px 14px;border-top:1px solid var(--line)}
.gal-dl{display:grid;grid-template-columns:170px 1fr;margin-top:10px;border-top:1px solid var(--line)}
.gal-dl dt{font-size:12.5px;color:var(--mute);padding:13px 18px 13px 0;border-bottom:1px solid var(--line)}
.gal-dl dd{font-size:14px;color:var(--dim);padding:13px 0;border-bottom:1px solid var(--line);line-height:1.6}
.gal-res{border:1px solid var(--line);background:#17140f}
.gal-rt{padding:26px}
.gal-rt-t{font-family:var(--display);font-weight:600;font-size:26px;line-height:1.05}
.gal-rm{font-size:12.5px;color:var(--mute);margin-top:8px}
.gal-rd{font-size:15px;color:var(--dim);margin-top:12px;max-width:70ch}
.gal-ra{display:flex;flex-wrap:wrap;gap:10px;margin-top:20px}
.gal-btn{font-family:var(--sans);font-size:13px;color:var(--ink);background:transparent;border:1px solid var(--line-2);padding:9px 14px;cursor:pointer;text-decoration:none;transition:border-color .2s,color .2s}
.gal-btn:hover{color:var(--accent);border-color:var(--accent)}
.gal-btn.on{background:var(--accent);color:var(--bg);border-color:var(--accent)}
.gal-run{border-top:1px solid var(--line);background:#0f0d0a}
.gal-run iframe{display:block;width:100%;height:min(78vh,720px);border:0;background:#000}
.gal-run video{display:block;width:100%;height:auto;max-height:78vh;background:#000}
.gal-runhint{font-size:12px;color:var(--mute);padding:10px 14px;border-top:1px solid var(--line)}
.gal-promptbox{border:1px solid var(--line);background:#1b1812}
.gal-promptbar{display:flex;justify-content:flex-end;padding:8px 10px;border-bottom:1px solid var(--line);background:#17140f}
.gal-copy{font-family:var(--mono);font-size:10.5px;letter-spacing:.1em;text-transform:uppercase;color:var(--dim);background:transparent;border:1px solid var(--line-2);padding:5px 10px;cursor:pointer;transition:color .2s,border-color .2s}
.gal-copy:hover,.gal-copy:focus-visible{color:var(--accent);border-color:var(--accent);outline:1px solid var(--accent);outline-offset:2px}
.gal-copy.done{color:var(--accent);border-color:var(--accent)}
.gal-prompt{font-family:var(--mono);font-size:12.5px;line-height:1.72;color:#d6cdbd;background:transparent;border:0;margin:0;padding:22px;white-space:pre-wrap;word-break:break-word;max-height:640px;overflow:auto}
.gal-prompt::selection{background:rgba(216,167,60,.3)}

/* footer */
footer{border-top:1px solid var(--line);margin:88px 0 0;padding:22px 0 50px;display:flex;justify-content:space-between;gap:16px;flex-wrap:wrap}
.gal-f1,.gal-f2{font-size:12.5px;color:var(--mute)}
.gal-f2 a{color:var(--mute)}
.gal-f2 a:hover{color:var(--accent)}

/* reveal: transform only — content is always visible */
.anim .rev{transform:translateY(18px);transition:transform .75s var(--ease-out2) var(--rd,0ms)}
.anim .rev.in{transform:none}

@media(max-width:760px){
  .wrap{padding:0 20px}
  .gal-grid{grid-template-columns:repeat(2,minmax(0,1fr));gap:22px 14px}
  .gal-sec{margin-top:56px}
  .gal-run iframe{height:60vh}
  .gal-run video{max-height:60vh}
  .gal-rt{padding:20px}
  .gal-prompt{font-size:11.5px;padding:16px;max-height:none}
  .gal-dl{grid-template-columns:1fr}
  .gal-dl dt{padding:12px 0 0;border-bottom:0}
  .gal-dl dd{padding:6px 0 14px}
  footer{flex-direction:column;gap:10px}
  .gal-sec-m>summary{gap:12px}
}
@media(max-width:460px){.gal-grid{grid-template-columns:1fr}}
@media(prefers-reduced-motion:reduce){
  *,*::before,*::after{animation:none!important;transition:none!important}
  html{scroll-behavior:auto}
}
</style>"""


HEAD = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{desc}">
<meta name="author" content="Eamon McKiernan">
<meta name="theme-color" content="#15130F">
<meta property="og:title" content="{ogtitle}">
<meta property="og:description" content="{desc}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Eamon McKiernan">
<meta property="og:locale" content="en_GB">
<meta property="og:image" content="{ogimg}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{ogtitle}">
<meta name="twitter:description" content="{desc}">
<meta name="twitter:image" content="{ogimg}">
<link rel="icon" href="/favicon.ico" sizes="any">
<link rel="icon" href="/favicon-32x32.png" type="image/png" sizes="32x32">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
{style}
<script>if(!(window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches))document.documentElement.classList.add('anim');</script>
</head>
<body>
<div class="fx-bg" aria-hidden="true"></div>
<div class="progress" aria-hidden="true"><i id="progbar"></i></div>
<a class="skip" href="#main">Skip to content</a>
<main id="main">
<div class="wrap gal-wrap">
"""

RUN_JS = """<script>
document.querySelectorAll('[data-run]').forEach(function(btn){
  btn.addEventListener('click', function(){
    var art = btn.closest('.gal-res');
    var box = art.querySelector('.gal-run');
    var fr = box.querySelector('iframe');
    if (box.hidden) {
      fr.src = fr.getAttribute('data-src');
      box.hidden = false;
      btn.textContent = 'stop';
      btn.classList.add('on');
    } else {
      fr.src = 'about:blank';
      box.hidden = true;
      btn.textContent = 'run in this page';
      btn.classList.remove('on');
    }
  });
});
function galCopyFallback(text, done){
  var ta = document.createElement('textarea');
  ta.value = text;
  ta.setAttribute('readonly', '');
  ta.style.position = 'fixed'; ta.style.top = '-1000px'; ta.style.opacity = '0';
  document.body.appendChild(ta);
  ta.select();
  var ok = false;
  try { ok = document.execCommand('copy'); } catch (e) {}
  document.body.removeChild(ta);
  if (ok) done();
}
document.querySelectorAll('[data-copy]').forEach(function(btn){
  btn.addEventListener('click', function(){
    var box = btn.closest('.gal-promptbox');
    var pre = box ? box.querySelector('.gal-prompt') : null;
    if (!pre) return;
    var text = pre.textContent;
    var label = btn.textContent;
    function done(){
      btn.textContent = 'Copied';
      btn.classList.add('done');
      clearTimeout(btn._t);
      btn._t = setTimeout(function(){ btn.textContent = label; btn.classList.remove('done'); }, 1600);
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done, function(){ galCopyFallback(text, done); });
    } else {
      galCopyFallback(text, done);
    }
  });
});
</script>
"""

ANIM_JS = """<script>
(function(){
  var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var bar = document.getElementById('progbar');
  function fmt(n){ return n.toLocaleString('en-GB'); }
  function animateCount(el){
    var target = parseFloat(el.dataset.count);
    if (isNaN(target)) return;
    if (reduce) { el.textContent = fmt(target); return; }
    var dur = 1200, t0 = null;
    function tick(t){
      if (t0 === null) t0 = t;
      var p = Math.min(1, (t - t0) / dur);
      var e = 1 - Math.pow(1 - p, 4);
      el.textContent = fmt(Math.round(e * target));
      if (p < 1) requestAnimationFrame(tick); else el.textContent = fmt(target);
    }
    requestAnimationFrame(tick);
  }
  var nums = Array.prototype.slice.call(document.querySelectorAll('[data-count]'));
  var revs = Array.prototype.slice.call(document.querySelectorAll('.rev'));
  if (reduce || !('IntersectionObserver' in window)) {
    revs.forEach(function(el){ el.classList.add('in'); });
    nums.forEach(animateCount);
  } else {
    var io = new IntersectionObserver(function(es){
      es.forEach(function(e){ if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); } });
    }, { threshold: 0.08, rootMargin: '0px 0px -30px 0px' });
    revs.forEach(function(el){ io.observe(el); });
    var cio = new IntersectionObserver(function(es){
      es.forEach(function(e){ if (e.isIntersecting) { animateCount(e.target); cio.unobserve(e.target); } });
    }, { threshold: 0.5 });
    nums.forEach(function(n){ cio.observe(n); });
  }
  var ticking = false;
  var fx = document.querySelector('.fx-bg');
  var gh1 = document.querySelector('.gal-h1');
  function frame(){
    ticking = false;
    var doc = document.documentElement;
    var sy = window.pageYOffset;
    var max = doc.scrollHeight - window.innerHeight;
    if (bar) bar.style.transform = 'scaleX(' + (max > 0 ? Math.min(1, sy / max) : 0) + ')';
    if (!reduce) {
      if (fx) fx.style.backgroundPositionY = (-sy * 0.32).toFixed(1) + 'px';
      if (gh1) gh1.style.transform = 'translate3d(0,' + (-Math.min(sy, window.innerHeight) * 0.16).toFixed(1) + 'px,0)';
    }
  }
  window.addEventListener('scroll', function(){ if (!ticking) { ticking = true; requestAnimationFrame(frame); } }, { passive: true });
  window.addEventListener('resize', frame);
  frame();
})();
</script>"""



def serving_rows(b):
    sv = SERVING.get(b["slug"], {})
    kind = sv.get("kind", "")
    rows = []
    if sv.get("provider"):
        rows.append(("Provider", sv["provider"]))
    if sv.get("harness"):
        rows.append(("Harness", sv["harness"]))
    if sv.get("model"):
        rows.append(("Model", sv["model"]))
    if sv.get("endpoint") and kind == "local":
        rows.append(("Endpoint", sv["endpoint"]))
    if sv.get("config"):
        rows.append(("Serving config", sv["config"]))
    if sv.get("measured"):
        rows.append(("Measured", sv["measured"]))
    body = "".join(
        f'      <dt>{html.escape(k)}</dt><dd>{html.escape(v).replace(chr(10), "<br>")}</dd>\n'
        for k, v in rows)
    note = ""
    if sv.get("note"):
        note += f'<p class="gal-sec-s">{html.escape(sv["note"])}</p>'
    return note + '<dl class="gal-dl">\n' + body + '    </dl>'


def build_page(b):
    kb, mt = meta(b)
    prompt = prompt_for(b["prompt"])
    demo = "../../demos/model-testing/" + (b["rel"] if b["rel"].lower().endswith(".mp4") else b["rel"].rsplit(".", 1)[0])
    src = REPO + "/" + b["rel"].replace(" ", "%20")
    if prompt is None:
        prompt = "No prompt text was recorded for this build."
        prompt_meta = "Prompt not captured for this build"
    elif b["session"] == "unrecorded":
        prompt_meta = "Session not captured; the prompt below is the brief this build answered"
    elif b["session"]:
        prompt_meta = (f"Prompt captured from {b['harness']} session "
                       f"<code>{b['session']}</code>"
                       + (f", {b['followups']} follow-up{'s' if b['followups'] != 1 else ''}"
                          if b["followups"] else ", one shot, no follow-ups"))
    else:
        prompt_meta = "Prompt from the one-shot demo bench pack (v3.4)"
    note = f'<p class="gal-meta">{html.escape(b["note"])}</p>' if b.get("note") else ""
    thumb = ROOT / "demos" / "thumbs" / "model-testing" / f"{b['slug']}.jpg"
    is_video = b["rel"].lower().endswith(".mp4")
    size = f"{kb / 1024:.1f} MB" if is_video else f"{kb} KB"
    kindtxt = "final render" if is_video else "preview"
    alttxt = "final render" if is_video else "running"
    hero = ""
    if thumb.exists() and thumb.stat().st_size > 15000:
        hero = (f'<figure class="gal-hero rev"><img src="../../demos/thumbs/model-testing/{b["slug"]}.jpg{thumb_ver(b)}" '
                f'alt="{html.escape(b["title"])} — {html.escape(b["model"])}, {alttxt}" width="1280" height="800">'
                f'<figcaption>{html.escape(b["model"])} &middot; {html.escape(mt)} &middot; {kindtxt}</figcaption></figure>')
    ogimg = PUBLIC + "/og/gallery.jpg"
    if thumb.exists() and thumb.stat().st_size > 15000:
        ogimg = f'{PUBLIC}/demos/thumbs/model-testing/{b["slug"]}.jpg{thumb_ver(b)}'
    if is_video:
        poster = ""
        if thumb.exists():
            poster = f' poster="../../demos/thumbs/model-testing/{b["slug"]}.jpg{thumb_ver(b)}"'
        art = f"""<article class="gal-res">
      <div class="gal-rt">
        <div class="gal-rb">
          <div class="gal-rt-t">{html.escape(b['title'])}</div>
          <div class="gal-rm">{html.escape(b['model'])} &middot; {size} &middot; {mt}</div>
          <div class="gal-rd">{html.escape(b['blurb'])}</div>
          <div class="gal-ra">
            <a class="gal-btn go" href="{demo}" target="_blank" rel="noopener">open the film &#8599;</a>
            <a class="gal-btn" href="{src}" target="_blank" rel="noopener">source &#8599;</a>
          </div>
        </div>
      </div>
      <div class="gal-run">
        <video controls playsinline preload="metadata"{poster} width="1920" height="1080">
          <source src="{demo}" type="video/mp4">
          Your browser cannot play this MP4 — <a href="{demo}">download it</a>.
        </video>
      </div>
    </article>"""
        artnote = "The final render, unedited. 1920 &times; 1080, 24 fps, H.264."
    else:
        art = f"""<article class="gal-res">
      <div class="gal-rt">
        <div class="gal-rb">
          <div class="gal-rt-t">{html.escape(b['title'])}</div>
          <div class="gal-rm">{html.escape(b['model'])} &middot; {size} &middot; {mt}</div>
          <div class="gal-rd">{html.escape(b['blurb'])}</div>
          <div class="gal-ra">
            <button class="gal-btn" type="button" data-run>run in this page</button>
            <a class="gal-btn go" href="{demo}" target="_blank" rel="noopener">open in new tab &#8599;</a>
            <a class="gal-btn" href="{src}" target="_blank" rel="noopener">source &#8599;</a>
          </div>
        </div>
      </div>
      <div class="gal-run" hidden>
        <iframe src="about:blank" data-src="{demo}" title="{html.escape(b['title'])} — live demo" sandbox="allow-scripts allow-same-origin allow-pointer-lock" allowfullscreen></iframe>
        <div class="gal-runhint">Runs sandboxed in this page — click inside to interact.</div>
      </div>
    </article>"""
        artnote = "One-shot output, unedited. Run it here or open it full size."
    return HEAD.format(
        title=f"{html.escape(b['title'])} &middot; {html.escape(b['model'])} &middot; Model testing gallery — Eamon McKiernan",
        desc=html.escape(f"{b['title']} — {b['model']}. The one-shot prompt, verbatim, and the build it produced."),
        ogtitle=html.escape(f"{b['title']} — {b['model']}"),
        ogimg=ogimg,
        style=STYLE) + f"""
  <div class="gal-top">
    <a class="gal-back" href="../../gallery">&#8592;&nbsp;model testing gallery</a>
  </div>

  <h1 class="gal-h1">{html.escape(b['title'])}</h1>
  <p class="gal-lede">{html.escape(b['blurb'])}</p>
  <p class="gal-meta">{html.escape(b['model'])}{(' &middot; ' + html.escape(b['harness'])) if b.get('harness') else ''}{(' &middot; ' + html.escape(b['variant'])) if b['variant'] else ''} &middot; {size} &middot; {mt}</p>
  {stats_block(b)}
  {note}
  {hero}

  <section class="gal-sec rev">
    <h2 class="gal-sec-t">The build</h2>
    <div class="gal-sec-s">{artnote}</div>
    {art}
  </section>

  <section class="gal-sec rev">
    <h2 class="gal-sec-t">How it was served</h2>
    {serving_rows(b)}
  </section>

  <section class="gal-sec rev">
    <h2 class="gal-sec-t">The prompt</h2>
    <div class="gal-sec-s">{prompt_meta}.</div>
    <div class="gal-promptbox">
      <div class="gal-promptbar"><button class="gal-copy" type="button" data-copy>Copy prompt</button></div>
      <pre class="gal-prompt">{html.escape(prompt)}</pre>
    </div>
  </section>

  <footer>
    <div class="gal-f1">&copy; 2027 Eamon McKiernan &mdash; <a href="../../gallery">model testing gallery</a></div>
    <div class="gal-f2">Sources and prompts: <a href="https://github.com/EamonMcKiernan05/Local-LLM-Testing" target="_blank" rel="noopener">github.com/EamonMcKiernan05/Local-LLM-Testing</a>. No tracking.</div>
  </footer>

</div>
{RUN_JS}{ANIM_JS}</main>
</body>
</html>
"""


def buildtime(b):
    m = b.get("build_min")
    if not m:
        return ""
    label = f"{m // 60}h {m % 60:02d}m" if m >= 60 else f"{m} min"
    return f'<div class="gal-time">built in {label}</div>'


def stat_label(m):
    if m is None:
        return "—"
    if m == 0:
        return "under a minute"      # a one-question first turn is real work, not a zero
    return f"{m // 60} h {m % 60:02d} m" if m >= 60 else f"{m} min"


def stats_block(b):
    s = STATS.get(b["slug"])
    if not s:
        return ""
    val = lambda x: "not recorded" if x is None else x
    cells = [
        ("goal sent", val(s.get("start"))),
        ("build finished", val(s.get("finish"))),
        ("time working", "not recorded" if s.get("minutes") is None else stat_label(s["minutes"])),
    ]
    if s.get("first_pass") is not None and s["first_pass"] != s["minutes"]:
        cells.append(("first pass", stat_label(s["first_pass"])))
    cells.append(("follow-ups", val(s.get("followups"))))
    cells.append(("model steps", val(s.get("steps"))))
    cells.append(("tool calls", val(s.get("tools"))))
    rows = "".join(f'<div class="gal-stat"><span class="gal-stat-k">{k}</span>'
                   f'<span class="gal-stat-v">{v}</span></div>' for k, v in cells)
    return f'<div class="gal-stats rev">{rows}</div>'


def card_html(b):
    sv = SERVING.get(b["slug"], {})
    kind = sv.get("kind", "")
    tag = {"local": f"{html.escape(sv.get('provider',''))} · .5",
           "cloud": html.escape(sv.get('provider',''))}.get(kind, "provider unrecorded")
    thumb = ROOT / "demos" / "thumbs" / "model-testing" / f"{b['slug']}.jpg"
    img = (f'<span class="gal-thumbwrap"><img src="demos/thumbs/model-testing/{b["slug"]}.jpg{thumb_ver(b)}" '
           f'alt="{html.escape(b["title"])} — {html.escape(b["model"])}" loading="lazy"></span>'
           if thumb.exists() and thumb.stat().st_size > 15000 else
           '<span class="gal-thumbwrap empty" aria-hidden="true"></span>')
    return f"""      <a class="gal-card" href="gallery/model-testing/{b['slug']}">
        {img}
        <div class="gal-body">
          <div class="gal-t">{html.escape(b['title'])}</div>
          <div class="gal-m">{html.escape(b['model'])}</div>
          <div class="gal-chip {kind or 'unknown'}">{tag}</div>
          {buildtime(b)}
          <div class="gal-go">prompt + build &#8594;</div>
        </div>
      </a>"""


def grid(items):
    return '<div class="gal-grid">\n' + "\n".join(card_html(b) for b in items) + '\n    </div>'


# harness block order inside a model that ran under several harnesses (owner, 17 Dec 2026)
HARNESS_ORDER = ['DeepSeek Harness', 'MiniMax Code', 'Kimi Code', 'Qoder', 'Qwen Code']


def harness_block(name, items):
    return f"""    <details class="gal-h" open>
      <summary><span class="gal-h-t">{html.escape(name)}</span><span class="gal-h-c">{len(items)} build{'s' if len(items) != 1 else ''}</span></summary>
      {grid(items)}
    </details>"""


def _build_date(b):
    try:
        return datetime.datetime.strptime(b.get("date", ""), "%d %b %Y")
    except Exception:
        return datetime.datetime(1970, 1, 1)


def is_pagoda(b):
    """The pagoda brief leads its model. sky-temple is the same brief under its old name."""
    hay = " ".join([b.get("prompt") or "", b.get("title") or "", b["slug"]]).lower()
    return "pagoda" in hay or "sky temple" in hay or "sky-temple" in hay


def build_order(items):
    """Owner rule (30 Nov 2026): the pagoda briefs lead each model, then newest first.

    Model order is untouched — this only reorders inside one model's section.
    """
    # dates are day-precision, so within a day the later record is the newer build
    return sorted(items, key=lambda b: (0 if is_pagoda(b) else 1, -_build_date(b).timestamp(),
                                        -next(i for i, x in enumerate(BUILDS) if x["slug"] == b["slug"])))


def index_page():
    by_group = {}
    for b in BUILDS:
        by_group.setdefault(b["group"], []).append(b)
    # Owner rule (19 Dec 2026): sections run newest model first — the section holding the latest
    # build leads. Every run re-sorts, so a GLM-5.4 build made tonight moves GLM-5.4 to the top.
    # Day-precision dates tie-break on record order; equal keys fall back to GROUP_ORDER.
    newest = {}
    for i, b in enumerate(BUILDS):
        k = (_build_date(b).timestamp(), i)
        if k > newest.get(b["group"], (-1, -1)):
            newest[b["group"]] = k
    rank = {g: i for i, g in enumerate(GROUP_ORDER)}
    section_order = sorted([g for g in by_group if by_group[g]],
                           key=lambda g: (-newest[g][0], -newest[g][1], rank.get(g, 10 ** 6)))
    sections = []
    n = 0
    for g in section_order:
        items = build_order(by_group[g])
        if not items:
            continue
        n += 1
        # a model that ran under two harnesses gets a block per harness (Qwen 4 Preview: DeepSeek
        # Harness, then Qwen Code) — owner asked for that layout back on 30 Nov 2026
        labels = {b.get("harness", "") for b in items} - {""}
        # two or more harnesses → a block each; a single harness still gets a block when it is
        # not the default DeepSeek Harness (Astra 6.3 ran only in MiniMax Code)
        split = len(labels) >= 2 or (len(labels) == 1 and "DeepSeek Harness" not in labels)
        if split:
            first = {}
            for i, b in enumerate(BUILDS):
                h = b.get("harness", "")
                if h and h not in first:
                    first[h] = i
            order = sorted([h for h in labels if h], key=lambda h: (HARNESS_ORDER.index(h) if h in HARNESS_ORDER else len(HARNESS_ORDER), first.get(h, 10 ** 6)))
            body = "\n".join(harness_block(h, [b for b in items if b["harness"] == h]) for h in order)
        else:
            body = "    " + grid(items)
        sections.append(f"""  <details class="gal-sec-m rev">
    <summary><span class="gal-sec-t">{html.escape(GROUP_LABEL.get(g, g))}</span><span class="gal-sec-c">{len(items)} build{'s' if len(items) != 1 else ''}</span></summary>
{body}
  </details>""")
    total = len(BUILDS)
    return HEAD.format(
        title="Model testing gallery — Eamon McKiernan",
        desc="One-shot browser demos written by AI models — local and cloud — organised by model, with the harness and serving config behind each build.",
        ogtitle="Model testing gallery — one-shot demos, grouped by model",
        ogimg=PUBLIC + "/og/gallery.jpg",
        style=STYLE) + f"""
  <div class="gal-top">
    <a class="gal-back" href="/">Eamon McKiernan</a>
    <span class="gal-top-r">one prompt &middot; one build</span>
  </div>

  <h1 class="gal-h1">Model testing gallery</h1>
  <p class="gal-lede">{total} browser demos written by AI models, grouped by the model that wrote them. Most are one prompt and one self-contained HTML file; a few ran as a short session with follow-ups. Published as they came out — defects and all. Every build records the harness it ran under and what served it: my own V100s, or a cloud plan.</p>


{chr(10).join(sections)}

  <footer>
    <div class="gal-f1">&copy; 2027 Eamon McKiernan &mdash; <a href="/">back to the portfolio</a></div>
    <div class="gal-f2">Prompts and sources: <a href="https://github.com/EamonMcKiernan05/Local-LLM-Testing" target="_blank" rel="noopener">github.com/EamonMcKiernan05/Local-LLM-Testing</a>. No tracking.</div>
  </footer>

</div>
{ANIM_JS}
</main>
</body>
</html>
"""


def main():
    missing = [b["rel"] for b in BUILDS if not (DEMOS / b["rel"]).exists()]
    if missing:
        raise SystemExit("missing demo files: " + ", ".join(missing))
    OUT.mkdir(parents=True, exist_ok=True)
    for b in BUILDS:
        (OUT / f"{b['slug']}.html").write_text(build_page(b), encoding="utf-8")
    (ROOT / "gallery.html").write_text(index_page(), encoding="utf-8")
    print(f"wrote gallery.html + {len(BUILDS)} build pages into {OUT}")


if __name__ == "__main__":
    main()

