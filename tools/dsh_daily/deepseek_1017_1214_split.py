"""Split the DeepSeek V4.1 Flash section into two models (owner, 14 Dec 2026):

  DeepSeek V4.1 Flash       -> DeepSeek V4.1 Flash 1017   (everything published so far)
  new builds from today     -> DeepSeek V4.1 Flash 1214   (a newer model version)

Labels and group names change; slugs and URLs do not. The 1214 groups are pre-placed in
GROUP_ORDER so the first 04:00 ingest lands them under their predecessor instead of at the end.
"""
import pathlib
import re

REPO = pathlib.Path("/home/eamon/portfolio-website")
GEN = REPO / "tools/build_model_gallery.py"
ING = REPO / "tools/dsh_daily/ingest.py"
MMC = REPO / "tools/dsh_daily/mmc.py"
MIRROR_README = pathlib.Path.home() / "Local-LLM-Testing/Model Testing Gallery/README.md"

OLD, NEW = "DeepSeek V4.1 Flash", "DeepSeek V4.1 Flash 1017"

t = GEN.read_text()
n1 = t.count(f"model='{OLD}', group='{OLD}'")
t = t.replace(f"model='{OLD}', group='{OLD}'", f"model='{NEW}', group='{NEW}'")
n2 = t.count(f"model='{OLD} — MiniMax Code', group='{OLD} — MiniMax Code'")
t = t.replace(f"model='{OLD} — MiniMax Code', group='{OLD} — MiniMax Code'",
              f"model='{NEW} — MiniMax Code', group='{NEW} — MiniMax Code'")
# GROUP_ORDER
t = t.replace(f"GROUP_ORDER = ['{OLD}', '{OLD} — MiniMax Code',",
              f"GROUP_ORDER = ['{NEW}', '{NEW} — MiniMax Code', "
              f"'DeepSeek V4.1 Flash 1214', 'DeepSeek V4.1 Flash 1214 — MiniMax Code',")
GEN.write_text(t)
print(f"records renamed: {n1} dsh + {n2} MiniMax Code")

i = ING.read_text()
old_alias = '    "Minimax M4": "MiniMax M4","DeepSeek-V4.1-Flash-1017": "DeepSeek V4.1 Flash"}'
new_alias = ('    "Minimax M4": "MiniMax M4",\n'
             '    "DeepSeek-V4.1-Flash-1017": "DeepSeek V4.1 Flash 1017",\n'
             '    "DeepSeek V4.1 Flash 1017": "DeepSeek V4.1 Flash 1017",\n'
             '    "DeepSeek-V4.1-Flash-1214": "DeepSeek V4.1 Flash 1214",\n'
             '    "DeepSeek V4.1 Flash 1214": "DeepSeek V4.1 Flash 1214",\n'
             '}')
assert old_alias in i
i = i.replace(old_alias, new_alias)
ING.write_text(i)
print("ingest MODEL_ALIASES updated")

m = MMC.read_text()
m = m.replace('    "DeepSeek V4.1 Flash 1017": "DeepSeek V4.1 Flash",',
              '    "DeepSeek V4.1 Flash 1017": "DeepSeek V4.1 Flash 1017",\n'
              '    "DeepSeek V4.1 Flash 1214": "DeepSeek V4.1 Flash 1214",')
m = m.replace('    "DeepSeek V4.1 Flash 1017": "deepseek",',
              '    "DeepSeek V4.1 Flash 1017": "deepseek",\n'
              '    "DeepSeek V4.1 Flash 1214": "deepseek",')
MMC.write_text(m)
print("mmc MODEL_MAP / MODEL_HINT updated")

r = MIRROR_README.read_text()
r = r.replace(f"| {OLD} — DeepSeek Harness |", f"| {NEW} — DeepSeek Harness |")
r = r.replace(f"| {OLD} — MiniMax Code |", f"| {NEW} — MiniMax Code |")
MIRROR_README.write_text(r)
print("mirror README rows:", [l for l in r.splitlines() if "DeepSeek" in l][:3])

for p in (GEN, ING, MMC):
    compile(p.read_text(), str(p), "exec")
print("all three compile")
