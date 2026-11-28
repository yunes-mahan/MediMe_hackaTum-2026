## Why

Good teaching videos on patient communication already exist on YouTube.
Admins should link them instead of re-uploading, and choose which one new
students see first.

## What Changes

- Tip videos can be YouTube links (watch, youtu.be, shorts, embed). They play
  in a privacy-enhanced embed (youtube-nocookie.com) only after Play; the
  preview is YouTube's thumbnail. Nothing is uploaded.
- An admin can show one video on the home page ("Start here"); the newest is
  used when none is chosen. Students can close it; a newly chosen video shows
  again. No autoplay: a large video on the first screen would push the
  patients down.
- Setup adds the example video "Communication Skills: A Patient-Centered
  Approach" once and shows it on the home page if nothing else is.

## Impact

API: Video `source`, `youtube_id`, `featured`; `POST /admin/videos/youtube`,
`POST /admin/videos/{id}/featured`; play returns the embed link. Web: video
card, Start here, shelf and admin video page.
