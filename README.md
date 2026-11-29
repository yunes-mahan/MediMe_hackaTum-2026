# MediMe

**Talk to AI patients like a real doctor, by voice, and get feedback like an OSCE examiner would give.**
Built at HackaTUM 2026.

Medical students learn a lot of medicine but get little practice talking to patients. Training with actors is
expensive and rare. MediMe gives every student a patient who is available any time, has a real personality,
hides things until you ask the right question and remembers their own medical past.

## Tested by a medical student

> ### ⭐ 9 / 10: passed with a score of 72
>
> Farzarm, a medical student, ran a full consultation with Thomas Brandt. MediMe graded it **72 (passed)**:
> key facts 88, checklist 57. Farzarm rated the app **9 out of 10**, was really happy with the feedback and
> said they **learned a lot** from it.

[![Thomas Brandt: consultation by a medical student](docs/images/video-brandt.jpg)](https://www.youtube.com/watch?v=AYysZ2tt9k8)

**Thomas Brandt**, 59, bus mechanic. Sarcastic and joking, plays the expert ("ChatGPT says it's a chest
infection") and is defensive about smoking. Underneath he is afraid it is lung cancer, like his father's.

**The feedback from that call.** It names what went well and what to do next time (for example, ask sensitively
about lung-cancer warning signs and summarise at the end), and checks every checklist item with a quote from
the conversation as evidence.

<img src="docs/images/brandt-feedback-doctor.png" alt="MediMe feedback for Thomas Brandt: score 72, what went well, next time, checklist" width="800">

## More patients, very different conversations

### Jonas Weber, 27: depression

[![Jonas Weber: a patient with depression](docs/images/video-weber.jpg)](https://www.youtube.com/watch?v=x5BZSwy_1fY)

**Low and ashamed, seems dismissive at first.** He only opens up when the interest feels genuine. Rushing or
reading out a checklist makes him close down.

### Aylin Demir, 31, and her daughter Lina (6 months): a worried mother

[![Aylin and Lina Demir: a worried mother](docs/images/video-demir.jpg)](https://www.youtube.com/watch?v=kT_CzdMKluM)

**A very worried mother with basic English.** She speaks in short sentences and slips into Turkish when
stressed. Lina's "cold" is severe RSV bronchiolitis, and the murmur and poor weight gain point to a heart defect
(VSD). In the call you can listen to Lina's lungs and heart.

## What it does

- **Read the patient file before the call**, like a real doctor: appointment slip, earlier letters, lab results,
  X-rays, CT scans and ECGs as real PDFs and images.
- **Talk to the patient by voice** in a live call. They answer in character, with their own accent, mood and
  language level, and show findings when you ask ("can I see your tongue?", "let me listen to your chest").
- **Patients keep secrets.** Every fact has a rule: told freely, only when asked, or only after trust. A patient
  who tells everything in the first minute teaches nothing.
- **A 3D avatar** (Thomas Brandt) whose lips follow his voice and whose face and hands show his mood: angry,
  shy, worried, relieved.
- **Clinical feedback** after the call: key facts found, Calgary-Cambridge checklist covered, the three most
  important things to improve. A score of 70 or more marks the patient as done.
- **Progress, practice and sharing**: see how your skills improve, practise single moments, share a call with a
  tutor for feedback or as an exam.

Ten fictional patients across internal medicine, paediatrics, psychiatry, neurology, surgery, gynaecology, emergency medicine and
general practice.

## How it works

```mermaid
flowchart LR
    G[(Neo4j<br>patient graph)] -->|once, before the call| P[Patient prompt<br>personality, facts,<br>disclosure rules]
    P --> V[OpenAI Realtime<br>voice over WebRTC]
    V <-->|live voice| S((Student))
    V -->|each answer| B[Body-language model<br>mood, gesture, face]
    B --> A[3D avatar<br>TalkingHead / three.js]
    V -->|transcript| F[Grading model<br>solution + checklist]
    G -.->|hidden solution| F
    F --> R[Score and feedback]
```

- **The patient is a knowledge graph.** Personality, languages, medical history, documents and facts with
  disclosure rules live in Neo4j. Before the call the graph becomes the patient prompt, so there are no lookups
  and no lag during the conversation.
- **Three models, three jobs.** One model talks, a small fast model picks the body language in parallel (so the
  voice is never delayed), and a separate grader scores the call. The voice model never sees the solution.
- **Lip sync in the browser.** The avatar's mouth is driven by analysing the live audio stream; no game engine,
  no video rendering.
- **Score computed in code.** The grader rates each checklist item and key fact with a quote as evidence; the
  score is calculated from those ratings, and items that do not apply to the case do not count against you.
- **Real-looking patient files.** An importer turns case packages into patients: it renders PDF reports, fixes
  dates on images and generates synthetic lung and heart sounds.

**Stack:** Next.js 16, TypeScript, Tailwind, shadcn/ui · FastAPI (Python 3.12) · Neo4j · OpenAI Realtime API,
gpt-4o-transcribe, gpt-4o-mini · TalkingHead (three.js) · Podman containers.

All patients are fictional. Everything runs locally (Neo4j, API and web in containers); only the AI models
come from the OpenAI API.

## A tour of the app

From the home page to the live call and progress; each slide shows for a few seconds, then the next one.

<img src="docs/images/medime-slideshow.gif" alt="Slideshow of MediMe: 1 Home, 2 Patients, 3 Patient details, 4 Patient file with the 2022 chest X-ray, 5 Waiting room, 6 Live call with Thomas Brandt as a 3D avatar, 7 Progress, 8 Tips" width="800">

1. **Home**: next patients, patients done, average score, what to work on next, recent conversations
2. **Patients**: filter by specialty and conversation type, difficulty, spoken languages, scores, add a patient, random patient
3. **Patient details**: appointment slip, hidden hint, patient file in folders (letters, labs, imaging, ECG), call in English or German
4. **Patient file**: real X-ray images with zoom and the PDF report; practise single moments by text or voice before the call
5. **Waiting room**: camera mirror and microphone test, record the call as video or audio, notes from the last visit
6. **Live call**: 3D avatar with lip sync, moods and gestures, sticky notes to tick off, the patient file one click away, recording
7. **Progress**: score over time, key facts found, patients done, what to work on next with a patient to practise it
8. **Tips**: communication skills videos from universities and medical educators; admins upload a video or add a YouTube link

## Run it

You need:

- [Podman](https://podman.io) with `podman compose` (or Docker with `docker compose`; the commands are the same)
- An OpenAI API key (voice, feedback and patient creation). It can also be added later in the app.

1. Get the code and create the settings file:

   ```bash
   git clone https://github.com/yunes-mahan/MediMe_hackaTum-2026.git
   cd MediMe_hackaTum-2026
   cp api/.env.example api/.env
   ```

2. Open `api/.env` and set at least:

   - `AUTH_SECRET` and `FILE_LINK_SECRET`: long random strings, e.g. from `openssl rand -hex 32`
   - `NEO4J_PASSWORD`: any password for the local database
   - `OPENAI_API_KEY`: your key (optional here; an admin can set it in the app under Manage → AI key)

3. Start everything (the first build takes a few minutes):

   ```bash
   podman compose up -d --build
   ```

   This starts Neo4j, runs the setup (database schema, the patients and their files) and starts the API and the web app.

4. Open <http://localhost:3000> and register. **The first account becomes admin.** Further accounts register as
   students or tutors.

5. Allow the microphone (and camera, if you like) when the browser asks, pick a patient and join the call.
   Headphones help.

Stop it with `podman compose down`. Your data stays in the volumes; `podman compose down -v` deletes it.

| Service | Address |
| --- | --- |
| Web app | <http://localhost:3000> |
| API (docs at `/docs`) | <http://localhost:8001> |
| Neo4j browser | <http://localhost:7474> |

### Demo data (optional)

For a presentation: graded calls over the last week (rising scores, three patients done), a tutor review on
one call and a student's call waiting in your Reviews. The calls are scripted and graded by the real feedback
model, so the OpenAI key must be set.

```bash
podman compose exec api python scripts/demo_data.py --email you@example.org
podman compose exec api python scripts/demo_data.py --remove     # delete it again
```

### Development

- API: `cd api && uv sync && uv run pytest`
- Web: `cd web && pnpm install && pnpm dev`
- More: `docs/containers.md`, `docs/ai-models.md`, `docs/patient-images.md`

## Structure

- `api/`: FastAPI backend; the patients live in a Neo4j graph (story facts with disclosure rules, records, solution, checklist)
- `api/app/graph/seed/`: the patients and their media
- `api/scripts/`: setup, demo data, patient package import
- `web/`: Next.js frontend
- `openspec/`: planned and finished changes
- `docs/`: notes

## The whole picture

Everything in one chart: how patients get into MediMe, what a student does before, during and after the call,
and where each AI model comes in.

```mermaid
flowchart TB
    %% ---------- Content ----------
    subgraph CONTENT["🛠️ Content: admins and setup"]
        direction TB
        PKG["Patient packages<br>(letters, labs, scans)"] --> IMP["Importer<br>PDF reports, image dates,<br>lung and heart sounds"]
        IMP --> SEED["Seed cases<br>(JSON + media)"]
        ADD["Add a patient<br>from text, voice, file<br>or web search"] --> DRAFT["Draft patient<br>🤖 extraction model"]
        DRAFT --> CHECK{"Admin checks<br>the draft"}
        EDIT["Patient editor<br>personality, voice, accent, languages,<br>facts + disclosure rules, records,<br>solution, checklist, 3D avatar"]
        VID["Tips<br>upload a video or<br>add a YouTube link"]
    end

    SEED -->|setup| GRAPH
    CHECK -->|publish| GRAPH
    EDIT --> GRAPH
    VID --> GRAPH

    GRAPH[("🕸️ Neo4j knowledge graph<br>specialties · patients · communication tasks<br>facts with disclosure rules · records and files<br>hidden solution · weighted checklist<br>users · sessions · feedback")]

    %% ---------- Before the call ----------
    subgraph BEFORE["📋 Before the call: student"]
        direction TB
        HOME["Home<br>next patients, progress"] --> LIST["Patients<br>filter by specialty and<br>conversation, or random"]
        LIST --> CHART["Patient details<br>appointment slip, hint,<br>patient file in folders:<br>letters, labs, X-ray, CT, ECG"]
        CHART --> PRAC["Practise first<br>single moments,<br>answer by text or voice<br>🤖 short feedback"]
        CHART --> WAIT["Waiting room<br>camera and microphone test,<br>record video or audio,<br>notes from the last visit"]
    end

    GRAPH -->|chart without<br>the solution| CHART

    %% ---------- The call ----------
    subgraph CALL["📞 Live call"]
        direction TB
        PROMPT["Patient prompt, built once<br>personality, medical past,<br>facts + disclosure rules<br>(never the solution)"] --> RT["🤖 OpenAI Realtime<br>patient voice over WebRTC"]
        RT <-->|live voice| STU(("🧑‍⚕️ Student"))
        RT -->|each answer| BL["🤖 Body-language model<br>mood, gesture, face"]
        BL --> AV["3D avatar<br>TalkingHead / three.js<br>lip sync from the audio"]
        RT --> FIND["Findings on request<br>images, lung and heart sounds"]
        STU --> TOOLS["Sticky notes · patient file ·<br>recording in the browser"]
        RT --> TR["🤖 Transcript<br>both sides"]
    end

    WAIT --> PROMPT
    GRAPH -->|read once,<br>no lookups during the call| PROMPT

    %% ---------- After the call ----------
    subgraph AFTER["📊 After the call"]
        direction TB
        GRADE["🤖 Grader<br>every key fact and checklist item<br>rated with a quote as evidence"] --> SCORE["Score in code<br>50 % key facts + 50 % checklist<br>not applicable items skipped"]
        SCORE --> FB["Feedback<br>what went well,<br>3 things to improve,<br>clinical first"]
        SCORE -->|70 or more| DONE["✅ Patient done<br>saved in the graph"]
        FB --> PROG["Progress<br>score over time,<br>skill to work on next,<br>a patient to practise it"]
        FB --> HIST["History<br>recording, transcript,<br>visit results unlocked"]
        HIST --> SHARE["Share with a tutor<br>for feedback or as an exam"]
        SHARE --> REV["Tutor reviews<br>🔔 notification to the student"]
    end

    TR --> GRADE
    GRAPH -->|hidden solution<br>+ checklist| GRADE

    %% ---------- Running it ----------
    AFTER ~~~ RUN
    subgraph RUN["🐳 Runs locally with Podman"]
        direction LR
        C1["neo4j"] ~~~ C2["setup"] ~~~ C3["api<br>FastAPI"] ~~~ C4["web<br>Next.js"]
    end
```

## Presentation

The slides from our HackaTUM pitch: [presentation/MediMe_Camera_Ready.pptx](presentation/MediMe_Camera_Ready.pptx)
