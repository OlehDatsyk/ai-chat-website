# 🤖 AI Chat Website

> **Live demo:** [ai-chat-website-rrna.onrender.com](https://ai-chat-website-rrna.onrender.com) · **Repository:** [OlehDatsyk/ai-chat-website](https://github.com/OlehDatsyk/ai-chat-website)
>
> Hosted on Render's free plan, so the first visit after a quiet spell can take up to a minute while the service wakes up.

A modern, production-ready, ChatGPT-style web application built with **Flask** and the **OpenAI Responses API**. Streaming responses, full conversation management, Markdown + syntax-highlighted rendering, dark/light themes, and a clean, extensible architecture - ready to open in Visual Studio Code and run in minutes.

![status](https://img.shields.io/badge/status-production--ready-brightgreen) ![python](https://img.shields.io/badge/python-3.12%2B-blue) ![license](https://img.shields.io/badge/license-MIT-lightgrey)

---

## Table of Contents

1. [Project Overview](#project-overview)
2. [Features](#features)
3. [Folder Structure](#folder-structure)
4. [Architecture](#architecture)
5. [Technology Stack](#technology-stack)
6. [Getting Started](#getting-started)
   - [Prerequisites](#prerequisites)
   - [Visual Studio Code Setup](#visual-studio-code-setup)
   - [1. Clone the repository](#1-clone-the-repository)
   - [2. Create a virtual environment](#2-create-a-virtual-environment)
   - [3. Install dependencies](#3-install-dependencies)
   - [4. Configure environment variables](#4-configure-environment-variables)
   - [5. Obtain an OpenAI API key](#5-obtain-an-openai-api-key)
   - [6. Run the application](#6-run-the-application)
7. [Usage Guide](#usage-guide)
8. [Keyboard Shortcuts](#keyboard-shortcuts)
9. [Common Errors & Troubleshooting](#common-errors--troubleshooting)
10. [Screenshots](#screenshots)
11. [Deployment Guide](#deployment-guide)
12. [Security Considerations](#security-considerations)
13. [Future Improvements](#future-improvements)
14. [Contributing](#contributing)
15. [License](#license)

---

## Project Overview

**AI Chat Website** is a full-stack reference implementation of an AI chat SaaS product. It demonstrates how to combine a lightweight Flask backend with the OpenAI **Responses API** to deliver a responsive, streaming chat experience - without a heavy frontend framework or a database server.

It is built to the standard expected of a production codebase:

- Clean, layered architecture (routes -> services -> persistence)
- Type-hinted, documented, PEP 8-compliant Python
- No hardcoded secrets - 100% environment-variable driven
- Structured logging and consistent error handling throughout
- A polished, accessible, responsive UI with dark/light themes

Use it as a starting point for your own AI product, a learning reference for the Responses API, or a portfolio piece.

## Features

### Interface
- Modern, ChatGPT-like two-pane layout (sidebar + chat window)
- **Streaming AI responses** rendered token-by-token in real time
- **Conversation history** - persisted to disk, listed in a searchable sidebar
- **Markdown rendering** for assistant responses (headings, lists, tables, links, images, blockquotes)
- **Syntax-highlighted code blocks** (client-side live highlighting + authoritative server-side Pygments rendering once a message finishes)
- **Copy message** and **copy code block** buttons
- **Regenerate response** for the last assistant message
- **Stop generation** mid-stream
- **Clear conversation** (with confirmation)
- **Rename conversation** (modal or inline double-click)
- Collapsible **sidebar** with conversation search
- **Auto-scroll** with a "jump to bottom" affordance when scrolled up
- Typing/streaming caret **animation**
- **Dark mode** / **light mode** with system-preference detection and persistence
- Fully **responsive** design with dedicated **mobile** sidebar drawer
- **Toast notifications** for success/error/info events
- **Loading spinner** for conversation switches
- **Keyboard shortcuts** (see [table below](#keyboard-shortcuts))
- Graceful **error handling** with an inline **Retry** action
- **Token usage** and **response time** displayed under every assistant message

### AI capabilities
- Built on the OpenAI **Responses API** (`client.responses.stream` / `client.responses.create`)
- Configurable **system prompt** per conversation
- Adjustable **temperature** and **model** per conversation, right from the header
- Full **conversation memory** - prior turns are sent as context on every request
- Real **token-by-token streaming** over Server-Sent Events (SSE)
- Optional **structured JSON output** mode (`json_mode`) for programmatic responses
- **Markdown-first** responses by default, enforced via the system prompt
- Context-window management via configurable history trimming
- Conversations **persist** across server restarts (JSON-file backed)

## Folder Structure

```
ai-chat-website/
├── README.md # You are here
├── LICENSE # MIT license
├── .gitignore
├── requirements.txt # Python dependencies
├── .env.example # Environment variable template
├── app.py # Flask entrypoint & API routes
├── config.py # Centralized, typed configuration
├── ai_service.py # OpenAI Responses API integration
├── conversation.py # Conversation persistence layer
├── utils.py # Logging, Markdown/Pygments, helpers
├── templates/
│   ├── index.html # Single-page app shell
│   └── components/
│       ├── sidebar.html # Conversation list partial
│       ├── chat_window.html # Header + message list + composer partial
│       └── modals.html # Dialogs, toasts, message <template>
├── static/
│   ├── css/
│   │   └── style.css # Full stylesheet (themes, layout, components)
│   ├── js/
│   │   ├── chat.js # App state, REST calls, SSE streaming, DOM wiring
│   │   ├── theme.js # Dark/light theme management
│   │   └── markdown.js # Client-side Markdown renderer + highlighter
│   └── images/
│       └── favicon.svg
└── data/
    └── conversations.json # Auto-created at runtime (gitignored)
```

## Architecture

The application follows a simple, explicit **layered architecture**:

```
┌─────────────────────────────────────────────────────────────┐
│  Browser (vanilla JS, no framework)                          │
│  chat.js  ──  theme.js  ──  markdown.js                      │
└───────────────▲────────────────────────────────┬─────────────┘
                 │ JSON / SSE (fetch)              │
┌───────────────┴────────────────────────────────▼─────────────┐
│  Flask routes  (app.py)                                       │
│  - request validation, SSE orchestration, error translation   │
└───────────────▲───────────────────────────────┬───────────────┘
                 │                                │
     ┌───────────┴───────────┐        ┌──────────▼───────────┐
     │  conversation.py       │        │  ai_service.py        │
     │  ConversationStore      │        │  OpenAI Responses API │
     │  (JSON-file persistence)│        │  wrapper (streaming)  │
     └───────────┬───────────┘        └──────────┬───────────┘
                 │                                │
        data/conversations.json          OpenAI API (network)

     config.py  - single source of truth for all environment config
     utils.py   - logging, Markdown/Pygments rendering, shared helpers
```

**Design principles applied:**

- **Single Responsibility** - each module owns exactly one concern (routing, persistence, AI integration, configuration, utilities).
- **Dependency Inversion** - `app.py` depends on the `ConversationStore` and `ai_service` *interfaces* (function/class contracts), not on OpenAI SDK internals or file-storage details. Swapping JSON storage for a real database, or swapping providers, only requires editing one file.
- **No hardcoded secrets** - everything flows through `config.py`, itself populated from environment variables via `python-dotenv`.
- **Fail loud, fail safe** - configuration problems are logged at startup and surfaced via `/api/health`; AI/network errors are caught, logged, and turned into clear, user-safe messages instead of stack traces.
- **Streaming-first** - chat responses are delivered over **Server-Sent Events**, giving a real-time typing effect without WebSockets or extra infrastructure.

## Technology Stack

| Layer            | Technology                                             |
|-------------------|---------------------------------------------------------|
| Backend framework | Flask 3 (Python 3.12+)                                  |
| AI provider       | OpenAI Responses API (`openai` Python SDK, latest stable)|
| Frontend          | HTML5, CSS3 (custom properties, no build step), ES6+ JS  |
| Markdown rendering| `markdown` (server) + a dependency-free custom renderer (client) |
| Syntax highlighting| `Pygments` (server) with matching CSS classes reused client-side |
| Config management | `python-dotenv`                                          |
| HTTP (extensible) | `requests`                                               |
| Persistence       | JSON file (`data/conversations.json`) - swappable         |
| Deployment        | `gunicorn` (WSGI) - see [Deployment Guide](#deployment-guide) |

## Getting Started

### Prerequisites

- **Python 3.12 or newer** - [python.org/downloads](https://www.python.org/downloads/)
- **Visual Studio Code** - [code.visualstudio.com](https://code.visualstudio.com/)
- The VS Code **Python extension** (`ms-python.python`)
- An **OpenAI API key** - see [step 5](#5-obtain-an-openai-api-key)
- Git (optional, for cloning)

Verify your Python version:

```bash
python3 --version
# Python 3.12.x (or newer)
```

### Visual Studio Code Setup

1. Open VS Code.
2. `File -> Open Folder...` and select the `ai-chat-website` folder.
3. Install the recommended extensions when prompted (or manually install **Python**, and optionally **Pylance** and **Prettier**).
4. Open a terminal inside VS Code: `` Ctrl+` `` (Windows/Linux) or `` Cmd+` `` (macOS).
5. Follow steps 2-6 below directly in that integrated terminal.

> 💡 Once you've created your virtual environment (next step), select it as the interpreter: press `Ctrl+Shift+P` -> **"Python: Select Interpreter"** -> choose `./venv/bin/python` (or `.\venv\Scripts\python.exe` on Windows).

### 1. Clone the repository

```bash
git clone https://github.com/your-username/ai-chat-website.git
cd ai-chat-website
```

*(Or download and extract the ZIP, then `cd` into the folder.)*

### 2. Create a virtual environment

**macOS / Linux:**

```bash
python3 -m venv venv
source venv/bin/activate
```

**Windows (PowerShell):**

```powershell
python -m venv venv
venv\Scripts\Activate.ps1
```

**Windows (cmd.exe):**

```cmd
python -m venv venv
venv\Scripts\activate.bat
```

Your terminal prompt should now be prefixed with `(venv)`.

### 3. Install dependencies

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Configure environment variables

Copy the example file and edit it:

```bash
cp .env.example .env # macOS / Linux
copy .env.example .env # Windows
```

Open `.env` in VS Code and set at minimum:

```dotenv
OPENAI_API_KEY=sk-your-real-key-here
```

Review the other variables (model, temperature, system prompt, port, etc.) and adjust as needed - every option is documented with inline comments in `.env.example`.

> ⚠️ **Never commit your `.env` file.** It's already excluded via `.gitignore`.

### 5. Obtain an OpenAI API key

1. Go to [platform.openai.com](https://platform.openai.com/) and sign up or log in.
2. Navigate to **[API Keys](https://platform.openai.com/api-keys)** in the left sidebar.
3. Click **"Create new secret key"**, name it (e.g. `ai-chat-website-dev`), and copy it immediately - it's shown only once.
4. Paste it into `.env` as `OPENAI_API_KEY`.
5. Make sure your OpenAI account has billing set up under **Settings -> Billing** - the API is metered and requires an active payment method for most usage tiers.
6. (Optional) Set a usage limit under **Settings -> Limits** to control spend while developing.

### 6. Run the application

With your virtual environment activated:

```bash
python app.py
```

or, using the Flask CLI (equivalent, with more control over reload behavior):

```bash
flask --app app run --debug
```

You should see output similar to:

```
* Serving Flask app 'app'
* Debug mode: on
* Running on http://0.0.0.0:5000
```

Open **http://localhost:5000** in your browser. 🎉

To run and debug from inside VS Code instead, press `F5` (or `Run -> Start Debugging`) - VS Code will prompt you to create a launch configuration; choose **"Flask"** and it will pick up `app.py` automatically.

## Usage Guide

- Click **"New chat"** to start a fresh conversation.
- Type a message and press **Enter** to send (`Shift+Enter` for a new line).
- Watch the response **stream in** live, with Markdown and code formatting applied as it arrives.
- Use the **model** dropdown and **temperature** slider in the header to tune generation per-conversation.
- Hover a message to reveal **Copy** and, for assistant messages, **Regenerate**.
- Click **Stop generating** at any time to cancel an in-flight response.
- Rename a conversation via the pencil icon in the header, or by double-clicking the title.
- Delete or rename any conversation directly from the sidebar via the hover actions.
- Toggle **dark/light mode** from the sidebar footer or `Ctrl+Shift+L`.

## Keyboard Shortcuts

| Shortcut | Action |
|---|---|
| `Enter` | Send message |
| `Shift + Enter` | New line in composer |
| `Ctrl/Cmd + Shift + O` | New chat |
| `Ctrl/Cmd + Shift + L` | Toggle dark/light theme |
| `Ctrl/Cmd + B` | Toggle sidebar |
| `Ctrl/Cmd + /` | Show keyboard shortcuts dialog |
| `Esc` | Stop generation / close any open dialog |

## Common Errors & Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| `OPENAI_API_KEY is not configured` on startup | `.env` missing or key not set | Run `cp .env.example .env` and set a real key |
| `401 Unauthorized` from OpenAI | Invalid or revoked API key | Generate a new key at platform.openai.com |
| `429 Too Many Requests` / rate limit toast | Exceeded your plan's rate limit, or no billing configured | Check **Settings -> Billing** and **Limits** on OpenAI; wait and retry |
| Blank page / static files 404 | App not started from the project root | Always run `python app.py` from inside `ai-chat-website/` |
| `ModuleNotFoundError: No module named 'flask'` | Virtual environment not activated, or dependencies not installed | Activate `venv` and re-run `pip install -r requirements.txt` |
| Port already in use | Another process is using port 5000 | Set `FLASK_PORT=5001` (or any free port) in `.env` |
| Streaming stalls or never starts | A proxy/firewall buffering the response | Ensure `X-Accel-Buffering: no` isn't stripped; disable proxy buffering in front of Flask (see [Deployment Guide](#deployment-guide)) |
| Messages don't persist after restart | `data/` directory not writable | Ensure the process has write permission to `data/conversations.json` |
| Markdown/code not highlighting | Pygments not installed | Re-run `pip install -r requirements.txt` inside your active venv |
| CORS errors calling the API from another origin | This app is same-origin by design | Serve the frontend from the same Flask app, or add `flask-cors` if splitting frontend/backend |

If you hit something not listed here, check the console (`Ctrl+Shift+I` in most browsers) and the server logs in `logs/app.log` for the underlying error.

## Screenshots

> Add your own screenshots here once you have the app running locally - suggested shots below.

```
docs/screenshots/light-mode.png # Light mode, empty state
docs/screenshots/dark-mode.png # Dark mode, active conversation
docs/screenshots/streaming.png # Mid-stream response with typing caret
docs/screenshots/mobile.png # Mobile responsive layout
docs/screenshots/code-block.png # Syntax-highlighted code block
```

*(Markdown placeholders - replace with real images once captured, e.g. `![Dark mode](docs/screenshots/dark-mode.png)`.)*

## Deployment Guide

This app ships with `gunicorn` for production WSGI serving. General steps for any Linux host (VM, container, or PaaS):

1. **Set environment variables** on the host (do not ship `.env` to production - use your platform's secret manager, e.g. AWS Secrets Manager, Render/Heroku config vars, or a Docker `--env-file` supplied at deploy time).
2. **Install dependencies**: `pip install -r requirements.txt`.
3. **Run with Gunicorn**, tuned for a streaming workload (use fewer, threaded workers so SSE connections aren't starved):

   ```bash
   gunicorn --workers 2 --threads 4 --timeout 120 --bind 0.0.0.0:8000 app:app
   ```

4. **Put a reverse proxy in front** (Nginx, Caddy, or your platform's edge) for TLS termination. If using Nginx, disable response buffering for the chat endpoint so streaming isn't delayed:

   ```nginx
   location /api/chat {
       proxy_pass http://127.0.0.1:8000;
       proxy_buffering off;
       proxy_read_timeout 120s;
   }
   ```

5. **Persist `data/`** on a durable volume (or migrate `conversation.py` to a managed database - see [Future Improvements](#future-improvements)) so conversation history survives redeploys.
6. **Set `FLASK_DEBUG=False`** and a strong, random `FLASK_SECRET_KEY` in production.
7. **Containerizing?** A minimal `Dockerfile` looks like:

   ```dockerfile
   FROM python:3.12-slim
   WORKDIR /app
   COPY requirements.txt .
   RUN pip install --no-cache-dir -r requirements.txt
   COPY . .
   ENV FLASK_DEBUG=False
   EXPOSE 8000
   CMD ["gunicorn", "--workers", "2", "--threads", "4", "--timeout", "120", "--bind", "0.0.0.0:8000", "app:app"]
   ```

   Build and run:

   ```bash
   docker build -t ai-chat-website .
   docker run -p 8000:8000 --env-file .env ai-chat-website
   ```

## Security Considerations

- **Secrets**: The OpenAI API key and Flask secret key are read exclusively from environment variables (`config.py`). Never hardcode secrets in source, and never commit `.env`.
- **Input validation**: Message length is capped server-side (`app.py`, 20,000 characters) and all JSON bodies are parsed defensively (`silent=True` + explicit checks) to avoid unhandled exceptions on malformed input.
- **Output handling**: Assistant Markdown is rendered to HTML, and model output is user-influenced content, so both renderers treat it as untrusted: `render_markdown()` in `utils.py` shows raw HTML as text and keeps only harmless attributes (no `on*` handlers, no `javascript:`/`data:` links or images), and `static/js/markdown.js` escapes everything and drops unsafe link and image URLs.
- **Rate limiting**: Not included by default - for a public deployment, add a rate limiter (e.g. `Flask-Limiter`) in front of `/api/chat` to control cost and abuse.
- **CORS**: The app is same-origin (frontend and backend share one Flask app), so no CORS configuration is needed unless you split the frontend out separately.
- **Transport security**: Always serve production traffic over HTTPS (terminate TLS at your reverse proxy/load balancer).
- **Dependency hygiene**: `requirements.txt` pins exact versions; run `pip list --outdated` periodically and review release notes before upgrading, especially the `openai` SDK.
- **Least privilege**: Run the production process as a non-root user, and restrict filesystem permissions on `data/` and `logs/` to that user only.

## Future Improvements

- [ ] Swap JSON-file persistence for a real database (PostgreSQL/SQLite via SQLAlchemy) for concurrent, multi-instance deployments
- [ ] User accounts & authentication (per-user conversation isolation)
- [ ] File/image upload support via the Responses API's multimodal input
- [ ] Tool/function calling integration (e.g. web search, calculators, retrieval)
- [ ] Vector-store-backed retrieval augmented generation (RAG) over uploaded documents
- [ ] Token-accurate context trimming using `tiktoken` instead of message-count trimming
- [ ] WebSocket transport as an alternative to SSE for bidirectional features
- [ ] Automated test suite (pytest) covering routes, streaming, and persistence
- [ ] Rate limiting and per-user usage quotas
- [ ] Exportable conversations (Markdown / JSON download)

## Contributing

Contributions are welcome!

1. Fork the repository and create a feature branch: `git checkout -b feature/my-improvement`.
2. Follow the existing code style: type hints, docstrings, PEP 8 (run `python -m py_compile` / a formatter like `black` before committing).
3. Keep commits focused and write clear commit messages.
4. Test your changes locally (`python app.py`) before opening a PR.
5. Open a pull request describing the change and why it's needed.

Please open an issue first for large or breaking changes so they can be discussed.

## License

Released under the [MIT License](LICENSE) - free to use, modify, and distribute, with attribution.
