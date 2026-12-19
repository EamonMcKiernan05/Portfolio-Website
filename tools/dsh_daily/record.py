"""Record 60 s 1080p clips on the Windows box, driven from here over a CDP tunnel.

Rendering happens on the Windows GPU (Edge, ANGLE/D3D11); frames stream back over
the tunnel as JPEG and are muxed here. The finished mp4 is copied to the Windows
desktop under "Model Testing Videos/<Workspace>/".
"""
from __future__ import annotations

import asyncio
import base64
import io
import json
import os
import pathlib
import re
import shutil
import socket
import subprocess
import time
import urllib.parse
import urllib.request

import websockets
from PIL import Image, ImageChops, ImageStat

from . import win

FFMPEG = "/home/eamon/.hermes/tools/ffmpeg-9.0.1-linux-x64/bin/ffmpeg"
FFPROBE = "/home/eamon/.hermes/tools/ffmpeg-9.0.1-linux-x64/bin/ffprobe"
SCRATCH = pathlib.Path.home() / ".hermes/profiles/dev/cache/scratch/dsh_daily"
THUMBS = pathlib.Path.home() / "portfolio-website/demos/thumbs/model-testing"
LOCAL_VIDEOS = pathlib.Path.home() / "video-demos/dsh-daily"
DESKTOP_SUBDIR = "Desktop/Model Testing Videos"
DURATION = float(os.environ.get("DSH_DURATION", "60.0"))

LOADER = """(()=>{const l=document.querySelector('#loader,#loading,.loader,.loading,.preloader');
if(!l)return 'gone';const s=getComputedStyle(l);return s.display+'|'+s.opacity})()"""
RAF = """new Promise(r=>{let c=0,t0=performance.now();function f(){c++;
if(performance.now()-t0<1000) requestAnimationFrame(f); else r(c)} requestAnimationFrame(f)})"""
_PICK = """const SEL=['cinematicBtn','btnCinematic','cinematicbtn','cinematic','btn-cinematic','btn-cine','toggleCinematic','cin'];
  let b=null; for(const id of SEL){ b=document.getElementById(id); if(b) break; }
  const boxes=[...document.querySelectorAll('input[type=checkbox]')];
  const box=boxes.find(e=>/cine/i.test((e.id||'')+' '+(e.name||'')+' '+(e.title||'')))
    || boxes.find(e=>{const l=e.closest('label')||(e.id?document.querySelector('label[for="'+e.id+'"]'):null);
        return !!l && /cinematic/i.test(l.textContent||'');}) || null;
  if(!b && !box){
    // builds render their own UI: match any short, clickable label that says cinematic
    const txt=e=>(e.textContent||'').replace(/\\s+/g,' ').trim();
    const all=[...document.querySelectorAll('button,[role=switch],[role=button],input[type=button],.btn,.ctl,label,a,div,span')]
      .filter(e=>/cinematic/i.test(txt(e)) && txt(e).length<=40);
    all.sort((x,y)=>txt(x).length-txt(y).length);
    b=all[0]||null;
  }
  // the label (or an inner span) is often nested inside the switch that owns the state, so climb
  // until we hit the element carrying aria-checked/aria-pressed. Without this the state reads empty,
  // the recorder clicks, and a switch that ships ON gets switched OFF.
  if(b){
    let e=b;
    for(let i=0;i<4 && e;i++,e=e.parentElement){
      if(e.getAttribute && (e.hasAttribute('aria-checked')||e.hasAttribute('aria-pressed'))){ b=e; break; }
    }
  }"""
