# Andaaz Se

A private family cookbook that turns short cooking videos into editable recipes. Review the original speech, jump to the video, confirm uncertain amounts, then cook step by step or print a PDF.

![Illustrative carrot halwa](frontend/public/halwa.webp)

## Try it locally

Use Node 22.12+ and Python 3.12+. Run these from the project root in separate terminals. The first command group alone runs the illustrated sample. The sample contains handwritten example data and no video evidence.

```sh
cd frontend
npm ci
npm run dev
```

Open http://localhost:5173 and select **Try a sample**. Change the ghee quantity, save, then select **JSON**, **Print / PDF** or **Start cooking**. The sample is saved in that browser only.

For the API, install FFmpeg with ffprobe and libx264. On Windows PowerShell run the following.

```powershell
python -m venv .venv
.venv/Scripts/python -m pip install -r backend/requirements.txt
$env:LOCAL_ONLY="1"
Set-Location backend
../.venv/Scripts/python -m uvicorn main:app --host 127.0.0.1 --no-access-log
```

Local mode uses a single SQLite owner. Keep the API on loopback. The API refuses processing without an AWS bucket. For real processing use [AWS deployment](AWS-SETUP.md), or use a development bucket with the same region, lifecycle, permissions and CORS for http://localhost:5173. Set AWS_REGION, AWS_PROFILE, RECIPE_BUCKET and MODEL_ID in both terminals, authenticate the AWS profile with temporary credentials and start `python worker.py` from backend in the same environment and directory. The local worker polls SQLite. Never point local mode at a production bucket or table.

With Docker Compose, copy .env.example to .env and set a development profile and bucket. Set HOME to the directory containing .aws, then run `docker compose up --build` for the API and worker. Start Vite separately. Use a profile that works inside a read-only Linux mount.

## Architecture

- React, Vite, TypeScript, TanStack Query and Motion. Hash routes allow direct links through static CloudFront hosting. The CSS includes print and reduced-motion styles.
- Cognito invite-only login and API Gateway JWT validation protect a FastAPI Lambda. The API gets the owner from the verified gateway event. Keep Lambda private.
- The browser sends an MP4/MOV directly to a private S3 temporary key using a ten-minute signed PUT bound to MIME and length. The API checks ownership and probes the uploaded bytes before copying them into a worker-only path.
- DynamoDB stores jobs and current recipe versions. Conditional writes prevent stale saves and duplicate claims. SQS delivers IDs to a Fargate worker with no inbound ports. One task processes one job at a time.
- FFmpeg normalizes the clip, Amazon Transcribe provides word timestamps, and the worker samples timestamped candidates roughly four times per second. OpenCV selects frames locally. Bedrock receives batches of up to eight selected images with timestamped speech within three seconds of each image. Four named Strands agents handle translation, visual interpretation, synthesis and review. Timestamps are assigned from the transcript and decoded frames. Model-generated observations still require human review.
- The validator checks reference IDs, orders steps and accepts only a restricted set of spoken numeric quantities with matching ingredient text and speech confidence. It deliberately underreports some quantities, especially translated ones. An observed label indicates a transcript match, not an independent guarantee. Keep recordings with multiple ingredients per phrase under close review.
- Edited fields are versioned against the latest draft. The app keeps unsaved changes in tab storage. Saving updates the current recipe while preserving source evidence. JSON downloads include the transcript and observations. PDF uses the browser print dialog. Treat exports as private.

## Strands agents

The worker creates a fresh Strands Agent with the configured Bedrock model for each invocation. It orchestrates the roles in order, with typed outputs and a three-call guard per invocation. The model has no application tools for changing files, permissions or saved recipes.

| Agent | Input | Result |
| --- | --- | --- |
| SpeechAgent | Timestamped utterances from Transcribe when available | English translations linked to the original speech |
| VisualAgent | Up to eight OpenCV-selected JPEGs and nearby utterances | Frame-indexed observations including visible actions, cues and uncertainty |
| RecipeAgent | Chronologically merged speech and visual evidence | Structured ingredients and steps with source references |
| ValidationAgent | Draft after deterministic checks plus original evidence | Questions about unsupported, contradictory or ambiguous ingredients and steps |

The worker rejects duplicate or out-of-range visual references and invalid review targets. Each finding must cite an existing source attached to its target and may link additional conflicting evidence. The validation agent can reduce confidence or remove a disputed quantity. It cannot supply a replacement amount, mark a quantity confirmed or rewrite evidence. Findings appear in the review editor until the user saves. Review them before saving. The model can miss problems, so human verification remains necessary.

The visual agent replaces the direct Bedrock call and uses a separate cache namespace. The validation pass adds Bedrock usage. Rebuild the worker and frontend together. Existing saved recipes are not reprocessed.

## OpenCV frame selection

FFmpeg preserves presentation timestamps from the normalized video. The worker analyzes smaller copies of candidate images with headless OpenCV, keeping the original JPEGs for inference.

- Color histogram distance and pixel changes identify likely cuts. Selection favors a clear frame just inside each scene.
- Pyramidal Lucas–Kanade optical flow follows corners between consecutive candidates. A forward–backward check rejects unreliable matches. Broad camera translation is discounted when features span the image. Pixel changes help when there are few corners.
- Motion, sharpness and nearby speech influence ranking. The selector suppresses near-duplicates, keeps coverage of quiet stretches when the budget permits and sends at most 150 frames per clip. Batch caches depend on image bytes and timestamps.
- These are visual heuristics. Fast gestures between samples, fades, camera shake and rapid edits can still lead to missed or redundant frames. Motion scores do not identify ingredients or measure quantities.

Rebuild the worker image to apply changes. No new AWS services or permissions are required.

## API

All paths below require the owner's Cognito ID token in deployment.

| Method and path | Result |
| --- | --- |
| POST /jobs | Create a consented upload with language, size and MIME |
| POST /jobs/{id}/start | Validate, enqueue or retry a failed attempt |
| GET /jobs | Owner's recipes and active jobs |
| GET /jobs/{id} | Stage, error or recipe with temporary video URL |
| GET /jobs/{id}/recipe or /export | Current recipe JSON |
| PATCH /jobs/{id}/answers | Save title, ingredients and steps against version |
| DELETE /jobs/{id} | Cancel work, erase objects and delete metadata |

## Checks

```sh
cd frontend
npm ci
npm run build
cd ../backend
python -m pip install -r requirements.txt pytest httpx
python -m pytest -q
cd ..
cfn-lint infra/build.yml infra/stack.yml
bash -n infra/deploy.sh
```

The integration test generates a 31-second clip, uses real FFmpeg, FFprobe, FastAPI, SQLite and the worker, and exercises all four Strands agents with simulated storage, transcription and Bedrock responses. It does not measure AI accuracy. Use [the release checklist](AWS-SETUP.md#release-checks) before sharing a deployment.

## Scope

Designed for a small invited family. No public registration or sharing. The recipe is in English with original speech and translations. No automatic serving scaling, timer inference, full revision history or offline transcription. Sign in again when the token expires. Refresh to renew an expired playback URL. Use H.264 MP4 for broad browser preview support. Long or complex clips may need trimming if they exceed the model response limit, worker timeout or DynamoDB size guard.
