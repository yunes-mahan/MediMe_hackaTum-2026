## Why

A talking face makes the consultation feel real: students should see the patient's mouth, mood and hands
react to what they say, at least for one patient first (Thomas Brandt).

## What Changes

- A case can be shown as a 3D avatar in the call (simulation setting `avatar`; Manage → simulation:
  "Shown in the call as"). Brandt uses it; everyone else keeps the portrait.
- Browser only (TalkingHead on three.js, MIT): no extra server, works on a Mac.
- Mouth: lip sync from the patient's live voice (the WebRTC stream through an analyser, mouth shapes per
  frame). Blinking, breathing, eye contact and hand movement while talking run on their own.
- Mood, hand gesture and facial reaction per answer: a small text model chooses them from what the patient
  says and what the doctor said (`POST /patient-sessions/{id}/body-language`), in parallel with the voice, so
  answers are not delayed. A tool call in the voice model was tried and dropped: it was ignored unless forced,
  and when forced it delayed every answer and broke the allowed values.
- Brandt's look: the Avatar SDK example model (non-commercial), recoloured (grey hair, stubble, weathered skin,
  navy shirt without logo). Replaceable per avatar folder.

## Impact

Schema (simulation.avatar, chart.avatar), case repository, body-language service and route, call hook, call
view, avatar component, admin simulation form. New dependencies: @met4citizen/talkinghead, three.
