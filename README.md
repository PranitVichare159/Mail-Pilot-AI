# 📧 MailPilot AI – Local-First AI Email Automation System

> An AI-powered email automation system that generates intelligent email replies using locally running AI models, with mandatory human approval before sending.

---

## 📌 Brief One-Line Summary

**MailPilot AI is a local-first email automation application built using FastAPI, React, Vite, and Ollama that generates AI-powered email replies while keeping users in control through a human approval workflow.**

---

## 📖 Overview

MailPilot AI is designed to simplify email management by using Artificial Intelligence to generate contextual and relevant email replies.

The application follows a **local-first architecture**, allowing AI processing through Ollama without requiring cloud-based AI APIs or paid AI subscriptions.

The system consists of a FastAPI backend and a React-based frontend. It uses local JSON storage to manage application data and implements thread-safe atomic JSON writes to maintain data consistency.

One of the primary objectives of MailPilot AI is to maintain human control over email communication. AI-generated replies are not sent automatically. Users must review and approve the generated responses before sending them.

The application also supports Gmail integration through IMAP and SMTP protocols, allowing users to configure their email accounts for receiving and sending messages.

---

## 🛠️ Tools and Technologies

| Technology            | Purpose                                    |
| --------------------- | ------------------------------------------ |
| Python 3.11+          | Backend development                        |
| FastAPI               | Backend REST API framework                 |
| React.js              | Frontend development                       |
| Vite                  | Frontend development server and build tool |
| Ollama                | Runs AI models locally                     |
| Qwen 2.5 (3B)         | Generates AI-powered email replies         |
| JSON Storage          | Stores application data locally            |
| IMAP                  | Retrieves emails from Gmail                |
| SMTP                  | Sends approved email replies               |
| Environment Variables | Manages application configuration          |
| CORS                  | Enables frontend-backend communication     |
| Windows Batch Script  | Simplifies application startup             |

---

## 📸 Dashboard / Screenshots

### MailPilot AI Dashboard

![MailPilot AI Dashboard](Images/Home_Page.png)
![MailPilot AI Dashboard](Images/Home_Page2.png)
![MailPilot AI Dashboard](Images/Home_Page3.png)


### User Login

![User Login](Images/User_Login.png)

### User Console

![User Console](Images/User_Console.png)

### Analyzing Mail
![Analyzing Mail](Images/Analyze_Mail.png)

### Generating reply
![Generating reply](Images/Generating_mail.png)

### Sent Mail
![Sent Mail](Images/Sent_Mail.png)

### Admin Login
![Admin Login](Images/Sent_Mail.png)

### Admin Console
![Admin Console](Images/Admin_Console.png)

### User Management
![User Management](Images/User_Management.png)

---

## 🏗️ System Architecture

MailPilot AI follows a local-first client-server architecture in which the React frontend communicates with the FastAPI backend, while Ollama handles AI-based response generation locally.

```text
                 ┌──────────────────────┐
                 │        User          │
                 └──────────┬───────────┘
                            │
                            ▼
                 ┌──────────────────────┐
                 │    React + Vite      │
                 │    Frontend UI       │
                 └──────────┬───────────┘
                            │
                            │ REST API
                            ▼
                 ┌──────────────────────┐
                 │    FastAPI Backend   │
                 │                      │
                 │  Application Logic   │
                 └───────┬──────────────┘
                         │
             ┌───────────┼────────────┐
             │           │            │
             ▼           ▼            ▼
       ┌──────────┐ ┌──────────┐ ┌───────────┐
       │  Ollama  │ │   JSON   │ │   Gmail   │
       │          │ │ Storage  │ │ IMAP/SMTP │
       └────┬─────┘ └──────────┘ └───────────┘
            │
            ▼
       ┌──────────────┐
       │ Qwen 2.5 3B  │
       │ Local AI     │
       └──────┬───────┘
              │
              ▼
       ┌──────────────────┐
       │ AI-Generated     │
       │ Email Reply      │
       └────────┬─────────┘
                │
                ▼
       ┌──────────────────┐
       │ Human Approval   │
       │ Before Sending   │
       └────────┬─────────┘
                │
                ▼
       ┌──────────────────┐
       │ Approved Email   │
       │ Sent via SMTP    │
       └──────────────────┘
```

---



## ✨ Key Features

- **Local-First AI:** Uses Ollama to run AI models locally without requiring a cloud AI API.
- **AI Email Generation:** Generates contextual and relevant email replies.
- **Human-in-the-Loop Approval:** Requires user approval before sending AI-generated replies.
- **Gmail Integration:** Supports Gmail connectivity through IMAP and SMTP.
- **REST API Backend:** Uses FastAPI to handle application requests and backend operations.
- **Modern Frontend:** Built with React.js and Vite.
- **Local JSON Storage:** Stores application data without requiring a traditional database.
- **Thread-Safe Storage:** Implements atomic JSON writes to improve data consistency.
- **Environment Configuration:** Uses environment variables for application settings.
- **CORS Configuration:** Enables communication between frontend and backend.
- **Windows Startup Automation:** Starts the application using a single batch script.
- **Mobile Network Access:** Allows users to access the frontend from a phone connected to the same Wi-Fi network.

---

## 📩 Gmail Integration Setup

MailPilot AI supports Gmail integration using Gmail IMAP and SMTP services.

### Step 1: Enable Two-Step Verification

Enable 2-Step Verification in your Google Account.

### Step 2: Generate Gmail App Password

Create an App Password from your Google Account security settings.

### Step 3: Configure Email Account

Sign in to the MailPilot Admin Console and navigate to **Email Accounts**.


### Step 4: Assign Email Account

Assign the configured email account to the appropriate user.

### Step 5: Test Email Connectivity

Use the following options before starting email monitoring:

- Test IMAP
- Test SMTP

Ensure both tests are successful before proceeding.

**Security Note:** Keep your Gmail App Password private. Never expose it in source code or commit it to GitHub.


---

## 💡 Why MailPilot AI?

Traditional email automation systems often depend on cloud-based AI services and external API integrations.

MailPilot AI takes a different approach by combining local AI processing with a human approval workflow.

Its local-first architecture helps reduce dependency on paid AI APIs while giving users greater control over their email communication and AI-generated content.


---

## 👨‍💻 The             Project Summary

MailPilot AI is a local-first AI email automation system designed to make email communication smarter, easier, and more controlled.

By combining FastAPI, React, Ollama, and Gmail integration, the application provides AI-powered email reply generation without requiring paid cloud AI APIs.

Its most important feature is the human-in-the-loop approval mechanism, ensuring that users maintain complete control over outgoing email communication.

---

**Made with ❤️ using FastAPI, React.js, Ollama, and Qwen 2.5 AI.**