FIND = """(()=>{""" + _PICK + """
  if(!b && !box) return 'none';
  const el = box || b;
  const ap=el.getAttribute&&el.getAttribute('aria-pressed'), ac=el.getAttribute&&el.getAttribute('aria-checked');
  const parts=String(el.className||'').split(' ');
  const onCls = parts.indexOf('on')>=0 || parts.indexOf('active')>=0;
  let js=null; try{ const g=window.HAY_CAMERA||window.CAMERA||window.camera;
    if(g && typeof g.cinematic!=='undefined') js=g.cinematic; }catch(e){}
  let ui=null; try{ if(typeof UI!=='undefined' && typeof UI.cinematic!=='undefined') ui=UI.cinematic; }catch(e){}
  let on = box ? box.checked===true : (ap==='true' || ac==='true' || onCls || js===true || ui===true);
  let how = box ? 'checkbox' : 'control';
  // many builds open straight into cinematic mode and only paint the button state on interaction,
  // so an unadorned button is not proof that cinematic is off — read the page's own status line too
  if(!on){
    const status=[...document.querySelectorAll('#mode,#status,#modeEl,[id*=mode],[class*=status]')];
    if(status.some(e=>/cinematic/i.test(e.textContent||''))){ on=true; how='status'; }
  }
  const known = how==='checkbox' || ap!==null || ac!==null || onCls || js!==null || ui!==null || how==='status';
  return JSON.stringify({found:true,on:on,known:known,how:how,id:el.id||'',ap:ap,ac:ac,
                         cls:el.className||''})})()"""
TOGGLE = """(()=>{""" + _PICK + """
  if(box){ box.click(); return 'clicked-checkbox'; }
  if(!b) return 'none'; b.click(); return 'clicked'})()"""

# Stills must not show the build's own chrome. 4 Dec 2026: the nightly run published 11 cards with
# the title block, a "Local Light" pill and the orbit bar burned into the thumbnail, because this
# path only clicked the cinematic toggle. Click a Hide control when one exists, otherwise drop
# overlays by their wording, then any thin bar pinned to the top or bottom edge — never a fixed
# element that is or contains the canvas, or the shot comes out blank.
UI_TEXT = r"(cinematic|manual|pause|restart view|drag to look|drag to orbit|wheel for lens|wheel / pinch|master loop|now crossing|continuous take|reset|hide ui|takes|auto orbit|snap 90)"
HIDE = """(() => {
  const wanted = new RegExp(""" + json.dumps(UI_TEXT) + """, 'i');
  let clicked = 0;
  for (const el of document.querySelectorAll('button,[role=button]')) {
    const t = (el.textContent || '').trim();
    if (/^(hide|hide ui|toggle ui)$/i.test(t) && el.offsetParent !== null) { el.click(); clicked++; break; }
  }
  const hidden = [];
  for (const el of document.querySelectorAll('body *')) {
    if (el.tagName === 'CANVAS' || el.querySelector('canvas')) continue;
    // a cluster that owns buttons (the Great Wall's #cam) also drives the canvas resize: hiding it
    // collapses the scene to a blank frame, so leave interactive groups alone entirely
    if (el.querySelector('button,[role=button],input,select')) continue;
    const own = (el.textContent || '').trim();
    if (!own || own.length > 140 || !wanted.test(own)) continue;
    // hide the label itself, never an ancestor: the Great Wall build's camera cluster (#cam) is a
    // 36 px strip that also drives the canvas resize, so hiding it collapsed the scene to a 13 KB
    // blank. A bar's own box is still hidden by the band rule below.
    const r0 = el.getBoundingClientRect();
    if (r0.height === 0 || r0.height > 160 || r0.width > window.innerWidth * 0.98) continue;
    el.style.display = 'none'; hidden.push(own.slice(0, 30));
  }
  // anything sitting in the top or bottom band is chrome — title blocks and mode pills are
  // position:static often enough that testing the computed position missed them
  for (const el of document.querySelectorAll('body *')) {
    if (el.tagName === 'CANVAS' || el.querySelector('canvas') || el.style.display === 'none') continue;
    if (el.querySelector('button,[role=button],input,select')) continue;
    const r = el.getBoundingClientRect();
    if (r.height === 0 || r.height > 130 || r.width < 60) continue;
    if (r.width > window.innerWidth * 0.98 && r.height > window.innerHeight * 0.98) continue;
    if (r.bottom < 130 || r.top > window.innerHeight - 130) {
      el.style.display = 'none'; hidden.push('band@' + Math.round(r.top) + 'x' + Math.round(r.width));
    }
  }
  return JSON.stringify({clicked, hidden: hidden.slice(0, 8)});
})()"""



