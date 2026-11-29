# MediMe

Communication training for medical students: talk to AI patients by video call,
as a doctor would, and get feedback. Built at HackaTUM 2026.

- Read the patient file before the call (appointment slip, earlier letters, scans).
- Talk to the patient by voice. They answer in character, show findings when
  you ask ("can I see your tongue?") and only tell some things once they trust you.
- Get feedback against the case's checklist and solution. A score of 70 or more
  marks the patient as done. Progress shows how you improve over time.
- Practise single moments, share a conversation with a tutor for feedback or as
  an exam, watch tip videos.

All patients are fictional. Runs fully local (Neo4j, API and web in containers);
only the AI models come from the OpenAI API.

## Patient personalities

Six patients, six very different conversations.

| Patient | Personality | Video |
| --- | --- | --- |
| **Thomas Brandt**, 59, bus mechanic | Sarcastic and joking, plays the expert ("ChatGPT says it's a chest infection"), defensive about smoking. Underneath he is afraid it is lung cancer, like his father's. | [![Thomas Brandt video](https://img.youtube.com/vi/AYysZ2tt9k8/mqdefault.jpg)](https://www.youtube.com/watch?v=AYysZ2tt9k8)<br>[Feedback below](#example-feedback-thomas-brandt) |
| **Mehmet Yilmaz**, 52, truck driver | Friendly, jokes to cover his nerves, "never sick". Keeps quiet about falling asleep at the wheel and fears for his licence. | <!-- VIDEO --> _Video coming soon_ |
| **Dieter Krause**, 52, bus driver | Expects a sermon and pushes back. Opens up when you ask instead of lecture (motivational interviewing). | <!-- VIDEO --> _Video coming soon_ |
| **Emily Carter**, 34, marketing manager on a trip | In severe pain and frightened, speaks English only. Needs calm, quick and clear questions. | <!-- VIDEO --> _Video coming soon_ |
| **Jonas Weber**, 27, student | Low and ashamed, seems dismissive at first. Only opens up when the interest feels genuine. | [![Jonas Weber video](https://img.youtube.com/vi/x5BZSwy_1fY/mqdefault.jpg)](https://www.youtube.com/watch?v=x5BZSwy_1fY) |
| **Aylin Demir**, 31, shop assistant, with her daughter **Lina** (6 months) | Very worried mother with basic English; short sentences, slips into Turkish when stressed. Lina's "cold" is severe RSV bronchiolitis, and the murmur and poor weight gain point to a heart defect (VSD). | [![Aylin and Lina Demir video](https://img.youtube.com/vi/kT_CzdMKluM/mqdefault.jpg)](https://www.youtube.com/watch?v=kT_CzdMKluM) |

### Example feedback: Thomas Brandt

After the conversation in the video above, held by the medical doctor Farzarm, MediMe scored it 72 ("Geschafft", passed:
checklist 57, key facts 88). The feedback names what went well, what to do next time (for example, ask
sensitively about lung-cancer warning signs and summarise at the end) and checks each checklist item with a quote
from the conversation.

<img src="docs/images/brandt-feedback-doctor.png" alt="MediMe feedback for Thomas Brandt: score 72, what went well, next time, checklist" width="700">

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
