# PatraPilot

PatraPilot is an independent preparation tool for Indian passport applications. It helps organize a case, compare details across documents, and surface a checklist grounded in published Passport Seva sources.

## Public preview

The [temporary live preview](https://nelson-queens-provisions-talented.trycloudflare.com) uses one fabricated example. It is available while the temporary tunnel is running. [View the preview source](public-demo/index.html). The preview has no upload control, free-text field, account, analytics, or model connection. Its small Python server exposes only fixed read-only routes for the fictional case, checklist, and three preset answers; it stores no data and rejects all write methods. The browser sends no user-entered data.

To run the preview locally, use `python public-demo/server.py` and open `http://127.0.0.1:8765`.

## Run the application locally

The complete application source is included. To run it on your own machine:

1. Install Python 3.11 or newer and Node.js 20 or newer.
2. Install the Python dependencies with `python -m pip install -r requirements.txt`.
3. Build the frontend with `npm --prefix frontend ci` and `npm --prefix frontend run build`.
4. Start the API with `python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000`.
5. Open `http://127.0.0.1:8000`.

The API defaults to deterministic, source-linked consultation. Hosted model providers are opt-in and require explicit environment configuration. This repository does not include provider credentials.

The full local app offers an optional 1–5 star rating after a reply. It stores only the selected number with that local case and asks for no written feedback. The public preview does not collect or save ratings.

## Scope and data

The application covers selected domestic fresh and reissue paths. It does not replace Passport Seva, an APO/RPO decision, or legal advice. Requirements can change; check the linked official source for the current rule and confirm unusual circumstances with Passport Seva.

A local installation accepts uploaded documents and stores case data in SQLite on the host you configure. Review the privacy and security needs of your deployment before exposing the full application to other people. The public preview does not process documents or collect case details.

## Evidence

The verified source slice and its limits are described in [research/source_evidence.md](research/source_evidence.md). Machine-readable source references are in [knowledge/sources.json](knowledge/sources.json). Official sources are linked there and in the application.

