import json
import os
import subprocess
import tempfile
from pathlib import Path

import requests

QUEUE = Path("queue.json")
OUTPUT = Path("generated")
OUTPUT.mkdir(exist_ok=True)


def render(item):
    duration = max(10, min(int(item.get("duration_seconds", 24)), 55))
    key = os.environ.get("PIXABAY_API_KEY", "").strip()
    if not key:
        raise RuntimeError("Missing PIXABAY_API_KEY GitHub Actions secret.")
    response = requests.get(
        "https://pixabay.com/api/videos/",
        params={"key": key, "q": item["footage_query"], "per_page": 20,
                "safesearch": "true", "video_type": "film"},
        timeout=30,
    )
    response.raise_for_status()
    hits = response.json().get("hits", [])
    if not hits:
        raise RuntimeError("No Pixabay footage found for: " + item["footage_query"])
    hits.sort(key=lambda hit: (
        0 if hit.get("videos", {}).get("medium", {}).get("height", 0)
        > hit.get("videos", {}).get("medium", {}).get("width", 0) else 1,
        -int(hit.get("duration", 0)),
    ))
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        footage = work / "footage.mp4"
        music = work / "music.m4a"
        downloaded = False
        for hit in hits:
            variants = hit.get("videos", {})
            variant = variants.get("large") or variants.get("medium") or variants.get("small")
            if not variant or not variant.get("url"):
                continue
            with requests.get(variant["url"], stream=True, timeout=90) as r:
                r.raise_for_status()
                with footage.open("wb") as out:
                    for chunk in r.iter_content(1024 * 1024):
                        if chunk:
                            out.write(chunk)
            if footage.stat().st_size > 100_000:
                downloaded = True
                break
        if not downloaded:
            raise RuntimeError("Pixabay returned no usable footage.")
        track = Path("mixkit-forest-walk-607.mp3")
        if not track.is_file():
            raise FileNotFoundError("Required Mixkit music track is missing.")
        subprocess.run([
            "ffmpeg", "-y", "-stream_loop", "-1", "-i", str(track),
            "-t", str(duration), "-af",
            "loudnorm=I=-18:TP=-1.5:LRA=11,afade=t=in:st=0:d=1.5,afade=t=out:st="
            + str(max(1, duration - 3)) + ":d=3",
            "-c:a", "aac", "-b:a", "192k", str(music)
        ], check=True)
        vf = (
            "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
            "eq=saturation=0.92:contrast=1.04:brightness=-0.02,"
            "fade=t=in:st=0:d=1.2,fade=t=out:st="
            + str(max(1, duration - 1.5)) + ":d=1.5"
        )
        overlay = (item.get("overlay_text") or "").strip()
        if overlay:
            text_file = work / "overlay.txt"
            text_file.write_text(overlay, encoding="utf-8")
            vf += (
                f",drawtext=textfile={text_file}:fontcolor=white:fontsize=58:"
                "borderw=2:bordercolor=black@0.35:shadowcolor=black@0.35:"
                "shadowx=1:shadowy=2:x=(w-text_w)/2:y=h*0.76"
            )
        output = OUTPUT / f'{item["id"]}.mp4'
        subprocess.run([
            "ffmpeg", "-y", "-stream_loop", "-1", "-i", str(footage),
            "-i", str(music), "-t", str(duration), "-vf", vf,
            "-map", "0:v:0", "-map", "1:a:0", "-c:v", "libx264",
            "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags",
            "+faststart", str(output)
        ], check=True)
        if not output.is_file() or output.stat().st_size < 100_000:
            raise RuntimeError("FFmpeg did not create a valid TikTok video.")
    item["video_file"] = str(output)
    item["tiktok_rendered"] = True
    QUEUE.write_text(json.dumps(queue, indent=2) + "\n", encoding="utf-8")
    print(f"Rendered TikTok-only video: {output}")


queue = json.loads(QUEUE.read_text(encoding="utf-8"))
item = next((x for x in queue if not x.get("tiktok_post_id")), None)
if item is None:
    raise RuntimeError("No queued Calm Life video remains for TikTok.")
if not item.get("video_file") or not Path(item["video_file"]).is_file():
    render(item)
else:
    print("Using existing rendered video:", item["video_file"])