def log(msg: str) -> None:
    print(f"[rec {time.strftime('%H:%M:%S')}] {msg}", flush=True)


def local_ip() -> str:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("192.168.1.1", 9))
        return s.getsockname()[0]
    finally:
        s.close()


def _diff(a: bytes, b: bytes) -> float:
    ia = Image.open(io.BytesIO(a)).convert("L")
    ib = Image.open(io.BytesIO(b)).convert("L")
    return ImageStat.Stat(ImageChops.difference(ia, ib)).mean[0]


async def _record_one(call, js, slug: str, url: str, out_mp4: pathlib.Path, state: dict, frames: list) -> dict:
    await call("Page.navigate", url=url)
    t0 = time.time()
    while time.time() - t0 < 180:
        st = await js(LOADER)
        if st == "gone" or (isinstance(st, str) and st.split("|")[1:2] == ["0"]):
            break
        await asyncio.sleep(2)
    rate = 0
    for _ in range(20):
        rate = await js(RAF) or 0
        if rate >= 20:
            break
        await asyncio.sleep(3)
    log(f"{slug}: warm rAF {rate}/s")

    # UI is often built a moment after the scene starts, so give it a few seconds
    cstate = "none"
    for _ in range(8):
        cstate = await js(FIND) or "none"
        if cstate != "none":
            break
        await asyncio.sleep(1.5)
    log(f"{slug}: cinematic {cstate}")
    clicked = False

    def _state(raw: str) -> dict:
        try:
            return json.loads(raw)
        except Exception:
            return {}

    st = _state(cstate)
    if st.get("found") and st.get("known") and not st.get("on"):
        await js(TOGGLE)
        clicked = True
        await asyncio.sleep(1.5)
        cstate = await js(FIND) or "none"
        st = _state(cstate)
    if st.get("found") and st.get("known") and not st.get("on"):
        for key in ("c", "C"):
            await call("Input.dispatchKeyEvent", type="keyDown", key=key, text=key)
            await call("Input.dispatchKeyEvent", type="keyUp", key=key)
            await asyncio.sleep(1)
            cstate = await js(FIND) or "none"
            if _state(cstate).get("on"):
                break
    cinematic = bool(_state(cstate).get("on"))
    if cstate == "none":
        log(f"{slug}: no cinematic control — recording as the build opens")
    elif not cinematic:
        log(f"{slug}: WARNING cinematic not confirmed ON ({cstate})")

    await asyncio.sleep(2)
    a = base64.b64decode((await call("Page.captureScreenshot", format="jpeg", quality=80))["data"])
    await asyncio.sleep(4)
    b = base64.b64decode((await call("Page.captureScreenshot", format="jpeg", quality=80))["data"])
    pre_motion = _diff(a, b)

    frames.clear()
    state["recording"] = True
    await call("Page.startScreencast", format="jpeg", quality=88, maxWidth=1920, maxHeight=1080, everyNthFrame=1)
    started = time.time()
    await asyncio.sleep(5)
    if len(frames) < 15:
        # a near-static scene produces no compositor damage, so the screencast goes silent:
        # poll screenshots instead so the clip still has a real frame rate
        log(f"{slug}: screencast idle ({len(frames)} frames in 5s) — polling screenshots")
        await call("Page.stopScreencast")
        state["recording"] = False
        frames.clear()
        started = time.time()
        interval = 1 / 12
        while time.time() - started < DURATION:
            tick = time.time()
            shot = await call("Page.captureScreenshot", format="jpeg", quality=88)
            frames.append(base64.b64decode(shot["data"]))
            await asyncio.sleep(max(0.0, interval - (time.time() - tick)))
    else:
        while time.time() - started < DURATION:
            await asyncio.sleep(0.5)
        await call("Page.stopScreencast")
        state["recording"] = False
    elapsed = time.time() - started
    log(f"{slug}: captured {len(frames)} frames in {elapsed:.1f}s = {len(frames)/elapsed:.1f} fps"
        f" (muxed at 30 fps)")
    if not frames:
        raise RuntimeError("no frames captured")

    tmp = SCRATCH / "frames" / slug
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True, exist_ok=True)
    best = (0, None)
    for k, data in enumerate(frames):
        (tmp / f"f{k:05d}.jpg").write_bytes(data)
        if k % 30 == 0:
            lu = ImageStat.Stat(Image.open(io.BytesIO(data)).convert("L")).mean[0]
            if 20 <= lu <= 240 and lu > best[0]:
                best = (lu, data)
    fps = max(1.0, len(frames) / elapsed)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-framerate", f"{fps:.4f}",
                    "-i", str(tmp / "f%05d.jpg"), "-r", "30", "-c:v", "libx264",
                    "-preset", "medium", "-crf", "22", "-pix_fmt", "yuv420p",
                    "-movflags", "+faststart", str(out_mp4)], check=True)
    shutil.rmtree(tmp, ignore_errors=True)

    if best[1]:
        THUMBS.mkdir(parents=True, exist_ok=True)
        Image.open(io.BytesIO(best[1])).convert("RGB").save(THUMBS / f"{slug}.jpg", quality=88)

    probe = json.loads(subprocess.run([FFPROBE, "-v", "error", "-show_entries",
        "stream=width,height,codec_name,duration,r_frame_rate:format=size", "-of", "json", str(out_mp4)],
        capture_output=True, text=True).stdout)
    st = probe["streams"][0]
    size = int(probe["format"]["size"])
    dur = float(st["duration"])
    num, _, den = (st.get("r_frame_rate") or "30/1").partition("/")
    out_fps = round(float(num) / float(den or 1), 1)
    log(f"{slug}: {st['width']}x{st['height']} {st['codec_name']} {dur:.1f}s {size/1e6:.1f} MB"
        f" (captured {len(frames)/elapsed:.1f} fps, file {out_fps} fps)")
    problems = []
    if not DURATION - 3 <= dur <= DURATION + 3:
        problems.append(f"duration {dur:.1f}s")
    if (st["width"], st["height"]) != (1920, 1080):
        problems.append(f"{st['width']}x{st['height']}")
    if st["codec_name"] != "h264":
        problems.append(st["codec_name"])

    # motion measured from the encoded file, not from the live page
    # a take that came out short (throttled tab, aborted mux) must still report, not crash:
    # sample inside the clip's real length instead of assuming 60 s
    samples = {}
    for t in (2, round(DURATION / 2), round(DURATION) - 2):
        at = min(float(t), max(1.0, dur - 1.0))
        p = SCRATCH / f"{slug}-t{t}.jpg"
        subprocess.run([FFMPEG, "-loglevel", "error", "-y", "-ss", f"{at:.2f}", "-i", str(out_mp4),
                        "-frames:v", "1", str(p)], check=True)
        samples[t] = p.read_bytes()
        p.unlink()
    motion = round(_diff(samples[2], samples[round(DURATION) - 2]), 1)

    return dict(slug=slug, clip=str(out_mp4), bytes=size, seconds=round(dur, 1),
                capture_fps=round(fps, 1), frames=len(frames),
                fps=out_fps, cinematic=cinematic,
                cinematic_clicked=clicked, pre_motion=round(pre_motion, 1),
                motion=motion, problems=problems, thumb=best[1] is not None)


