# The Last Morning of Meskel

A cinematic short about **Mimi**, a brown-and-white calf, and **Mama**, his mother, in the Gurage highlands of Ethiopia. Meskel arrives. The village celebrates. One shelter is left empty.

This repository is the whole production: a 24-scene storyboard website, a 10-scene Python film pipeline, character stills, Amharic voice-over, and a 1920×1080 landscape master.

The current voiced cut is about **70 seconds**. Speech is Amharic. On-screen subtitles are English only. Scene length follows the spoken line, so the next shot starts when narration ends.

This is a fictional family's custom. It does not represent all Gurage people or all Meskel celebrations. Created with AI.

---

## What you get

| Piece | What it is |
| --- | --- |
| Storyboard site | Vite + React screening room for all 24 frames, character references, and the assembled film |
| Film pipeline | Python CLI that validates the storyboard, generates Amharic VO, optional character animation, English captions, and the H.264 master |
| Current cut | `public/videos/meskel-amharic.mp4` — landscape 16:9, Amharic narration, English subtitles, music |

The website never receives API keys. Keys stay in a local `.env` file used only by the Python pipeline.

---

## Quick start

You need **Python 3.12+**, **Node.js 20+**, and PowerShell (or a Unix shell).

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
npm install
```

On macOS or Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
test -f .env || cp .env.example .env
npm install
```

Watch the storyboard and the current film:

```powershell
npm run dev
```

