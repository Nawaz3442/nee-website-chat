# Nee | Personal AI and Website Chat

TwinBot is a full-stack personal AI chatbot that learns **how you interact with people**—combining your persona rules, real chat examples (few-shot style matching), and your own knowledge base (hybrid RAG)—and exposes both a **Web Chat UI** and an **App-ready REST/SSE API + embeddable widget**.

## Features

- **Persona & Voice Studio**: Define your identity, bio, speaking tone, boundaries, and greeting.
- **Real Chat Example Learning + Transcript Importer**: Add `Person -> Your Reply` pairs manually or import WhatsApp exports, `Speaker: message` transcripts, or JSON chat logs.
- **Hybrid Knowledge Base (RAG)**: Paste notes or upload `.txt`, `.md`, `.json`, `.csv` files. Chunks and ranks using BM25 + semantic embeddings (when a live API key is configured).
- **Multi-Provider LLM Engine**:
  - **Apple Intelligence** on supported Macs (on-device; no key)
  - **Google Gemini** (`GEMINI_API_KEY`)
  - **OpenAI or Local Ollama** (`OPENAI_API_KEY` / `OPENAI_BASE_URL`)
  - **Built-in Demo Mode** (runs immediately with zero API keys so you can test the full workflow locally)
- **App Integration Ready**:
  - `POST /api/chat` and `POST /api/chat/stream` (SSE streaming)
  - Optional `BOT_API_KEY` protection (`X-API-Key` or `Authorization: Bearer ...`)
  - 1-line `<script src=".../widget.js">` embeddable chat widget
  - Interactive Swagger docs at `/docs`

## Quick Start

1. **Create your `.env` file** if you want to configure a hosted provider or change defaults:
   ```bash
   cp .env.example .env
   ```
   Edit `.env` and set either `GEMINI_API_KEY=...` or `OPENAI_API_KEY=...`.

2. **Start the server**:
   ```bash
   .venv/bin/python run.py
   ```

3. **Open the Web Studio**:
   - Studio & Chat UI: `http://127.0.0.1:8000`
   - API Docs (Swagger): `http://127.0.0.1:8000/docs`

## Running Tests

```bash
.venv/bin/pytest -v
```

## Ingesting Your Website Folder

```bash
.venv/bin/python -m scripts.ingest_site "/path/to/your-website-folder"
```

## Deploying Nee for Enigmatic Studios

1. Deploy the [`Dockerfile`](Dockerfile) as an HTTPS web service. [`render.yaml`](render.yaml) is a Render Blueprint for this service; [`railway.json`](railway.json) configures the same container on Railway. It does not use the private Studio database or require a data volume.
2. On the host, configure `DEFAULT_PROVIDER=gemini` and `GEMINI_API_KEY`, or `DEFAULT_PROVIDER=openai` and `OPENAI_API_KEY`. Set the key as a server secret and configure usage alerts or quotas with your provider. Apple Intelligence runs locally on supported Macs, not on these Linux hosts.
3. Set `PUBLIC_CHAT_ORIGINS=https://enigmaticstudios.com,https://www.enigmaticstudios.com`. To let Nee answer studio-specific questions, set `PUBLIC_CHAT_CONTEXT` to approved public facts (up to 4,000 characters). Do not upload your Studio data or use `BOT_API_KEY` for the public service.
4. In the Enigmatic Next.js project, set `NEXT_PUBLIC_NEE_CHAT_ORIGIN` to the service's HTTPS origin and redeploy the website. The widget is off until this value is set and only appears on the public `.com` site. For a website without the Next.js integration, use this embed instead:

   ```html
   <script src="https://YOUR-PUBLIC-CHAT-HOST/widget.js" data-bot-url="https://YOUR-PUBLIC-CHAT-HOST" data-public-chat="true" defer></script>
   ```

5. Verify `/api/health` on the service, then send a short test question from the actual website. If your site uses a Content Security Policy, permit the chat host for `script-src` and `connect-src`.

The public service does not store visitor conversations. Recent messages are held in the page and sent to the configured provider for follow-up replies. The server limits requests per IP and per worker; add edge rate limits if running multiple workers or replicas. Run the private Studio separately with `run.py` on localhost.
