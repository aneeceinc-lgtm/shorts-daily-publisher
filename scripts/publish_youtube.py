import json
import os
import tempfile
import urllib.error
import urllib.request

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

QUEUE_PATH = "queue.json"
SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]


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


def download_video(item, video_path):
    video_url = (item.get("video_url") or "").strip()
    if not video_url or "YOUR_DIRECT_MP4_HOST" in video_url:
        raise RuntimeError(
            "The queued item has no real video_url. Upload the MP4 to a private "
            "file host that provides a direct download URL, then update queue.json."
        )

    request = urllib.request.Request(
        video_url,
        headers={"User-Agent": "Mozilla/5.0"},
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response, open(video_path, "wb") as out:
            content_type = response.headers.get("Content-Type", "").lower()
            if "text/html" in content_type:
                raise RuntimeError(
                    "video_url returned an HTML page, not the MP4 file. Use a direct MP4 download URL."
                )
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                out.write(chunk)
    except (urllib.error.URLError, TimeoutError) as exc:
        raise RuntimeError(
            f"Could not download the queued MP4. Check that video_url is a reachable direct-download URL. Details: {exc}"
        ) from exc

    if os.path.getsize(video_path) == 0:
        raise RuntimeError("The downloaded video file is empty.")


def main():
    with open(QUEUE_PATH, "r", encoding="utf-8") as f:
        queue = json.load(f)

    next_item = next((item for item in queue if not item.get("posted")), None)
    if not next_item:
        print("No unposted items in queue.json.")
        return

    # Download and validate the video before contacting YouTube.
    with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as tmp:
        video_path = tmp.name

    try:
        download_video(next_item, video_path)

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
        media = MediaFileUpload(video_path, mimetype="video/mp4", resumable=True)
        upload_request = youtube.videos().insert(
            part="snippet,status", body=body, media_body=media
        )

        response = None
        while response is None:
            _, response = upload_request.next_chunk()

        print("Uploaded YouTube video ID:", response["id"])
        next_item["posted"] = True
        next_item["youtube_id"] = response["id"]
    finally:
        if os.path.exists(video_path):
            os.remove(video_path)

    with open(QUEUE_PATH, "w", encoding="utf-8") as f:
        json.dump(queue, f, indent=2)
        f.write("\n")


if __name__ == "__main__":
    main()
