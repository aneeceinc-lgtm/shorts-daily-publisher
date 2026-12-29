import hashlib
import json
import os
from pathlib import Path

import requests

BASE = "https://api-platform.brightbean.xyz/api/v1"
KEY_ENV = "BRIGHTBEAN_API_KEY"
EXPECTED_HANDLE = "paprika 01"
QUEUE = Path("queue.json")


def fail(message):
    raise RuntimeError(message)


def api(method, path, key, payload=None, idem=None):
    headers = {
        "Authorization": f"Bearer {key}",
        "User-Agent": "The-Calm-Life-TikTok/1.0",
        "Accept": "application/json",
    }
    if payload is not None:
        headers["Content-Type"] = "application/json"
    if idem:
        headers["Idempotency-Key"] = idem
    response = requests.request(
        method, BASE + path, headers=headers, json=payload, timeout=90
    )
    if not response.ok:
        try:
            detail = response.json().get("detail") or response.json().get("error") or "API request failed"
        except ValueError:
            detail = "API request failed"
        fail(f"Brightbean {method} {path}: HTTP {response.status_code}: {detail}")
    return response.json() if response.content else {}


def main():
    key = "".join(os.environ.get(KEY_ENV, "").split())
    if not key:
        fail(f"Missing GitHub Actions secret {KEY_ENV}.")

    queue = json.loads(QUEUE.read_text(encoding="utf-8"))
    item = next(
        (entry for entry in queue
         if entry.get("tiktok_rendered") and not entry.get("tiktok_post_id")),
        None,
    )
    if not item:
        fail("No TikTok-rendered Calm Life video is waiting for publication.")

    video = Path(item.get("video_file", ""))
    if not video.is_file():
        fail(f"The rendered TikTok video is unavailable: {video}")

    # Resolve and validate the TikTok account before uploading anything.
    identity = api("GET", "/me/", key)
    permissions = set(identity.get("permissions") or [])
    required = {"read", "create_posts", "upload_media", "publish_directly"}
    missing = required - permissions
    if missing:
        fail("Brightbean key lacks required permissions: " + ", ".join(sorted(missing)))

    channels = identity.get("channels") or []
    matches = [
        c for c in channels
        if str(c.get("platform", "")).lower() == "tiktok"
        and str(c.get("handle", "")).lower() == EXPECTED_HANDLE
        and c.get("id")
    ]
    if len(matches) != 1:
        found = ", ".join(
            f'{c.get("platform")}:{c.get("handle")}' for c in channels
        ) or "(none)"
        fail(
            f"Expected exactly one connected TikTok channel {EXPECTED_HANDLE}; "
            f"Brightbean returned: {found}. No media was uploaded."
        )
    channel_id = matches[0]["id"]

    accounts_response = api("GET", "/accounts/", key)
    accounts = accounts_response if isinstance(accounts_response, list) else (
        accounts_response.get("data") or accounts_response.get("accounts") or []
    )
    account = next((a for a in accounts if a.get("id") == channel_id), None)
    if not account or str(account.get("platform", "")).lower() != "tiktok":
        fail("Brightbean account lookup did not confirm the expected TikTok channel.")
    # BrightBean capability metadata may encode mediaRequired as a boolean or media-type value.
    # The upload below explicitly sends video; avoid rejecting this verified TikTok account
    # based on ambiguous metadata.

    # TikTok requires creator settings to be read before each post.
    creator_info = api("GET", f"/accounts/{channel_id}/tiktok-creator-info", key)
    if not isinstance(creator_info, dict):
        fail("BrightBean returned invalid TikTok creator settings.")

    title = str(item.get("title") or "A Moment of Calm").strip()
    description = str(item.get("description") or "").strip()
    # TikTok discovery: use a small, relevant mix rather than unrelated or spammy tags.
    hashtags = [
        "#TheCalmLife", "#Nature", "#PeacefulPlaces", "#SlowLiving",
        "#Mindfulness", "#RelaxingVideos", "#CinematicNature", "#TravelTok",
    ]
    caption = (description + "\n\n" + " ".join(hashtags)).strip()
    size = video.stat().st_size
    stable_id = str(item.get("id"))
    # Bind idempotency to the exact media payload. A changed render gets a new
    # key, while retries of the same file safely reuse the same key.
    digest = hashlib.sha256(video.read_bytes()).hexdigest()[:16]
    prefix = f"calmlife-tiktok-{stable_id}-{digest}"

    upload = api(
        "POST", "/media/uploads", key,
        {"mediaType": "video", "sizeBytes": size, "altText": title},
        idem=f"{prefix}-media",
    )
    urls = upload.get("urls") or []
    part_size = int(upload.get("partSize") or 0)
    part_count = int(upload.get("partCount") or 0)
    asset_id = upload.get("mediaAssetId")
    if not asset_id or not part_size or not part_count or not urls:
        fail("Brightbean returned an incomplete media upload plan.")

    url_map = {int(part["partNumber"]): part["url"] for part in urls}
    parts = []
    with video.open("rb") as source:
        for number in range(1, part_count + 1):
            if number not in url_map:
                more = api(
                    "POST", f"/media/uploads/{asset_id}/parts", key,
                    {"fromPart": number, "count": 16},
                    idem=f"{prefix}-parts-{number}",
                )
                url_map.update({
                    int(part["partNumber"]): part["url"]
                    for part in more.get("urls", [])
                })
            chunk = source.read(part_size)
            if not chunk:
                fail("Source video ended before all upload parts were read.")
            put = requests.put(url_map[number], data=chunk, timeout=300)
            if not put.ok:
                fail(f"Brightbean media storage upload failed: HTTP {put.status_code}.")
            etag = put.headers.get("ETag")
            if not etag:
                fail(f"Upload part {number} returned no ETag.")
            parts.append({"partNumber": number, "etag": etag})
        if source.read(1):
            fail("Source video changed during upload.")

    completed = api(
        "POST", f"/media/uploads/{asset_id}/complete", key,
        {"parts": parts, "durationSec": 30, "width": 1080, "height": 1920},
        idem=f"{prefix}-complete",
    )
    media_id = completed.get("id") or completed.get("mediaAssetId") or asset_id

    created = api(
        "POST", "/posts/", key,
        {
            "accounts": [channel_id],
            "title": title[:150],
            "caption": caption[:2200],
            "mediaAssetIds": [media_id],
            "perAccount": {
                str(channel_id): {
                    "options": {
                        "tiktok": {
                            "privacyLevel": "PUBLIC_TO_EVERYONE",
                            "aiGenerated": False,
                        }
                    }
                }
            },
            "delivery": {"mode": "now"},
        },
        idem=f"{prefix}-publish",
    )
    post = created.get("post") or created
    post_id = post.get("id")
    if not post_id:
        fail("Brightbean returned no TikTok post ID; publishing is not verified.")

    verified = api("GET", f"/posts/{post_id}", key)
    verified_post = verified.get("post") or verified
    status = str(verified_post.get("status", "")).lower()
    if status not in {"publishing", "published"}:
        fail(f"TikTok post read-back status was {status or 'missing'}, not publishing/published.")

    item["tiktok_post_id"] = post_id
    item["tiktok_status"] = status
    QUEUE.write_text(json.dumps(queue, indent=2) + "\n", encoding="utf-8")
    print(f"Verified Brightbean TikTok post {post_id}: {status}; Calm Life item {stable_id}.")


if __name__ == "__main__":
    main()
