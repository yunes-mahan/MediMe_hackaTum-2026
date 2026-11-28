# Patient portraits and illustrations

Illustrations of fictional people, generated locally with ComfyUI and
Flux2 Klein 4B (`flux2-klein-4b.safetensors`, text encoder `qwen_3_4b`,
VAE `flux2-vae`): BasicGuider, Flux2Scheduler, euler, 6 steps, 768 x 768
(illustrations as noted). Converted to WebP with
`cwebp -q 80 -resize 512 512` (portraits) and `cwebp -q 78` (illustrations,
welcome resized to 720 px wide).

A portrait is used when its case id is listed in `web/lib/portraits.ts`;
other patients show their initials. To add one: same style prompt, the
patient's look and mood from the case, save as `<case id>.webp`, list the id.

## Prompts

### patients/berger-brustenge.webp

Seed 11, 768 x 768.

> Modern editorial digital illustration, clean simple shapes, soft cel shading, subtle grain, muted warm palette, head and shoulders portrait, looking at the viewer, natural subtle expression, centered composition, solid pale sage green background, no text, a 58-year-old German man, warehouse manager, short grey hair, stocky build, slightly weathered face, navy fleece jacket over a checked shirt, playing it down but quietly worried, faint forced smile

### patients/carter-thunderclap-headache.webp

Seed 21, 768 x 768.

> Modern editorial digital illustration, clean simple shapes, soft cel shading, subtle grain, muted warm palette, head and shoulders portrait, looking at the viewer, natural subtle expression, centered composition, solid pale teal background, no text, a 34-year-old British woman on holiday, shoulder-length auburn hair, light freckles, mustard cardigan over a white t-shirt, in pain and anxious, fingertips pressed to her temple, eyes slightly narrowed

### patients/demir-pseudokrupp.webp

Seed 31, 768 x 768.

> Modern editorial digital illustration, clean simple shapes, soft cel shading, subtle grain, muted warm palette, head and shoulders portrait, looking at the viewer, natural subtle expression, centered composition, solid soft peach background, no text, a 31-year-old Turkish mother, long dark hair in a loose bun, tired eyes, burgundy knit sweater, holding her sleepy three-year-old son with dark curls against her shoulder, worried but gentle

### patients/hoffmann-cholezystektomie.webp

Seed 41, 768 x 768.

> Modern editorial digital illustration, clean simple shapes, soft cel shading, subtle grain, muted warm palette, head and shoulders portrait, looking at the viewer, natural subtle expression, centered composition, solid pale lavender background, no text, a 45-year-old German woman, primary school teacher, chin-length light brown hair, round glasses, soft blue blouse, nervous, hands folded, slight anxious smile

### patients/krause-diabetes-lebensstil.webp

Seed 152, 768 x 768.

> Modern editorial digital illustration, clean simple shapes, soft cel shading, subtle grain, muted warm palette, head and shoulders portrait, looking at the viewer, natural subtle expression, centered composition, solid pale butter yellow background, no text, a 52-year-old German bus driver, friendly round face, short dark blond hair with a receding hairline, light stubble, a bit overweight, dark blue polo shirt, sceptical raised eyebrow, slight frown, arms crossed

### patients/lang-befund-mammakarzinom.webp

Seed 61, 768 x 768.

> Modern editorial digital illustration, clean simple shapes, soft cel shading, subtle grain, muted warm palette, head and shoulders portrait, looking at the viewer, natural subtle expression, centered composition, solid pale dusty rose background, no text, a 49-year-old German woman, bank clerk, short dark blond bob, small pearl earrings, grey blazer over a cream top, tense and hopeful, lips pressed together

### patients/okafor-epilepsy-medication.webp

Seed 71, 768 x 768.

> Modern editorial digital illustration, clean simple shapes, soft cel shading, subtle grain, muted warm palette, head and shoulders portrait, looking at the viewer, natural subtle expression, centered composition, solid pale sky blue background, no text, a 41-year-old Black British man of Nigerian heritage, delivery driver, short black hair, neat short beard, green work jacket, guarded and a bit defensive, serious

### patients/weber-depression.webp

Seed 81, 768 x 768.

> Modern editorial digital illustration, clean simple shapes, soft cel shading, subtle grain, muted warm palette, head and shoulders portrait, looking at the viewer, natural subtle expression, centered composition, solid pale slate blue grey background, no text, a 27-year-old German man, software developer, messy brown hair, light stubble, tired eyes, dark grey hoodie, looking slightly down and away, withdrawn

