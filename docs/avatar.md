# 3D patient avatar

Thomas Brandt is shown in the call as a talking 3D person (TalkingHead on three.js, in the browser).

- **Mouth**: follows the patient's live voice (WebRTC stream -> analyser -> mouth shapes per frame), `web/lib/avatar.ts`.
- **Mood, gesture, face**: per answer, `POST /patient-sessions/{id}/body-language` asks a small text model
  (`OPENAI_MODEL_BODY_LANGUAGE`, default the feedback model) with the patient's words and the doctor's last words.
  It runs while the patient speaks, so answers are not delayed.
- **Moods** (`MOOD_FACES` in `web/lib/avatar.ts`): neutral, happy, relieved, irritated, angry, defensive,
  skeptical, shy, worried, sad, fear, pain, tired, disgust; each sets face shapes, gaze and head tilt. Try them in
  Manage → patient → simulation (avatar preview).
- **Idle life**: blinking, breathing, eye contact, hands while talking (TalkingHead).
- **Turn it on or off** per patient: Manage → patient → simulation → "Shown in the call as".
- **Add an avatar**: put `avatar.glb` (Ready Player Me / Avaturn / MPFB style: Mixamo skeleton, ARKit and
  Oculus viseme blend shapes) in `web/public/avatars/<name>/` and add it to `AVATARS` in `web/lib/avatar.ts`.
  Avaturn can make one from a photo; MPFB (Blender) is CC0 and parametric (age, build).
- **Brandt's model** is the Avatar SDK example from TalkingHead, for non-commercial use only; textures
  recoloured with `api/scripts/patient-packages/avatar_textures.py`. See `web/public/avatars/brandt/CREDITS.md`.
- **Check** the body language with real answers: `podman compose exec api python scripts/check_body_language.py`.

Not yet: the call recording shows the portrait, not the avatar.
