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
        # Create a distinct original ambient instrumental for each queued video.
        # These are generated locally with FFmpeg, so no track is reused between posts.
        music_profiles = {
            "calm_piano_pad": (174.61, 220.00, 261.63, 329.63, 0.055),
            "ocean_drift": (196.00, 246.94, 293.66, 369.99, 0.045),
            "golden_hour": (164.81, 207.65, 246.94, 311.13, 0.050),
            "forest_mist": (185.00, 233.08, 277.18, 349.23, 0.048),
            "soft_morning": (220.00, 261.63, 329.63, 392.00, 0.042),
            "rainy_reset": (146.83, 196.00, 220.00, 293.66, 0.052),
        }
        profile_name = str(item.get("music_profile") or "calm_piano_pad")
        if profile_name not in music_profiles:
            raise RuntimeError("Unknown music_profile: " + profile_name)
        f1, f2, f3, f4, gain = music_profiles[profile_name]
        left = (
            f"{gain}*sin(2*PI*{f1}*t)*(0.78+0.22*sin(2*PI*0.071*t))"
            f"+{gain*0.72}*sin(2*PI*{f2}*t)"
            f"+{gain*0.48}*sin(2*PI*{f3}*t)"
            f"+{gain*0.24}*sin(2*PI*{f4}*t)"
        )
        right = (
            f"{gain}*sin(2*PI*{f1*1.003:.5f}*t)*(0.78+0.22*sin(2*PI*0.063*t))"
            f"+{gain*0.72}*sin(2*PI*{f2*0.997:.5f}*t)"
            f"+{gain*0.48}*sin(2*PI*{f3*1.002:.5f}*t)"
            f"+{gain*0.24}*sin(2*PI*{f4*0.998:.5f}*t)"
        )
        source = f"aevalsrc={left}|{right}:s=44100:d={duration}"
        subprocess.run([
            "ffmpeg", "-y", "-f", "lavfi", "-i", source,
            "-af",
            "lowpass=f=1800,loudnorm=I=-22:TP=-2:LRA=10,"
            "afade=t=in:st=0:d=2,afade=t=out:st="
            + str(max(1, duration - 4)) + ":d=4",
            "-c:a", "aac", "-b:a", "192k", str(music)
        ], check=True)
        print(f"Generated unique ambient soundtrack profile: {profile_name}")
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
