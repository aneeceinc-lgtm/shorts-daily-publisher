import json
import os
import subprocess
import tempfile
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "cinematic_plan.json"
OUT = ROOT / "pilot-renders"
OUT.mkdir(exist_ok=True)
API = "https://pixabay.com/api/videos/"
W, H = 1080, 1920
FPS = 30
TRANSITION = 0.65


def run(cmd):
    subprocess.run(cmd, check=True)


def download_scene(query, target, api_key):
    response = requests.get(API, params={
        "key": api_key, "q": query, "per_page": 30,
        "safesearch": "true", "video_type": "film"
    }, timeout=40)
    response.raise_for_status()
    hits = response.json().get("hits", [])
    if not hits:
        raise RuntimeError(f"No footage found for scene query: {query}")
    # Prefer vertical footage, then high resolution and longer source clips.
    hits.sort(key=lambda h: (
        0 if (h.get("videos", {}).get("large", {}).get("height", 0) >
              h.get("videos", {}).get("large", {}).get("width", 0)) else 1,
        -int(h.get("videos", {}).get("large", {}).get("height", 0)),
        -int(h.get("duration", 0))
    ))
    for hit in hits:
        variants = hit.get("videos", {})
        variant = variants.get("large") or variants.get("medium") or variants.get("small")
        if not variant or not variant.get("url"):
            continue
        with requests.get(variant["url"], stream=True, timeout=100) as r:
            r.raise_for_status()
            with target.open("wb") as f:
                for chunk in r.iter_content(1024 * 1024):
                    if chunk:
                        f.write(chunk)
        if target.stat().st_size > 150_000:
            return {"provider": "Pixabay", "asset_id": str(hit.get("id", "")),
                    "page_url": hit.get("pageURL", ""), "query": query}
    raise RuntimeError(f"No usable video downloaded for: {query}")


def render_music(duration, target):
    # Original generated ambient bed, not a third-party recording.
    run([
        "ffmpeg", "-y",
        "-f", "lavfi", "-t", str(duration), "-i",
        "sine=frequency=110:sample_rate=48000",
        "-f", "lavfi", "-t", str(duration), "-i",
        "sine=frequency=164.81:sample_rate=48000",
        "-f", "lavfi", "-t", str(duration), "-i",
        "sine=frequency=220:sample_rate=48000",
        "-f", "lavfi", "-t", str(duration), "-i",
        "anoisesrc=color=pink:amplitude=0.015:sample_rate=48000",
        "-filter_complex",
        "[0:a]volume=0.13,lowpass=f=220, tremolo=f=0.12:d=0.25[a0];"
        "[1:a]volume=0.08,lowpass=f=330,tremolo=f=0.11:d=0.2[a1];"
        "[2:a]volume=0.045,lowpass=f=440,tremolo=f=0.10:d=0.15[a2];"
        "[3:a]volume=0.10,lowpass=f=900[a3];"
        "[a0][a1][a2][a3]amix=inputs=4:normalize=0,"
        "aecho=0.8:0.65:700|1100:0.12|0.08,"
        "afade=t=in:st=0:d=2,afade=t=out:st=" + str(max(1, duration-3)) + ":d=3[a]",
        "-map", "[a]", "-c:a", "aac", "-b:a", "192k", str(target)
    ])


def render_one(item, api_key):
    duration = int(item["duration_seconds"])
    scenes = item["scenes"]
    if len(scenes) < 4:
        raise ValueError(f"{item['id']} needs at least four distinct scenes")
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        clips, manifest = [], []
        per_scene = (duration - TRANSITION * (len(scenes) - 1)) / len(scenes) + TRANSITION
        for index, scene in enumerate(scenes):
            source = tmp / f"source-{index:02}.mp4"
            clip = tmp / f"clip-{index:02}.mp4"
            manifest.append(download_scene(scene["query"], source, api_key))
            # Each shot is independently framed and graded. A slow push-in
            # prevents the slideshow/static-footage look.
            zoom = (
                "scale=1200:2134:force_original_aspect_ratio=increase,"
                "crop=1200:2134,"
                "zoompan=z='min(zoom+0.0007,1.055)':d=1:"
                "x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=30,"
                "eq=saturation=0.98:contrast=1.045:brightness=-0.015,"
                "fps=30,format=yuv420p"
            )
            run(["ffmpeg", "-y", "-stream_loop", "-1", "-i", str(source),
                 "-t", str(per_scene), "-vf", zoom, "-an",
                 "-c:v", "libx264", "-preset", "medium", "-crf", "19",
                 str(clip)])
            clips.append(clip)

        # Chain crossfades so the video has distinct visual beats rather than
        # looping a single asset.
        inputs = []
        for clip in clips:
            inputs += ["-i", str(clip)]
        filters = []
        last = "[0:v]"
        elapsed = per_scene - TRANSITION
        for i in range(1, len(clips)):
            out = f"[v{i}]"
            offset = elapsed
            filters.append(f"{last}[{i}:v]xfade=transition=fade:duration={TRANSITION}:offset={offset:.3f}{out}")
            last = out
            elapsed += per_scene - TRANSITION
        music = tmp / "music.m4a"
        render_music(duration, music)
        silent = tmp / "picture.mp4"
        run(["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(filters),
             "-map", last, "-t", str(duration), "-an",
             "-c:v", "libx264", "-preset", "medium", "-crf", "19",
             "-pix_fmt", "yuv420p", str(silent)])

        # Add restrained hook and closing text. No intro card or subscribe banner.
        hook = tmp / "hook.txt"
        close = tmp / "close.txt"
        hook.write_text(item["opening_hook"], encoding="utf-8")
        close.write_text(item["closing_line"], encoding="utf-8")
        final = OUT / f"{item['id']}.mp4"
        vf = (
            "drawtext=textfile=" + str(hook) +
            ":fontcolor=white:fontsize=58:line_spacing=12:"
            "borderw=2:bordercolor=black@0.28:shadowcolor=black@0.3:"
            "shadowx=1:shadowy=2:x=(w-text_w)/2:y=h*0.70:"
            "enable='between(t,0.8,4.8)',"
            "drawtext=textfile=" + str(close) +
            ":fontcolor=white:fontsize=48:line_spacing=10:"
            "borderw=2:bordercolor=black@0.28:shadowcolor=black@0.3:"
            "shadowx=1:shadowy=2:x=(w-text_w)/2:y=h*0.70:"
            "enable='between(t," + str(max(0, duration-5)) + "," + str(duration-0.8) + ")'"
        )
        run(["ffmpeg", "-y", "-i", str(silent), "-i", str(music),
             "-t", str(duration), "-vf", vf, "-map", "0:v:0", "-map", "1:a:0",
             "-c:v", "libx264", "-preset", "medium", "-crf", "19",
             "-c:a", "aac", "-b:a", "192k", "-shortest",
             "-movflags", "+faststart", str(final)])
        if not final.exists() or final.stat().st_size < 500_000:
            raise RuntimeError(f"Render validation failed: {final}")
        return {"id": item["id"], "file": str(final.relative_to(ROOT)),
                "bytes": final.stat().st_size, "duration_seconds": duration,
                "resolution": "1080x1920", "fps": FPS, "assets": manifest}


def main():
    key = os.environ.get("PIXABAY_API_KEY", "").strip()
    if not key:
        raise RuntimeError("Set PIXABAY_API_KEY in the GitHub Actions secret.")
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    results = [render_one(item, key) for item in plan["pilot_episodes"]]
    manifest = OUT / "render-manifest.json"
    manifest.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