### illustrations/consultation.webp (replaced by the MediMe brand image)

Seed 27, 1344 x 768.

> Modern editorial digital illustration, clean simple shapes, soft cel shading, subtle grain, warm muted palette with teal and coral accents, exactly two people seated facing each other across a small round table in a bright calm consultation room: on the left a young female doctor with a dark ponytail in a white coat with a stethoscope, leaning forward and listening, on the right an older man in a mustard sweater talking with an open hand gesture, a potted plant and a large window with soft daylight, cream wall, wide composition, both faces clearly visible, no glasses, no text

### illustrations/welcome.webp

Seed 9, 896 x 1152.

> Modern editorial digital illustration, clean simple shapes, soft cel shading, subtle grain, muted warm palette with teal accents. A stethoscope, a clipboard with a patient chart and two soft speech bubbles floating above a desk, calm and friendly, solid pale teal background, vertical composition, no text, no letters

## Scans and examination media (seed placeholders)

In `api/app/graph/seed/media/<case id>/`, copied into file storage by setup.
Admins replace them per patient under Manage → Patients → a patient →
"Images, scans and sounds".

- Scanned letters and the lab report (Hoffmann `ed-colic`, Krause
  `lab-6-months`, Okafor `first-seizure`): rendered from the record text with
  Pillow (fictional hospitals and doctors).
- Ultrasound (Hoffmann), mammogram (Lang), MRI (Okafor): Flux2 Klein 4B,
  seeds 3, 4, 6. The mammogram is weak; replace it with a real teaching image.
- Okafor tongue: Flux2 Klein illustration, seed 5. Krause feet: Flux2 Klein
  photo, seed 88. Photos of mouths came out unusable, so the tongue is drawn.
- Sounds (Demir cough and breathing, Berger heart): synthesised with ffmpeg
  (`aevalsrc`), clearly artificial. Replace with real recordings.

### patients/brandt-copd-smoker.webp

Seed 82, 768 x 768.

> Modern editorial digital illustration, clean simple shapes, soft cel shading, subtle grain, muted warm palette, head and shoulders portrait, looking at the viewer, natural subtle expression, centered composition, solid pale sky blue background, no text, a thin 59-year-old German man, bus mechanic, short grey hair, lined weathered face with a slightly ruddy complexion, grey stubble, navy work jacket over a checked shirt, gruff and tired, slightly irritated

### patients/yilmaz-oral-thrush.webp

Seed 92, 768 x 768.

> Modern editorial digital illustration, clean simple shapes, soft cel shading, subtle grain, muted warm palette, head and shoulders portrait, looking at the viewer, natural subtle expression, centered composition, solid pale sky blue background, no text, a heavy-set 52-year-old Turkish-German man, long-haul truck driver, short dark hair greying at the temples, dark moustache and short beard, round face, dark blue fleece jacket over a t-shirt, friendly half smile hiding some nerves

## Brand

`brand/medime-hero.webp` (home page) and `brand/medime-mark.png` (logo, browser icon in `app/icon.png`) come from the
user's image "MediMe Healthcare Consultation Branding.png"; the mark is cut out of it by colour.

## Imported patients (Brandt, Yilmaz)

Records, scans and examination photos of `brandt-copd-smoker` and `yilmaz-oral-thrush` come from the user's MediMe
patient packages (P002, P001). Clinical photos from Wikimedia Commons carry their author and licence in the media
description, shown under the image. Brandt's lung sound (`lungs.mp3`) is synthesized: quiet breath sounds, prolonged
expiration, a faint expiratory wheeze and a few soft inspiratory crackles.

### Aylin Demir (package P003)

The P003 package (infant Lina Hoffmann, mother Sarah) is mapped onto the existing patient Aylin Demir: she keeps
her personality, voice and portrait; her daughter is Lina Demir, her son Emir (3) is the older brother. Names are
replaced in all texts (`replace` in `api/scripts/patient-packages/demir.json`), repainted in the image headers
(`image_patches`), and the PDFs are generated from the renamed texts (`scans_from_text`). Lina's sounds:
`lung_sound.py out.wav infant` and `heart_sound.py out.wav 164`.

### Record documents

Every imported record has its full PDF report and all its images as attachments; the patient file shows them
first, the text version below.