def _weak(res: dict) -> bool:
    """A take that shows no movement or almost no pixels is not worth publishing."""
    if res.get("error") or res.get("problems") and "duration" in " ".join(res["problems"]):
        return True
    return (res.get("motion") or 0) < 5.0 or (res.get("bytes") or 0) < 2_000_000


async def _run(pairs, port: int, base: str, outdir: pathlib.Path) -> list[dict]:
    pages = json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/json"))
    ws_url = next(p["webSocketDebuggerUrl"] for p in pages if p["type"] == "page")
    results = []
    async with websockets.connect(ws_url, max_size=1 << 28) as ws:
        seq = [0]
        pending: dict[int, asyncio.Future] = {}
        frames: list = []
        state = {"recording": False}

        async def reader():
            async for raw in ws:
                msg = json.loads(raw)
                if "id" in msg:
                    fut = pending.pop(msg["id"], None)
                    if fut and not fut.done():
                        fut.set_result(msg.get("result", {}))
                elif msg.get("method") == "Page.screencastFrame":
                    p = msg["params"]
                    if state["recording"]:
                        frames.append(base64.b64decode(p["data"]))
                    seq[0] += 1
                    # fire-and-forget ack; awaiting it here deadlocks this reader
                    await ws.send(json.dumps({"id": seq[0], "method": "Page.screencastFrameAck",
                                              "params": {"sessionId": p["sessionId"]}}))

        async def call(method, **p):
            seq[0] += 1
            mid = seq[0]
            fut = asyncio.get_event_loop().create_future()
            pending[mid] = fut
            await ws.send(json.dumps({"id": mid, "method": method, "params": p}))
            # never hang a nightly run on a wedged renderer: no answer in 45 s is a dead GPU process
            try:
                return await asyncio.wait_for(fut, 45)
            except asyncio.TimeoutError:
                pending.pop(mid, None)
                raise RuntimeError(f"{method} timed out after 45 s")

        async def js(expr):
            r = await call("Runtime.evaluate", expression=expr, returnByValue=True, awaitPromise=True)
            return r.get("result", {}).get("value")

        task = asyncio.create_task(reader())
        await call("Page.enable")
        await call("Emulation.setDeviceMetricsOverride", width=1920, height=1080,
                   deviceScaleFactor=1, mobile=False)
        for slug, rel in pairs:
            url = base + urllib.parse.quote(rel)
            try:
                res = await _record_one(call, js, slug, url, outdir / f"{slug}.mp4", state, frames)
                if _weak(res):
                    # a take can come out static (scene still warming, switch mis-read): retry once
                    log(f"{slug}: weak take (motion {res.get('motion')}, "
                        f"{(res.get('bytes') or 0)/1e6:.1f} MB) — re-taking")
                    frames.clear()
                    res = await _record_one(call, js, slug, url, outdir / f"{slug}.mp4",
                                            state, frames)
            except Exception as exc:  # one bad build must not kill the batch
                log(f"{slug}: FAILED {exc}")
                res = dict(slug=slug, error=str(exc))
            results.append(res)
        task.cancel()
    return results


