# INSTRUCTION.md - Complete Beginner's Setup & Usage Guide

Welcome! This guide assumes you have **never** used Python, Git, VS Code, a terminal, a virtual environment, or an API before. Follow every step in order and don't skip anything - each one is explained in plain language.

By the end, you'll have a working ChatGPT-style web app running on your own computer.

---

## Table of Contents

1. [What This App Does](#1-what-this-app-does)
2. [What You'll Need](#2-what-youll-need)
3. [Step 1 - Install Python](#step-1--install-python)
4. [Step 2 - Install Git](#step-2--install-git)
5. [Step 3 - Install Visual Studio Code](#step-3--install-visual-studio-code)
6. [Step 4 - Install Recommended VS Code Extensions](#step-4--install-recommended-vs-code-extensions)
7. [Step 5 - Open the Project in VS Code](#step-5--open-the-project-in-vs-code)
8. [Step 6 - Create a Virtual Environment](#step-6--create-a-virtual-environment)
9. [Step 7 - Activate the Virtual Environment](#step-7--activate-the-virtual-environment)
10. [Step 8 - Install Dependencies](#step-8--install-dependencies)
11. [Step 9 - Create Your .env File & Get an API Key](#step-9--create-your-env-file--get-an-api-key)
12. [Step 10 - Run the Application](#step-10--run-the-application)
13. [Step 11 - Test That Everything Works](#step-11--test-that-everything-works)
14. [Step 12 - Using Every Feature](#step-12--using-every-feature)
15. [Troubleshooting](#troubleshooting)
16. [FAQ](#faq)
17. [Common Mistakes](#common-mistakes)
18. [Security Recommendations](#security-recommendations)
19. [Next Learning Steps](#next-learning-steps)

---

## 1. What This App Does

This project is a **chat website**, similar to ChatGPT, that you run on your own computer. It has:

- A backend written in **Python** (using a framework called **Flask**) that talks to OpenAI's servers.
- A frontend (the part you see in your browser) made of HTML, CSS, and JavaScript.
- The ability to save your conversations to a file so they aren't lost when you close it.

To use it, your computer sends your messages to OpenAI's AI model, and the AI's reply streams back into your browser word-by-word, just like ChatGPT.

---

## 2. What You'll Need

- A Windows or macOS computer.
- An internet connection.
- About 30-45 minutes for first-time setup.
- A credit/debit card to create an OpenAI account (OpenAI usage is billed separately by OpenAI, in small fractions of a cent per message - not by this app).
- No prior coding experience required.

---

## Step 1 - Install Python

Python is the programming language this app's backend is written in. You need Python **3.10 or newer** (3.12 recommended, since that's what the project was built and tested with).

### Windows

1. Go to **https://www.python.org/downloads/**
2. Click the big yellow **"Download Python 3.x.x"** button.
3. Run the downloaded installer.
4. **Very important:** On the very first installer screen, check the box that says **"Add python.exe to PATH"** at the bottom, before clicking anything else.
5. Click **"Install Now"**.
6. When it finishes, click **"Close"**.
7. Verify it worked: press the **Windows key**, type `cmd`, press Enter to open Command Prompt, then type:
   ```
   python --version
   ```
   You should see something like `Python 3.12.x`. If you see an error instead, restart your computer and try again (this refreshes the PATH).

### macOS

1. Go to **https://www.python.org/downloads/**
2. Click the download button for macOS.
3. Open the downloaded `.pkg` file and follow the installer prompts (Continue -> Continue -> Agree -> Install).
4. Enter your Mac password if asked.
5. Verify it worked: open **Terminal** (press `Cmd + Space`, type `Terminal`, press Enter), then type:
   ```
   python3 --version
   ```
   You should see something like `Python 3.12.x`.

> 💡 **Tip:** On macOS, the command is `python3`, not `python`. On Windows, it's usually just `python`.

---

## Step 2 - Install Git

Git is a tool for downloading and managing code projects. You may already have this project as a `.zip` file, in which case Git is optional - but it's good to have installed for future projects.

### Windows

1. Go to **https://git-scm.com/download/win**
2. The download should start automatically. Run the installer.
3. Click **"Next"** through all the default options (the defaults are fine for beginners).
4. Click **"Install"**, then **"Finish"**.
5. Verify: open a new Command Prompt and type:
   ```
   git --version
   ```

### macOS

1. Open **Terminal**.
2. Type `git --version` and press Enter.
3. If Git isn't installed, macOS will prompt you to install the **"Command Line Developer Tools"** - click **Install** and wait for it to finish.

---

## Step 3 - Install Visual Studio Code

Visual Studio Code (VS Code) is the code editor you'll use to open, view, and run this project.

1. Go to **https://code.visualstudio.com/**
2. Click the **Download** button for your operating system (Windows or Mac).
3. Run the installer.
   - **Windows:** Accept the agreement, keep default options checked (especially "Add to PATH"), click **Next** through the wizard, then **Install**.
   - **macOS:** Open the downloaded `.zip`, drag `Visual Studio Code.app` into your **Applications** folder.
4. Open VS Code once to confirm it launches.

---

## Step 4 - Install Recommended VS Code Extensions

This project already includes a `.vscode/extensions.json` file that tells VS Code which extensions are recommended. To install them:

1. Open the project folder in VS Code (see [Step 5](#step-5--open-the-project-in-vs-code) below if you haven't yet).
2. Click the **Extensions** icon in the left sidebar (it looks like four small squares).
3. VS Code will show a notification: **"This workspace has extension recommendations."** Click **"Install All"** or **"Show Recommendations"** and install each one individually.

The recommended extensions are:

| Extension | Why you need it |
|---|---|
| **Python** (ms-python.python) | Lets VS Code understand and run Python code |
| **Pylance** (ms-python.vscode-pylance) | Smart autocomplete and error-checking for Python |
| **Prettier** (esbenp.prettier-vscode) | Automatically formats HTML/CSS/JS neatly |
| **ESLint** (dbaeumer.vscode-eslint) | Catches JavaScript mistakes as you type |
| **HTML CSS Support** (ecmel.vscode-html-css) | Autocomplete for CSS class names in HTML |

If you don't see the notification, install them manually: click the Extensions icon, search each name above, and click **Install**.

---

## Step 5 - Open the Project in VS Code

1. Make sure the project folder (e.g. `ai-chat-website`) is somewhere easy to find, like your Desktop or Documents folder.
2. Open VS Code.
3. Go to **File -> Open Folder...** (macOS: **File -> Open...**).
4. Select the `ai-chat-website` folder and click **Select Folder** (or **Open**).
5. You should now see the project's files in the left sidebar (`app.py`, `config.py`, `templates/`, `static/`, etc).
6. Open a built-in terminal inside VS Code: go to **Terminal -> New Terminal** in the top menu. A command-line panel will open at the bottom - this is where you'll type all the commands below.

---

## Step 6 - Create a Virtual Environment

A **virtual environment** ("venv") is an isolated, private copy of Python just for this project. It keeps this project's dependencies separate from anything else on your computer, so nothing conflicts.

In the VS Code terminal, make sure you're inside the project folder, then run:

**Windows:**
```
python -m venv venv
```

**macOS:**
```
python3 -m venv venv
```

This creates a new folder called `venv` inside your project. This is normal and expected - it will **not** be uploaded to GitHub (it's already excluded in `.gitignore`).

---

## Step 7 - Activate the Virtual Environment

"Activating" tells your terminal to use the isolated Python copy instead of your computer's main Python. You must do this **every time** you open a new terminal to work on this project.

**Windows (Command Prompt):**
```
venv\Scripts\activate
```

**Windows (PowerShell):**
```
venv\Scripts\Activate.ps1
```
> If PowerShell blocks this with a "running scripts is disabled" error, run this once first: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, type `Y` to confirm, then try activating again.

**macOS (Terminal):**
```
source venv/bin/activate
```

You'll know it worked when you see `(venv)` appear at the start of your terminal line, like:
```
(venv) C:\Users\You\ai-chat-website>
```

---

## Step 8 - Install Dependencies

"Dependencies" are the external Python libraries this project relies on (Flask, the OpenAI SDK, etc). They're listed in `requirements.txt`. With your virtual environment **activated**, run:

```
pip install -r requirements.txt
```

This will download and install everything the app needs. It may take a minute or two. You'll see a lot of text scroll by - that's normal.

---

## Step 9 - Create Your .env File & Get an API Key

The app needs an **OpenAI API key** to talk to the AI model. This key is like a password - never share it publicly.

### 9a. Locate your .env file

This project includes a `.env` file with example/placeholder-style settings, already pre-filled with defaults for local use. Open it in VS Code by clicking `.env` in the file sidebar.

> ⚠️ **Important:** If the `.env` file you received already contains a real-looking key (starting with `sk-proj-...` or `sk-...`), **do not use it** and **do not share it with anyone**. Treat any key you did not personally generate as compromised - go straight to step 9b and generate your own, then replace the value in `.env`.

### 9b. Get your own OpenAI API key

1. Go to **https://platform.openai.com/signup** and create an account (or log in if you already have one).
2. You'll need to add a payment method under **Settings -> Billing** - OpenAI charges small usage-based fees per message (a typical short chat costs a fraction of a cent to a few cents).
3. Go to **https://platform.openai.com/api-keys**.
4. Click **"Create new secret key"**, give it a name (e.g. "AI Chat Website"), and click **Create**.
5. **Copy the key immediately** - it starts with `sk-` and OpenAI will only show it to you once.

### 9c. Add the key to your .env file

1. Open `.env` in VS Code.
2. Find the line:
   ```
   OPENAI_API_KEY=
   ```
3. Paste your key right after the `=` sign, with no spaces and no quotation marks:
   ```
   OPENAI_API_KEY=sk-your-real-key-goes-here
   ```
4. Save the file (`Ctrl+S` / `Cmd+S`).

### 9d. Never share this file

The `.env` file is already listed in `.gitignore`, meaning Git will never accidentally upload it if you push this project to GitHub. Still, **never paste its contents into chat messages, screenshots, forums, or public repositories.**

---

## Step 10 - Run the Application

You have two options:

### Option A - Use the startup scripts (easiest)

- **Windows:** Double-click **`Start App.bat`** in the project folder.
- **macOS:** Double-click **`Start App (Mac).command`** in the project folder (see the Troubleshooting section if macOS blocks it the first time).

These scripts automatically set up the virtual environment, install dependencies, check your `.env` file, and launch the app for you.

### Option B - Run manually in the terminal

With your virtual environment activated (see Step 7):

```
python app.py
```

You should see output like:
```
 * Running on http://0.0.0.0:5000
```

---

## Step 11 - Test That Everything Works

1. Open your web browser (Chrome, Edge, Firefox, or Safari).
2. Go to: **http://localhost:5000**
3. You should see the chat interface load.
4. Type a message like "Hello!" in the input box and press Enter.
5. You should see the AI's response stream in, word by word.

If this works - congratulations, your setup is complete! If not, see [Troubleshooting](#troubleshooting) below.

---

## Step 12 - Using Every Feature

- **New Conversation:** Click the "New Chat" / "+" button in the sidebar to start a fresh conversation.
- **Switching Conversations:** Click any conversation in the sidebar to reopen it - your full history is saved automatically.
- **Renaming a Conversation:** Look for a rename/edit icon next to a conversation in the sidebar.
- **Deleting a Conversation:** Look for a delete/trash icon next to a conversation; this permanently removes it.
- **Clearing a Conversation:** Empties all messages in a conversation while keeping it in your list.
- **Regenerate Response:** If you don't like an AI reply, use the "Regenerate" button to get a new answer to your last message.
- **Stop Generating:** While the AI is typing a response, click "Stop" to cancel it mid-stream.
- **Markdown & Code Formatting:** The AI's replies support Markdown - headings, bold text, lists, and syntax-highlighted code blocks all render automatically.
- **Dark / Light Theme:** Use the theme toggle (usually a sun/moon icon) to switch between dark and light mode.
- **JSON Mode:** Some requests can ask the model to reply in strict JSON format instead of normal prose - useful for developers experimenting with structured output.

---

## Troubleshooting

**"python is not recognized as an internal or external command" (Windows)**
Python wasn't added to PATH during installation. Reinstall Python and make sure to check "Add python.exe to PATH" on the first screen.

**"command not found: python3" (macOS)**
Reinstall Python from python.org, or run `xcode-select --install` in Terminal to install command line tools first.

**PowerShell won't let me activate the virtual environment**
Run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, confirm with `Y`, then try activating again.

**macOS says "Start App (Mac).command cannot be opened because it is from an unidentified developer"**
Right-click the file, choose **Open**, then click **Open** again in the confirmation dialog. You only need to do this once.

**The browser shows "This site can't be reached" at localhost:5000**
Make sure the terminal window running the app is still open and shows no errors. If you closed it, re-run the startup script.

**I get an error mentioning "OPENAI_API_KEY"**
Your `.env` file doesn't have a valid key. Revisit [Step 9](#step-9--create-your-env-file--get-an-api-key).

**I get a "Rate limit exceeded" message**
You've sent too many requests too quickly, or your OpenAI account has reached its usage limit. Wait a minute and try again, or check your usage at platform.openai.com.

**Pip install fails with permission errors**
Make sure your virtual environment is activated (you should see `(venv)` in your terminal prompt) before running `pip install`.

**Nothing happens when I double-click the .bat/.command file**
Open the project folder in a terminal instead and run the script manually to see the actual error message (Windows: type its name; macOS: type `bash "Start App (Mac).command"`).

---

## FAQ

**Do I need to know how to code to use this app?**
No - following this guide is enough to install and run it. Making changes to its behavior does require basic Python/JavaScript knowledge.

**Is this free to run?**
Running the app itself is free. OpenAI charges a small usage fee per message sent to their API - check current pricing at platform.openai.com/pricing.

**Can I use this without an OpenAI account?**
No, the app requires a valid OpenAI API key to generate AI responses.

**Where is my chat history stored?**
Locally, in `data/conversations.json` on your own computer. It is never uploaded anywhere by this app.

**Can other people on my network access this app?**
By default the app listens on `0.0.0.0`, which means it can potentially be reached by other devices on the same network. See [Security Recommendations](#security-recommendations) before exposing it beyond your own computer.

**Do I need to activate the virtual environment every time?**
Yes, every time you open a new terminal window to run the app manually. The startup scripts do this for you automatically.

---

## Common Mistakes

- Forgetting to activate the virtual environment before running `pip install` or `python app.py`.
- Pasting the API key with extra spaces or quotation marks in `.env`.
- Editing `.env` and forgetting to save the file.
- Closing the terminal window while the app is running (this stops the server).
- Committing or sharing the `.env` file - always keep it private.
- Assuming `python` works the same on both Windows and macOS - macOS usually needs `python3`.

---

## Security Recommendations

- **Never commit your `.env` file** to Git or GitHub. It is already excluded via `.gitignore` - keep it that way.
- **Rotate your API key immediately** if you ever suspect it has been exposed (shared, screenshotted, committed, or pasted anywhere public). You can revoke and regenerate keys at platform.openai.com/api-keys.
- **Set `FLASK_DEBUG=False`** in `.env` before running this app anywhere other than your own local machine - debug mode can expose sensitive internal details and an interactive debugger to anyone who can reach the app.
- **Avoid exposing this app to the public internet** as-is; it currently has no user login, authentication, or rate limiting, so anyone who can reach it could use your API key's quota.
- **Set a strong, fixed `FLASK_SECRET_KEY`** in `.env` rather than leaving it unset, especially if you deploy this beyond your own machine.
- Treat `data/conversations.json` as private - it contains your full chat history in plain text.

---

## Next Learning Steps

Once you're comfortable running this project, consider learning:

- **Python basics** - freeCodeCamp or Python.org's official tutorial.
- **Flask fundamentals** - Flask's official Quickstart docs, to understand how `app.py`'s routes work.
- **Git & GitHub** - how to track changes and share code with others.
- **HTML/CSS/JavaScript basics** - to customize the frontend in `templates/` and `static/`.
- **Environment variables & secrets management** - best practices for keeping API keys safe in real projects.
- **Deploying Flask apps** - platforms like Render, Railway, or Fly.io for putting a project like this online safely.

Good luck, and enjoy building with it!
