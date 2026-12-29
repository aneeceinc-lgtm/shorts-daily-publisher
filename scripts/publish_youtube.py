import json
import os
import subprocess
import tempfile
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
        token=None,
        refresh_token=refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=client_id,
        client_secret=client_secret,
        scopes=SCOPES,
    )


def download_pixabay_footage(query, destination):
    api_key = os.environ.get("PIXABAY_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("Missing PIXABAY_API_KEY GitHub Actions secret.")

    response = requests.get(
        "https://pixabay.com/api/videos/",
        params={
            "key": api_key,
            "q": query,
            "per_page": 12,
            "safesearch": "true",
            "video_type": "film",
        },
        timeout=30,
    )
    response.raise_for_status()
    hits = response.json().get("hits", [])
    if not hits:
        raise RuntimeError(f"Pixabay returned no footage for search: {query}")

    # Prefer portrait footage, then choose a good-sized downloadable rendition.
    hits.sort(
        key=lambda hit: (
            0 if hit.get("videos", {}).get("medium", {}).get("height", 0)
            > hit.get("videos", {}).get("medium", {}).get("width", 0) else 1,
            -int(hit.get("duration", 0)),
        )
    )
    for hit in hits:
        variants = hit.get("videos", {})
        variant = variants.get("large") or variants.get("medium") or variants.get("small")
        if not variant or not variant.get("url"):
            continue
        with requests.get(variant["url"], stream=True, timeout=90) as video_response:
            video_response.raise_for_status()
            with open(destination, "wb") as output:
                for chunk in video_response.iter_content(chunk_size=1024 * 1024):
                    if chunk:
                        output.write(chunk)
        if os.path.getsize(destination) > 100_000:
            print(f"Downloaded Pixabay footage (asset id {hit.get('id', 'unknown')}).")
            return
    raise RuntimeError("Pixabay search results did not contain a usable video file.")


def create_narrated_short(item, output_path):
    narration = (item.get("script") or "").strip()
    if len(narration.split()) < 25:
        raise RuntimeError(
            f"Queue item {item.get('id')} needs a narration 'script' of at least 25 words."
        )
    footage_query = (item.get("footage_query") or item.get("title") or "").strip()
    if not footage_query:
        raise RuntimeError("Queue item is missing footage_query.")

    voice = os.environ.get("EDGE_TTS_VOICE", "en-US-JennyNeural")
    with tempfile.TemporaryDirectory() as work_dir:
        work = Path(work_dir)
        footage_path = work / "footage.mp4"
        audio_path = work / "narration.mp3"
        subtitles_path = work / "captions.vtt"

        download_pixabay_footage(footage_query, footage_path)

        subprocess.run(
            [
                "edge-tts", "--voice", voice, "--text", narration,
                "--write-media", str(audio_path),
                "--write-subtitles", str(subtitles_path),
            ],
            check=True,
        )
        if not audio_path.exists() or audio_path.stat().st_size == 0:
            raise RuntimeError("Text-to-speech did not produce an audio file.")
        if not subtitles_path.exists() or subtitles_path.stat().st_size == 0:
            raise RuntimeError("Text-to-speech did not produce subtitle timings.")

        subtitle_filter = (
            f"subtitles={subtitles_path}:force_style="
            "'FontName=Arial,FontSize=18,Bold=1,Outline=2,Shadow=1,"
            "Alignment=2,MarginV=110'"
        )
        subprocess.run(
            [
                "ffmpeg", "-y", "-stream_loop", "-1", "-i", str(footage_path),
                "-i", str(audio_path), "-vf",
                f"scale=1080:1920:force_original_aspect_ratio=increase,"
                f"crop=1080:1920,{subtitle_filter}",
                "-map", "0:v:0", "-map", "1:a:0", "-shortest",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
                "-movflags", "+faststart", str(output_path),
            ],
            check=True,
        )

    if not output_path.exists() or output_path.stat().st_size < 100_000:
        raise RuntimeError("FFmpeg did not produce a valid Short.")
    print(f"Created narrated, captioned 9:16 Short: {output_path}")


def main():
    with QUEUE_PATH.open("r", encoding="utf-8") as file:
        queue = json.load(file)

    next_item = next((item for item in queue if not item.get("posted")), None)
    if not next_item:
        print("No unposted items in queue.json.")
        return

    # Generate a fresh video from the queue item; no placeholder or external MP4 host.
    video_path = OUTPUT_DIR / f"{next_item.get('id', 'next-short')}.mp4"
    create_narrated_short(next_item, video_path)

    # YouTube credentials are loaded only after video generation succeeds.
    creds = load_creds()
    youtube = build("youtube", "v3", credentials=creds)
    body = {
        "snippet": {
            "title": next_item["title"][:100],
            "description": next_item.get("description", ""),
            "categoryId": "22",
        },
        "status": {
            "privacyStatus": next_item.get("privacy_status", "private"),
            "selfDeclaredMadeForKids": False,
        },
    }
    media = MediaFileUpload(str(video_path), mimetype="video/mp4", resumable=True)
    upload_request = youtube.videos().insert(
        part="snippet,status", body=body, media_body=media
    )
    response = None
    while response is None:
        _, response = upload_request.next_chunk()

    print("Uploaded YouTube video ID:", response["id"])
    next_item["posted"] = True
    next_item["youtube_id"] = response["id"]
    next_item["video_file"] = str(video_path)

    with QUEUE_PATH.open("w", encoding="utf-8") as file:
        json.dump(queue, file, indent=2)
        file.write("\n")


if __name__ == "__main__":
    main()