CHROME = "/usr/bin/google-chrome"


def _free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


async def _stills(pairs, port: int, base: str) -> list[dict]:
    pages = json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/json"))
    ws_url = next(p["webSocketDebuggerUrl"] for p in pages if p["type"] == "page")
    THUMBS.mkdir(parents=True, exist_ok=True)
    out = []
    async with websockets.connect(ws_url, max_size=1 << 28) as ws:
        seq = [0]
        pending: dict[int, asyncio.Future] = {}

        async def reader():
            async for raw in ws:
                msg = json.loads(raw)
                if "id" in msg:
                    fut = pending.pop(msg["id"], None)
                    if fut and not fut.done():
                        fut.set_result(msg.get("result", {}))

        async def call(method, **p):
            seq[0] += 1
            mid = seq[0]
            fut = asyncio.get_event_loop().create_future()
            pending[mid] = fut
            await ws.send(json.dumps({"id": mid, "method": method, "params": p}))
            # never hang a nightly run on a wedged renderer: no answer in 45 s is a dead GPU process
            try:
                return await asyncio.wait_for(fut, 45)
            except asyncio.TimeoutError:
                pending.pop(mid, None)
                raise RuntimeError(f"{method} timed out after 45 s")

        async def js(expr):
            r = await call("Runtime.evaluate", expression=expr, returnByValue=True, awaitPromise=True)
            return r.get("result", {}).get("value")

        task = asyncio.create_task(reader())
        await call("Page.enable")
        await call("Emulation.setDeviceMetricsOverride", width=1920, height=1080,
                   deviceScaleFactor=1, mobile=False)
        for slug, rel in pairs:
            url = base + urllib.parse.quote(rel)
            try:
                await call("Page.navigate", url=url)
                t0 = time.time()
                # builds open on a title card and fade a fog out over ~20 s, so sample across a
                # minute of wall clock and keep the most detailed frame rather than the first one
                await asyncio.sleep(8)
                cstate = {}
                for _ in range(4):
                    raw = await js(FIND) or "none"
                    try:
                        cstate = json.loads(raw)
                    except Exception:
                        cstate = {}
                    if cstate:
                        break
                    await asyncio.sleep(2)
                async def flat_score() -> float:
                    shot = await call("Page.captureScreenshot", format="jpeg", quality=70)
                    return ImageStat.Stat(Image.open(io.BytesIO(base64.b64decode(shot["data"]))).convert("L")).stddev[0]

                if cstate.get("found") and cstate.get("known") and not cstate.get("on"):
                    await js(TOGGLE)
                    await asyncio.sleep(5)
                    # some builds open cinematic on a grey title card and only fade in later; if the
                    # toggle made things worse, put it back — the aquarium shop went 36 -> 2 this way
                    if await flat_score() < 8:
                        await js(TOGGLE)
                        await asyncio.sleep(5)
                # baseline frame before touching overlays, so hiding can be undone if it kills the scene
                await asyncio.sleep(3)
                pre_score = await flat_score()
                # strip the build's own overlays so the card shows the scene, not its toolbar
                hid = await js(HIDE)
                log(f"   {slug}: chrome {hid}")
                await asyncio.sleep(2)
                post = await call("Page.captureScreenshot", format="jpeg", quality=70)
                post_score = ImageStat.Stat(Image.open(io.BytesIO(base64.b64decode(post["data"]))).convert("L")).stddev[0]
                if pre_score > 8 and post_score < max(3.0, pre_score * 0.4):
                    # hiding collapsed the scene (2 Dec: #cam blanked Great Wall; 5 Dec: aquarium shop).
                    # a card with the build's own chrome beats a flat grey one, so reload and leave it alone
                    log(f"   {slug}: hiding blanked the scene ({pre_score:.1f} -> {post_score:.1f}), reloading")
                    await call("Page.navigate", url=url)
                    await asyncio.sleep(14)
                    t0 = time.time() - 8
                best = None
                for mark in (15, 25, 40, 60):
                    wait = mark - (time.time() - t0)
                    if wait > 0:
                        await asyncio.sleep(wait)
                    shot = await call("Page.captureScreenshot", format="jpeg", quality=90)
                    data = base64.b64decode(shot["data"])
                    score = ImageStat.Stat(Image.open(io.BytesIO(data)).convert("L")).stddev[0]
                    if best is None or score > best[1]:
                        best = (data, score)
                data, score = best
                Image.open(io.BytesIO(data)).convert("RGB").save(THUMBS / f"{slug}.jpg", quality=88)
                out.append(dict(slug=slug, thumb=True, cinematic=bool(cstate.get("on")),
                                bytes=len(data)))
                log(f"{slug}: still {len(data)/1e3:.0f} KB detail {score:.1f} "
                    f"cinematic={bool(cstate.get('on'))}")
            except Exception as exc:
                log(f"{slug}: still FAILED {exc}")
                out.append(dict(slug=slug, thumb=False, error=str(exc)))
        task.cancel()
    return out


