# Don't Get Left Behind — AI for Everyday People

A focused 30-day audience-growth experiment for the existing Don't Get Left Behind YouTube channel.

## Goal
Earn viewers and subscribers by solving concrete everyday problems with clear, original AI demonstrations. Prioritise viewer satisfaction, returning viewers and repeatable formats over upload volume.

## Guardrails
- This project is isolated from Paprika and Life Is Beautiful.
- Do not edit the Paprika LinkedIn/YouTube workflow or shared secrets.
- Do not call Metricool.
- Do not enable automatic public publishing.
- First upload stays **private** until the channel owner explicitly approves public release.
- Use only original narration, screen demonstrations and properly licensed assets.
- Verify every tool feature and price immediately before recording; products change.

## First experiment
Episode 001: **ChatGPT for Beginners: 7 Things You Can Do Today**
- Target duration: 5:30–6:00
- Format: warm, friendly mature female narration + realistic 3D animated female presenter + genuine screen demonstrations
- Language: English
- Audience: non-technical adults, with examples accessible to European viewers
- Supporting Shorts: three original clips, each with a self-contained payoff

## 30-day publishing test
- 4 long-form videos
- 12 Shorts
- One clear audience promise and consistent visual identity
- Review results weekly; do not assume a daily upload cadence is required.

## Growth principles
YouTube describes recommendation performance in terms of appeal, engagement and satisfaction. Titles/thumbnails must accurately promise the video; the opening should deliver immediately. Shorts distribution is personalised and responds to whether viewers choose to watch and continue watching. Original content is prioritised over repetitive reuploads.

Official guidance:
- https://support.google.com/youtube/answer/16559650
- https://support.google.com/youtube/answer/12340300
- https://support.google.com/youtube/answer/11914225
- https://support.google.com/youtube/answer/12942217
- https://support.google.com/youtube/blog/470890423/prioritizing-original-content-on-

## Repository map
- `content/episode-001.md`: first long-form script and packaging.
- `content/shorts-001.md`: three companion Shorts scripts.
- `docs/30-day-growth-plan.md`: release sequence and measurement plan.
- `.github/workflows/content-pack.yml`: manual packaging/check workflow; it does not upload or publish.

## Required secrets and integrations
No API keys are stored in this repository. Before connecting any publishing service, configure a dedicated DGLB credential with the minimum permissions and keep it separate from Paprika's credentials. The existing Brightbean DGLB credential is not exposed to this GitHub integration, so this repository does not attempt to call Brightbean.

## Success criteria
Evaluate the first 30 days against channel baseline and traffic source:
- Impressions and Home/Suggested CTR for long-form videos
- First 30-second retention and average percentage viewed
- Shorts "viewed vs swiped away", average view duration and average percentage viewed
- Returning viewers
- Subscribers gained per 1,000 views
- Comments that reveal unanswered beginner questions

Do not promise a subscriber count or treat one video as statistically conclusive.

## Publishing safety status (2027-01-02)

YouTube uploads are currently **disabled** in this repository. The former
`scripts/publish_youtube.py` implementation was misrouted: it generated The
Calm Life nature content, read a queue containing Calm Life items, and allowed
public uploads (including automatic evergreen queue refill). It has been
replaced with a fail-closed safety shim that exits before making any network
request or upload.

The former queue has been preserved at
`archive/legacy-calm-life-queue-2027-01-02.json`; the active `queue.json` is
empty. Do not restore or execute the archived queue.

The only enabled workflow documented here is the manually triggered
`DGLB Content Pack` workflow. It validates and packages DGLB scripts; it does
not connect to YouTube, upload, schedule, or publish. Any future YouTube
publisher must be rebuilt specifically for DGLB and must upload as **private
only**, with no public default, no automatic queue refill, and an explicit
owner-controlled approval step before any public release.
