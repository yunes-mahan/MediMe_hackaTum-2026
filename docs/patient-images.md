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

### illustrations/consultation.webp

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
