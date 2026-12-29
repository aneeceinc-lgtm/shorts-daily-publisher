# The Calm Life — Cinematic Shorts Production System

## Channel promise
Beautiful moments. Powerful thoughts. A different perspective on life.

The channel is broader than relaxation: nature, travel, freedom, life perspective, and wonder. Every Short should feel like a small cinematic experience, not a stock-footage slideshow.

## Five editorial pillars
1. Nature & Peace — landscapes, weather, oceans, forests.
2. Travel & Beautiful Places — destinations, architecture, hidden places.
3. Freedom & Motivation — animals, movement, journeys, resilience.
4. Life & Perspective — time, relationships, change, gratitude, growing older.
5. Wonder — space, rare natural phenomena, extraordinary visual moments.

## Format rules
- Vertical 9:16, 1080x1920.
- Target 20–40 seconds; occasional 45-second story.
- First frame must be visually arresting; no title card or channel intro.
- Use 4–7 distinct shots per Short, not one looping clip.
- Every shot must match the narration/text and story beat.
- Cinematic pacing: purposeful cuts, gentle motion, occasional speed ramp, restrained transitions.
- Colour grade should be coherent within each video; avoid oversaturation and artificial HDR.
- Music-led by default. Narration only when it improves the story.
- On-screen text: one short hook and at most 2–3 concise lines; elegant readable typography, safe margins.
- End on a memorable thought or visual payoff. No generic “like and subscribe” overlay.
- Do not reuse the same footage within a video. Avoid repeating a visual in consecutive uploads.
- Use licensed/clearly permitted assets or original generated visuals; record source and asset IDs in a manifest.

## Quality gate
A render is a draft until a human checks:
1. First 2 seconds earn attention.
2. Visuals are relevant, varied, and high quality.
3. No awkward crops, frozen frames, repeated clips, or abrupt audio.
4. Music is clean and properly licensed/original.
5. Text is readable and correctly timed.
6. Story has a beginning, progression, and payoff.
7. Correct 9:16 dimensions and audio levels.

A failed quality gate must block upload. Never publish automatically just because FFmpeg completed.

## Pilot plan
Create three contrasting pilots:
- Nature & Peace: a 25–30 second sunrise-to-ocean visual journey, minimal text, music-led.
- Travel & Beautiful Places: a 20–30 second golden-hour city sequence with 5–6 distinct shots.
- Freedom & Motivation: a 30–40 second horse/wildlife/journey sequence with a short emotional narrative.

Compare retention, viewed-vs-swiped-away, replays, and subscribers gained after publication. Do not scale to daily automation until the format is proven.

## Automation boundary
The existing MoneyPrinterTurbo installation and Life Is Beautiful configuration are separate and must remain untouched. This repository's current daily publisher is not approved as the new creative engine: its current renderer selects one Pixabay video and loops it, with a synthesized tone bed. Keep the existing main-branch workflow unchanged while the cinematic rebuild is developed on its own branch. Do not publish pilot renders publicly without explicit review.
