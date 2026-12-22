# MailPilot AI

MailPilot AI is a local-first email automation system that requires human approval before sending AI-generated replies.

## Phase 1

The project foundation is implemented:

- FastAPI backend
- React/Vite frontend
- Local JSON storage
- Thread-safe atomic JSON writes
- Environment configuration
- CORS configuration
- Windows startup script

## Prerequisites

- Python 3.11 or newer
- Node.js 20 or newer
- Ollama

## Install Ollama Model

```powershell
ollama pull qwen2.5:3b
```

## Start

```powershell
.\start.bat
```

URLs:

- Frontend: http://localhost:5173
- Backend: http://localhost:8000
- API docs: http://localhost:8000/docs

## Open from a phone

1. Keep the PC running and connect the phone to the same Wi-Fi network.
2. Run `start.bat`.
3. The startup window prints the PC's LAN URL, usually similar to `http://192.168.1.171:5173`.
4. Enter that URL in Chrome on the phone.

If the phone cannot connect, allow the app through Windows Firewall. Open an elevated PowerShell window and run:

```powershell
New-NetFirewallRule -DisplayName "MailPilot Frontend" -Direction Inbound -Protocol TCP -LocalPort 5173 -Action Allow
New-NetFirewallRule -DisplayName "MailPilot Backend" -Direction Inbound -Protocol TCP -LocalPort 8000 -Action Allow
```

## Data Files

No database is used. Data is stored under `backend/data/`.

Keep `.env` private and do not commit it.

## Gmail setup

1. Enable 2-Step Verification on the Gmail account.
2. Create a Gmail App Password.
3. Sign in to the MailPilot Admin Console.
4. Open Email Accounts and add:
   - IMAP: `imap.gmail.com`, port `993`
   - SMTP: `smtp.gmail.com`, port `587`
   - Username: the full Gmail address
   - Credential: the Gmail App Password
5. Assign the account to a user.
6. Use Test IMAP and Test SMTP before starting monitoring.

No cloud AI API key or paid MCP tool is required.

## Run tests

```powershell
backend\venv\Scripts\python.exe -m unittest discover -s backend/tests -p "test_*.py"
```