Open [http://127.0.0.1:3000](http://127.0.0.1:3000). The voiced film is on the screening page.

`.venv`, `.env`, and `node_modules` stay on your machine. They are gitignored and must not be committed.

---

## Secrets

Copy `.env.example` to `.env` and fill in only what you need:

```
ADDIS_API_KEY=          # Amharic TTS (Addis Voices 2)
GEMINI_API_KEY=         # Gemini Omni image-to-video and Gemini TTS fallback
```

| Key | Used for | Required to watch the site? |
| --- | --- | --- |
| `ADDIS_API_KEY` | Preferred Amharic narration | No |
| `GEMINI_API_KEY` | Character animation + TTS fallback | No |

Do not add these keys to GitHub, Vercel, or any frontend environment variable.

Addis Voices 2 is billed by generated audio duration (list price 5 ETB per minute). Gemini Omni image-to-video is billed by Google. The pipeline will not call a paid API unless you pass `--approve-cost`.

---

## Story and structure

Two timelines live in this repo on purpose:

1. **Website bible** — `src/data/storyboard.ts` — 24 still frames across five acts, from birth to Meskel night.
2. **Film bible** — `storyboard.json` — 10 production scenes the pipeline actually renders.

The film follows Mimi from a first morning beside Mama, through play and village life, to the last morning he does not understand, an empty shelter, and a celebration that leaves one story unheard.

---

## Project layout

```
the-last-morning/
├── src/                     Storyboard website (Vite + React)
│   ├── data/storyboard.ts   24-scene website bible
│   └── assets/images/       Website stills and character refs
├── pipeline/                Film production CLI
├── storyboard.json          10-scene film bible
├── schema/                  Storyboard JSON schema
├── config.yaml              Providers, voice, video, assembly
├── assets/
│   ├── characters/          Pipeline character references
│   ├── keyframes/           One still per film scene
│   ├── audio/               Amharic scene WAVs (local, gitignored)
│   ├── music/               Fallback score
│   ├── subtitles/           English SRT/ASS used in the master
│   └── video_generated/     Gemini Omni clips (local)
├── public/videos/           Site copy of the landscape film
├── outputs/                 Local 1920×1080 master
├── tests/                   Pipeline unit tests
└── .env.example             Key names only
```

---

## Website

```powershell
npm run dev      # http://127.0.0.1:3000
npm run lint     # TypeScript check
npm run build    # Production static build
```

The site plays `public/videos/meskel-amharic.mp4` when that file exists. English captions can be downloaded from `/subtitles/meskel.srt`.

If you publish this folder as the GitHub repository root, set the Vercel **Root Directory** to `.` (the default). Do not point Vercel at a nested folder, and do not upload API keys.

---

## Film pipeline

Activate the venv first, then run commands from this folder:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pipeline.script validate
```

### Full production

```powershell
python -m pipeline.script run --approve-cost --aspect horizontal
```

That validates the storyboard, generates missing Amharic audio, music, character clips, English subtitles, and the landscape master.

### Stage by stage

```powershell
python -m pipeline.script validate
python -m pipeline.script probe-tts --approve-cost
python -m pipeline.script probe-video --scene scene_01 --approve-cost
python -m pipeline.script narration --approve-cost
python -m pipeline.script music
python -m pipeline.script videos --approve-cost
python -m pipeline.script shots --require-generated-video
python -m pipeline.script subtitles
python -m pipeline.script assemble --aspect horizontal
```

| Command | Purpose |
| --- | --- |
| `validate` | Check `storyboard.json` against the schema |
| `status` | Print each scene title and duration |
| `probe-tts` | Short paid Amharic sample from Addis, then Gemini fallback |
| `probe-video` | One paid Gemini Omni image-to-video test |
| `narration` | Amharic voice-over (`am-hamen`, Addis first) |
| `narration --list-voices` | List Addis Amharic voices |
| `music` | Local fallback score |
| `videos` | Gemini Omni character animation |
| `shots --require-generated-video` | Normalize Omni clips to 1920×1080 |
| `subtitles` | English on-screen captions timed to speech |
| `assemble --aspect horizontal` | Mix VO, music, picture, captions |
| `assemble --allow-still-preview` | Review draft over stills (not character animation) |
| `run` | All of the above |
| `clean` | Remove generated mixes, outputs, and cache (not source stills) |

`--approve-cost` is required before paid Addis TTS, Gemini TTS, or Gemini Omni calls. Valid files are reused from the local cache and are not regenerated.

### Outputs

| File | Role |
| --- | --- |
| `outputs/meskel_horizontal.mp4` | 1920×1080 YouTube-style master, 24 fps, H.264 + AAC |
| `outputs/meskel_vertical.mp4` | Optional 1080×1920 cut (`--aspect vertical` or `both`) |
| `public/videos/meskel-amharic.mp4` | Copy the website plays |

### Narration

- Provider: **Addis Voices 2**, voice `am-hamen`, language `am`
- Fallback: Gemini 3.8 Flash TTS (`Kore`) if Addis is unavailable
- Pace: `speaking_pace: 0.8` in `config.yaml` — slower than the raw Addis default
- After speech is written, each scene duration is fitted to the WAV so the cut does not wait on silence
- On-screen text stays English even though the voice is Amharic

### Character animation (Gemini Omni)

Character motion comes from **Gemini Omni Flash** (`gemini-omni-1.2-flash`) through the Gemini Interactions API. Veo 3.1 preview models were shut down on 22 October 2026 and are not used.

- Clip length: 3–15 seconds (storyboard durations are mapped into that range)
- Native request: **720p 16:9** (Omni 1080p is an upscale and large payloads fail)
- Finish: FFmpeg scales to **1920×1080** and trims or freeze-pads to the scene length
- Cache: `assets/video_generated/scene_XX.mp4` is reused when prompt, keyframe, and duration are unchanged

If Omni returns `RESOURCE_EXHAUSTED`, wait and retry **one job at a time**. Overlapping probes consume quota without producing clips.

You can drop an external MP4 into `assets/video_generated/` instead. The pipeline will normalize that file and skip Omni for that scene.

`--allow-still-preview` is a camera move over the keyframe. It is a review draft, not the finished character-animation film.

### Tests

```powershell
python -m pytest -q
```

---

## Configuration

`config.yaml` is the production switchboard:

- `providers.narration`: `addis`
- `narration.fallback`: `gemini`
- `narration.voice_id`: `am-hamen`
- `narration.speaking_pace`: `0.8`
- `providers.video`: `gemini_omni`
- `video.model`: `gemini-omni-1.2-flash`
- `video.resolution`: `720p`
- `subtitles.language`: `en`

Edit `storyboard.json` to change film scene text, duration, or motion prompts. Edit `src/data/storyboard.ts` to change the 24-scene website.

---

## Cultural and disclosure notes

Include these with any public screening or upload:

- Created with AI.
- This is a fictional family's custom and does not represent all Gurage people or all Meskel celebrations.
- The implied Meskel feast is told through absence, not graphic violence.

---

## License and local files

Source stills, character refs, and the storyboard text are part of this project. Generated voice, Omni clips, and the assembled master may live only on your machine if they are gitignored.

Do not publish:

- `.env`
- `.venv`
- `node_modules`
- pipeline cache (`.pipeline-cache.json`, `runs.jsonl`)
