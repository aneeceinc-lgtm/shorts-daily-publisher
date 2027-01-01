import json
import os
import subprocess
import shutil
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


LOCAL_VIDEO_MATCHES = [
    (("wave", "ocean", "sea", "coast", "beach", "sunset"), "mixkit-waves-coming-to-the-beach-5016-hd-ready.mp4"),
    (("sunset", "golden hour", "sea", "ocean"), "mixkit-stunning-sunset-seen-from-the-sea-4119-hd-ready.mp4"),
    (("tunnel", "traffic", "road", "journey", "moving", "city"), "mixkit-traffic-in-an-underground-tunnel-4067-hd-ready.mp4"),
    (("sunrise", "orange", "beach", "shore"), "mixkit-bright-orange-sunset-on-beach-2168-hd-ready.mp4"),
    (("nature", "landscape", "wide", "open"), "101191-video-720.mp4"),
]


def download_scene(query, target, api_key):
    q = query.lower()
    for keywords, filename in LOCAL_VIDEO_MATCHES:
        if any(word in q for word in keywords):
            local = ROOT / filename
            if local.is_file():
                shutil.copyfile(local, target)
                return {"provider": "User-uploaded footage", "file": filename, "query": query}
    if not api_key:
        raise RuntimeError(f"No bundled clip matched '{query}'. Add a free Pixabay API key or provide local footage.")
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


MUSIC_TRACKS = {
    # Three selected Mixkit tracks, mapped to each pilot's mood.
    "pilot-nature-01": ROOT / "mixkit-forest-walk-607.mp3",
    "pilot-travel-01": ROOT / "mixkit-placeit-world-01-724.mp3",
    "pilot-freedom-01": ROOT / "mixkit-stripped-bare-72.mp3",
}


def render_music(episode_id, duration, target):
    track = MUSIC_TRACKS.get(episode_id)
    if not track or not track.is_file():
        raise FileNotFoundError(
            f"Missing selected Mixkit soundtrack for {episode_id}: {track}. "
            "Add the MP3 under assets/music; synthetic audio is disabled."
        )
    fade_out_start = max(0, duration - 3)
    run([
        "ffmpeg", "-y", "-stream_loop", "-1", "-i", str(track),
        "-t", str(duration), "-vn",
        "-af",
        "aresample=48000,"
        "loudnorm=I=-18:TP=-1.5:LRA=11,"
        "afade=t=in:st=0:d=1.5,"
        f"afade=t=out:st={fade_out_start}:d=3",
        "-c:a", "aac", "-b:a", "192k", str(target)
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
        render_music(item["id"], duration, music)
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
        caption_filters = []
        for index, caption in enumerate(item.get("captions", [])):
            caption_file = tmp / f"caption-{index:02}.txt"
            caption_file.write_text(caption["text"], encoding="utf-8")
            caption_filters.append(
                "drawtext=textfile=" + str(caption_file) +
                ":fontcolor=white:fontsize=48:line_spacing=8:"
                "borderw=2:bordercolor=black@0.35:shadowcolor=black@0.35:"
                "shadowx=1:shadowy=2:x=(w-text_w)/2:y=h*0.79"
                ":enable='between(t," + str(caption["start"]) + "," + str(caption["end"]) + ")'"
            )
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
        if caption_filters:
            vf += "," + ",".join(caption_filters)

        voiceover = ROOT / item.get("voiceover_file", "assets/voiceovers/none.wav")
        if not voiceover.is_file() and item.get("narration_text"):
            voiceover = tmp / "generated-voiceover.mp3"
            run([
                "edge-tts", "--voice", item.get("voice", "en-GB-SoniaNeural"),
                "--rate", "-3%", "--text", item["narration_text"],
                "--write-media", str(voiceover)
            ])
        audio_inputs = []
        if voiceover.is_file():
            audio_inputs = ["-i", str(voiceover)]
            audio_map = [
                "-filter_complex",
                "[1:a]volume=0.24[music];"
                "[2:a]highpass=f=80,acompressor=threshold=0.08:ratio=3:attack=10:release=120[voice];"
                "[music][voice]amix=inputs=2:duration=first:dropout_transition=2[aout]",
                "-map", "[aout]"
            ]
        else:
            raise RuntimeError(f"No narration audio available for {item['id']}")
        run(["ffmpeg", "-y", "-i", str(silent), "-i", str(music), *audio_inputs,
             "-t", str(duration), "-vf", vf, "-map", "0:v:0", *audio_map,
             "-c:v", "libx264", "-preset", "medium", "-crf", "19",
             "-c:a", "aac", "-b:a", "192k", "-shortest",
             "-movflags", "+faststart", str(final)])
        if not final.exists() or final.stat().st_size < 500_000:
            raise RuntimeError(f"Render validation failed: {final}")
        return {"id": item["id"], "file": str(final.relative_to(ROOT)),
                "bytes": final.stat().st_size, "duration_seconds": duration,
                "resolution": "1080x1920", "fps": FPS, "assets": manifest}


def main():
    # Bundled footage can render without an API key. Pixabay is only a free
    # fallback for scenes without a matching local clip.
    key = os.environ.get("PIXABAY_API_KEY", "").strip()
    missing_tracks = [str(track) for track in MUSIC_TRACKS.values() if not track.is_file()]
    if missing_tracks:
        raise FileNotFoundError("Missing selected Mixkit soundtrack files: " + ", ".join(missing_tracks))
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    requested = [x.strip() for x in os.environ.get("PILOT_IDS", "").split(",") if x.strip()]
    episodes = plan["pilot_episodes"]
    if requested:
        episodes = [item for item in episodes if item["id"] in requested]
        missing = sorted(set(requested) - {item["id"] for item in episodes})
        if missing:
            raise ValueError("Unknown pilot IDs: " + ", ".join(missing))
    results = [render_one(item, key) for item in episodes]
    manifest = OUT / "render-manifest.json"
    manifest.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
