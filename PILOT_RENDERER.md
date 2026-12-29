# Pilot renderer

This renderer creates three distinct 9:16 Shorts using multiple separate Pixabay clips per video, slow camera movement, crossfades, restrained hook/closing typography, and an original synthesized ambient audio bed.

## Run locally
Set `PIXABAY_API_KEY`, install FFmpeg and Python 3.12+, then:

```powershell
python -m pip install requests
$env:PIXABAY_API_KEY="YOUR_PIXABAY_KEY"
python scripts/render_pilots.py
```

Output: `pilot-renders\*.mp4` and `pilot-renders\render-manifest.json`.

## GitHub Actions
Add a repository Actions secret named `PIXABAY_API_KEY`, then manually run **The Calm Life — Render Cinematic Pilots** from the `cinematic-rebuild` branch. It creates downloadable workflow artifacts only. It does not upload to YouTube or modify the daily publishing queue.

## Important
Pixabay search results vary. Review every source clip and the final exports for relevance, licensing/attribution requirements, composition, quality, and audio before use. This is a first renderer pass, not a claim of finished professional-grade creative direction. Do not merge or publish until the pilots have been reviewed.