def still_builds(pairs: list[tuple[str, str]], *, serve_port: int = 8097) -> list[dict]:
    """No-video mode: one headless screenshot per build on this machine, written as its thumb."""
    SCRATCH.mkdir(parents=True, exist_ok=True)
    prof = SCRATCH / "chrome-stills"
    shutil.rmtree(prof, ignore_errors=True)
    port = _free_port()
    # 30 Nov 2026: this host's GL path went dead (canvas reported "nogl", three.js pages never
    # painted and every CDP call hung). ANGLE-over-Vulkan drives the same Intel iGPU and works.
    chrome = subprocess.Popen([CHROME, "--headless=new", "--no-sandbox", "--hide-scrollbars",
                               "--use-angle=vulkan", "--window-size=1920,1080",
                               "--disable-background-timer-throttling",
                               "--disable-renderer-backgrounding",
                               f"--remote-debugging-port={port}", f"--user-data-dir={prof}",
                               "about:blank"],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        t0 = time.time()
        while time.time() - t0 < 60:
            try:
                json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/json/version"))
                break
            except Exception:
                time.sleep(1)
        else:
            raise RuntimeError("local headless Chrome never answered CDP")
        # 30 Nov 2026: after this host rebooted, headless Chrome stalls on any http fetch — the
        # frame starts loading and then goes silent, so every screenshot timed out. file:// renders
        # the same page fine, and these builds are single self-contained files.
        base = (pathlib.Path.home() / "portfolio-website/demos/model-testing").as_uri() + "/"
        return asyncio.run(_stills(pairs, port, base))
    finally:
        chrome.terminate()
        try:
            chrome.wait(timeout=10)
        except Exception:
            chrome.kill()
        shutil.rmtree(prof, ignore_errors=True)


def record_builds(pairs: list[tuple[str, str]], *, port: int = 9223,
                  outdir: pathlib.Path = LOCAL_VIDEOS, copy_to_desktop: bool = True,
                  serve_port: int = 8098) -> list[dict]:
    """Launch the box's Edge, tunnel CDP, record each build, deliver the mp4s."""
    outdir.mkdir(parents=True, exist_ok=True)
    SCRATCH.mkdir(parents=True, exist_ok=True)
    win.ps("edge_launch.ps1", str(port))
    tunnel = win.start_tunnel(port)
    try:
        if not win.cdp_ready(port, 30):
            raise RuntimeError("the box's CDP port never answered over the tunnel")
        base = f"http://{local_ip()}:{serve_port}/demos/model-testing/"
        # The box does the capturing, so prove it can reach every page from over there first:
        # an unreachable page records the browser's error screen and reads as a black clip.
        for slug, rel in pairs:
            got = win.ps("http_probe.ps1", base + urllib.parse.quote(rel), timeout=120).strip().splitlines()[-1]
            if not got.startswith("200|"):
                raise RuntimeError(f"the box cannot load {rel}: {got}")
        results = asyncio.run(_run(pairs, port, base, outdir))
    finally:
        tunnel.terminate()
        try:
            win.ps("edge_kill.ps1", timeout=120)
        except Exception:
            pass
    if copy_to_desktop:
        rel_of = {slug: rel for slug, rel in pairs}
        for r in results:
            if "clip" not in r:
                continue
            local = pathlib.Path(r["clip"])
            # the rel is "<workspace>/<file>.html"; the desktop clip belongs in that workspace
            rel = rel_of.get(r["slug"], r.get("rel") or "")
            workspace = r.get("workspace") or rel.replace("\\", "/").split("/")[0]
            remote_rel = f"{DESKTOP_SUBDIR}/{workspace}/{local.name}"
            win.push(local, remote_rel)
            r["desktop"] = remote_rel
    return results
