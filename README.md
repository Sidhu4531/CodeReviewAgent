# DotNet Code Review Agent

AI-powered code review for .NET Core pull requests. Paste a GitHub PR link and get instant, line-by-line AI review comments.

## Features

- **Naming Conventions** - C# standards (PascalCase, camelCase, _prefix)
- **SOLID Principles** - Single Responsibility, Open/Closed, etc.
- **DRY / Duplication** - Detects repeated code patterns
- **Method Length** - Flags overly long methods
- **Security Issues** - SQL injection, hardcoded secrets, etc.
- **Performance** - Unnecessary allocations, resource disposal, etc.

## Setup

### Backend

```bash
cd backend
pip install -r requirements.txt
```

Create `.env` file:
```
GROQ_API_KEY=gsk_your_key_here
GITHUB_TOKEN=ghp_your_token_here  # optional, for private repos
```

Run:
```bash
python main.py
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173

## API Keys

- **Groq**: Get free key at https://console.groq.com
- **GitHub**: Get token at https://github.com/settings/tokens (only needed for private repos)

## Usage

1. Go to a GitHub pull request
2. Copy the URL (e.g., `https://github.com/owner/repo/pull/123`)
3. Paste in the input field
4. Click "Review"
5. View line-by-line comments with severity levels
