import json
import os
import subprocess
import tempfile
from datetime import date
from pathlib import Path

import requests
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

QUEUE_PATH = Path("queue.json")
SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
OUTPUT_DIR = Path("generated")
OUTPUT_DIR.mkdir(exist_ok=True)


def load_creds():
    raw = os.environ.get("VISEU_SHORTS", "").strip()
    if not raw:
        raise RuntimeError("Missing VISEU_SHORTS secret.")
    if raw.startswith("{"):
        data = json.loads(raw)
        client_id = data.get("client_id") or os.environ["YT_CLIENT_ID"]
        client_secret = data.get("client_secret") or os.environ["YT_CLIENT_SECRET"]
        refresh_token = data["refresh_token"]
    else:
        client_id = os.environ["YT_CLIENT_ID"]
        client_secret = os.environ["YT_CLIENT_SECRET"]
        refresh_token = raw
    return Credentials(
        token=None, refresh_token=refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=client_id, client_secret=client_secret, scopes=SCOPES,
    )


def download_pixabay_footage(query, destination):
    api_key = os.environ.get("PIXABAY_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("Missing PIXABAY_API_KEY GitHub Actions secret.")
    response = requests.get(
        "https://pixabay.com/api/videos/",
        params={"key": api_key, "q": query, "per_page": 20,
                "safesearch": "true", "video_type": "film"},
        timeout=30,
    )
    response.raise_for_status()
    hits = response.json().get("hits", [])
    if not hits:
        raise RuntimeError(f"No Pixabay footage found for: {query}")
    hits.sort(key=lambda hit: (
        0 if hit.get("videos", {}).get("medium", {}).get("height", 0)
        > hit.get("videos", {}).get("medium", {}).get("width", 0) else 1,
        -int(hit.get("duration", 0)),
    ))
    for hit in hits:
        variants = hit.get("videos", {})
        variant = variants.get("large") or variants.get("medium") or variants.get("small")
        if not variant or not variant.get("url"):
            continue
        with requests.get(variant["url"], stream=True, timeout=90) as r:
            r.raise_for_status()
            with open(destination, "wb") as out:
                for chunk in r.iter_content(chunk_size=1024 * 1024):
                    if chunk:
                        out.write(chunk)
        if os.path.getsize(destination) > 100_000:
            print(f"Downloaded Pixabay footage asset {hit.get('id', 'unknown')}.")
            return
    raise RuntimeError("Pixabay results contained no usable video.")


def create_ambient_music(duration, output_path):
    # Reuse the same licensed Mixkit music bed on every daily Calm Life Short.
    track = Path("mixkit-forest-walk-607.mp3")
    if not track.is_file():
        raise FileNotFoundError(f"Required music track is missing: {track}")
    subprocess.run([
        "ffmpeg", "-y", "-stream_loop", "-1", "-i", str(track),
        "-t", str(duration),
        "-af",
        "loudnorm=I=-18:TP=-1.5:LRA=11,"
        "afade=t=in:st=0:d=1.5,"
        "afade=t=out:st=" + str(max(1, duration - 3)) + ":d=3",
        "-c:a", "aac", "-b:a", "192k", str(output_path)
    ], check=True)

def create_cinematic_short(item, output_path):
    duration = max(10, min(int(item.get("duration_seconds", 24)), 55))
    query = (item.get("footage_query") or "").strip()
    if not query:
        raise RuntimeError("Queue item is missing footage_query.")
    with tempfile.TemporaryDirectory() as work_dir:
        work = Path(work_dir)
        footage = work / "footage.mp4"
        music = work / "original_ambient_music.m4a"
        download_pixabay_footage(query, footage)
        create_ambient_music(duration, music)

        vf = (
            "scale=1080:1920:force_original_aspect_ratio=increase,"
            "crop=1080:1920,eq=saturation=0.92:contrast=1.04:brightness=-0.02,"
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
                "shadowx=1:shadowy=2:x=(w-text_w)/2:y=h*0.76:"
                "alpha='if(lt(t,1),t,if(lt(t,3),1,1))'"
            )

        subprocess.run([
            "ffmpeg", "-y", "-stream_loop", "-1", "-i", str(footage),
            "-i", str(music), "-t", str(duration),
            "-vf", vf, "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k",
            "-shortest", "-movflags", "+faststart", str(output_path)
        ], check=True)

    if not output_path.exists() or output_path.stat().st_size < 100_000:
        raise RuntimeError("FFmpeg did not produce a valid Short.")
    print(f"Created music-led cinematic 9:16 Short: {output_path}")


def main():
    with QUEUE_PATH.open("r", encoding="utf-8") as f:
        queue = json.load(f)
    item = next((entry for entry in queue if not entry.get("posted")), None)
    if not item:
        # Refill the queue automatically after the prepared episodes are used.
        evergreen_ideas = [
            ("A Different Kind of Morning", "cinematic quiet countryside sunrise morning mist dew peaceful", "Start where you are.", ["slow morning", "peaceful countryside", "mindful living"]),
            ("The World Is Still Beautiful", "cinematic dramatic coastline cliffs ocean waves golden hour", "There is still beauty everywhere.", ["beautiful places", "coastline", "cinematic nature"]),
            ("Take the Scenic Route", "cinematic winding mountain road scenic valley travel", "You don't have to take the fastest road.", ["scenic route", "mountain road", "travel inspiration"]),
            ("Room to Breathe", "cinematic forest lake reflections sunlight through trees", "Make a little room to breathe.", ["forest lake", "peaceful nature", "relaxation"]),
            ("Somewhere Beyond the Noise", "cinematic remote coastal village aerial peaceful travel", "Step away from the noise.", ["peaceful travel", "coastal village", "slow living"]),
            ("A Moment Worth Keeping", "cinematic golden sunset over calm ocean waves", "Stay for this moment.", ["golden sunset", "ocean waves", "calm moments"]),
            ("Let Life Unfold", "cinematic alpine mountains clouds moving green valley", "Not everything needs to happen today.", ["alpine scenery", "mountain landscape", "life perspective"]),
        ]
        day_number = date.today().toordinal()
        title, footage_query, overlay, extra_tags = evergreen_ideas[day_number % len(evergreen_ideas)]
        item = {
            "id": "calm-auto-" + date.today().isoformat(),
            "title": title + " | The Calm Life",
            "description": "Beautiful moments. Powerful thoughts. A different perspective on life. #shorts #TheCalmLife #BeautifulPlaces #MindfulLiving",
            "footage_query": footage_query,
            "duration_seconds": 26,
            "overlay_text": overlay,
            "privacy_status": "public",
            "posted": False,
            "tags": ["The Calm Life", "cinematic scenery", "peaceful moments", "slow living", "mindfulness"] + extra_tags,
        }
        queue.append(item)
        with QUEUE_PATH.open("w", encoding="utf-8") as f:
            json.dump(queue, f, indent=2)
            f.write("\\n")

    video_path = OUTPUT_DIR / f"{item.get('id', 'next-short')}.mp4"
    create_cinematic_short(item, video_path)

    youtube = build("youtube", "v3", credentials=load_creds())
    body = {
        "snippet": {
            "title": item["title"][:100],
            "description": item.get("description", ""),
            "categoryId": "22",
            "tags": item.get("tags", [
                "The Calm Life", "relaxing nature", "peaceful moments",
                "calming videos", "beautiful nature", "cinematic nature",
                "relaxation", "stress relief", "mindfulness",
                "slow living", "nature shorts", "relaxing shorts",
                "peaceful scenery", "calm music", "mental wellness",
                "sunset scenery", "mountain views", "4K nature"
            ])[:30],
        },
        "status": {
            "privacyStatus": item.get("privacy_status", "public"),
            "selfDeclaredMadeForKids": False,
        },
    }
    media = MediaFileUpload(str(video_path), mimetype="video/mp4", resumable=True)
    request = youtube.videos().insert(
        part="snippet,status", body=body, media_body=media
    )
    response = None
    while response is None:
        _, response = request.next_chunk()

    print("Uploaded YouTube video ID:", response["id"])
    item["posted"] = True
    item["youtube_id"] = response["id"]
    item["video_file"] = str(video_path)
    with QUEUE_PATH.open("w", encoding="utf-8") as f:
        json.dump(queue, f, indent=2)
        f.write("\n")


if __name__ == "__main__":
    main()
