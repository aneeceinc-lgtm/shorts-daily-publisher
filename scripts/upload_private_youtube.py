"""Upload one owner-approved DGLB video to YouTube as PRIVATE only.

This script intentionally has no public/scheduled visibility option.
It never changes an uploaded video's visibility after upload.
"""
import argparse
import os
import sys
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload


SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
MAX_VIDEO_BYTES = 2 * 1024 * 1024 * 1024


def credentials_from_secret():
    client_id = os.environ.get("YT_CLIENT_ID")
    client_secret = os.environ.get("YT_CLIENT_SECRET")
    refresh_token = os.environ.get("YT_REFRESH_TOKEN")
    if not all([client_id, client_secret, refresh_token]):
        raise RuntimeError(
            "Missing one or more GitHub Actions secrets: YT_CLIENT_ID, "
            "YT_CLIENT_SECRET, YT_REFRESH_TOKEN."
        )

    creds = Credentials(
        token=None,
        refresh_token=refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=client_id,
        client_secret=client_secret,
        scopes=SCOPES,
    )
    creds.refresh(Request())
    if not creds.valid:
        raise RuntimeError(
            "YouTube OAuth refresh failed. Check that the refresh token belongs "
            "to the DGLB channel and matches the configured OAuth client."
        )
    return creds


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--video", required=True)
    parser.add_argument("--title", required=True)
    parser.add_argument("--description", required=True)
    parser.add_argument("--tags", default="")
    args = parser.parse_args()

    video = Path(args.video).resolve()
    repo_root = Path.cwd().resolve()
    if repo_root not in video.parents:
        raise RuntimeError("Video must be inside the checked-out repository.")
    if not video.is_file() or video.suffix.lower() != ".mp4":
        raise RuntimeError("Video must be an existing MP4 file.")
    if video.stat().st_size <= 0 or video.stat().st_size > MAX_VIDEO_BYTES:
        raise RuntimeError("Video file is empty or exceeds the 2 GB safety limit.")
    if not args.title.strip() or len(args.title) > 100:
        raise RuntimeError("Title must contain 1–100 characters.")
    if len(args.description) > 5000:
        raise RuntimeError("Description must be 5,000 characters or fewer.")

    tags = [tag.strip() for tag in args.tags.split(",") if tag.strip()]
    if len(tags) > 30:
        raise RuntimeError("Use no more than 30 tags.")

    youtube = build("youtube", "v3", credentials=credentials_from_secret())
    body = {
        "snippet": {
            "title": args.title.strip(),
            "description": args.description.strip(),
            "tags": tags,
            "categoryId": "27",
        },
        "status": {
            "privacyStatus": "private",
            "selfDeclaredMadeForKids": False,
        },
    }
    request = youtube.videos().insert(
        part="snippet,status",
        body=body,
        media_body=MediaFileUpload(str(video), chunksize=-1, resumable=True),
    )
    response = None
    while response is None:
        _, response = request.next_chunk()
    video_id = response.get("id")
    if not video_id:
        raise RuntimeError("YouTube did not return a video ID.")
    print("PRIVATE_UPLOAD_SUCCESS")
    print(f"VIDEO_ID={video_id}")
    print(f"URL=https://www.youtube.com/watch?v={video_id}")
    print("Visibility is PRIVATE. This script cannot publish publicly.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"UPLOAD_BLOCKED: {exc}", file=sys.stderr)
        raise
