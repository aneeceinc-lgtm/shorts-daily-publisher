import json
import os
import tempfile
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

    # Supports either a JSON bundle or a standalone refresh token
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


def main():
    with open(QUEUE_PATH, "r", encoding="utf-8") as f:
        queue = json.load(f)

    next_item = next((item for item in queue if not item.get("posted")), None)
    if not next_item:
        print("No unposted items in queue.json.")
        return

    creds = load_creds()
    youtube = build("youtube", "v3", credentials=creds)

    with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as tmp:
        video_path = tmp.name
        urllib.request.urlretrieve(next_item["video_url"], video_path)

    try:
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
        request = youtube.videos().insert(
            part="snippet,status", body=body, media_body=media
        )
        response = None
        while response is None:
            _, response = request.next_transition()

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
