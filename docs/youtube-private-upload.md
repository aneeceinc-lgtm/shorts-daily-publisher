# DGLB private YouTube upload

## Safety model

- The workflow can only be started manually with `workflow_dispatch`.
- The uploader hard-codes `privacyStatus: private`.
- There is no public, unlisted, or scheduled visibility input.
- The uploader never updates visibility after upload.
- The old publisher remains disabled. Do not restore it.
- Public release must be done manually by the channel owner in YouTube Studio after review.

## Required one-time setup

1. In the repository's GitHub settings, open **Secrets and variables → Actions**.
2. Add an Actions secret named `YOUTUBE_OAUTH_TOKEN_JSON`.
3. Its value must be the OAuth user-token JSON for the correct **Don't Get Left Behind** YouTube channel, including a valid refresh token, client ID, client secret, token URI and the YouTube upload scope.
4. Never commit OAuth JSON, client secrets, refresh tokens, or downloaded token files to the repository.
5. Confirm the secret belongs to the DGLB channel, not The Calm Life or Paprika.

The workflow intentionally stops before upload if the secret is missing or invalid. This repository does not currently verify whether that secret exists or which channel it authorises.

## Upload process

1. Add the final reviewed MP4 under `uploads/approved/` and commit it.
2. Open **Actions → DGLB — Upload private review copy → Run workflow**.
3. Enter the exact video path, title, description and optional comma-separated tags.
4. Review the run output. A successful upload prints a YouTube URL and confirms PRIVATE visibility.
5. Review the video in YouTube Studio. Do not make it public until the channel owner explicitly approves.

## Limits

- MP4 only, maximum 2 GB.
- Title: 1–100 characters.
- Description: maximum 5,000 characters.
- Maximum 30 tags.
- Category is set to Education.
- The workflow uploads only; it does not render video, generate narration, create thumbnails, or publish publicly.
