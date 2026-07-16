"""
DotNet Code Review Agent - Backend
AI-powered code review for .NET Core pull requests
"""

import os
import re
from typing import Optional
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from groq import Groq
from github import Github, GithubException
from pydantic import BaseModel

load_dotenv()

app = FastAPI(title="DotNet Code Review Agent")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={"detail": str(exc)},
        headers={
            "Access-Control-Allow-Origin": "http://localhost:5173",
            "Access-Control-Allow-Credentials": "true",
        },
    )


class ReviewRequest(BaseModel):
    pr_url: str


class ReviewComment(BaseModel):
    file: str
    line: int
    side: str
    comment: str
    severity: str
    suggestion: str


class ReviewResponse(BaseModel):
    pr_title: str
    pr_author: str
    pr_number: int
    repo_name: str
    total_files: int
    total_comments: int
    summary: str
    comments: list[ReviewComment]


class PostReviewRequest(BaseModel):
    pr_url: str
    comments: list[ReviewComment]
    summary: str
    event: str = "COMMENT"  # APPROVE, REQUEST_CHANGES, COMMENT


class PostReviewResponse(BaseModel):
    success: bool
    message: str


github_token = os.getenv("GITHUB_TOKEN", "")
groq_api_key = os.getenv("GROQ_API_KEY", "")


def get_github_client():
    if github_token and github_token != "your_github_token_here":
        return Github(github_token)
    return Github()


def get_groq_client():
    if not groq_api_key:
        raise HTTPException(status_code=500, detail="GROQ_API_KEY not configured")
    return Groq(api_key=groq_api_key)


def parse_pr_url(url: str) -> tuple[str, str, int]:
    patterns = [
        r"github\.com/([^/]+)/([^/]+)/pull/(\d+)",
    ]
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            owner = match.group(1)
            repo = match.group(2)
            pr_number = int(match.group(3))
            return owner, repo, pr_number
    raise HTTPException(status_code=400, detail="Invalid GitHub PR URL format")


REVIEW_SYSTEM_PROMPT = """You are an expert .NET Core code reviewer. Analyze the provided C# code and provide detailed review comments.

Review Criteria:
1. **Naming Conventions (C# Standards)**:
   - PascalCase for public members, methods, classes
   - camelCase for private fields (with _ prefix preferred)
   - Meaningful names (no abbreviations like 'btn', 'txt', 'tmp')
   - Interface names should start with 'I'

2. **SOLID Principles**:
   - Single Responsibility: Each class/method should do one thing
   - Open/Closed: Open for extension, closed for modification
   - Liskov Substitution: Derived classes must be substitutable
   - Interface Segregation: Many specific interfaces over general
   - Dependency Inversion: Depend on abstractions, not concretions

3. **Code Quality**:
   - DRY (Don't Repeat Yourself): No duplicated code
   - Method length: Keep methods short (under 20 lines preferred)
   - Cyclomatic complexity: Simple methods preferred
   - Proper error handling with specific exceptions
   - Async/await best practices (no async void, use ConfigureAwait)

4. **Security**:
   - No hardcoded secrets or connection strings
   - SQL injection prevention (use parameterized queries)
   - Input validation
   - Proper authentication/authorization patterns

5. **Performance**:
   - Avoid unnecessary allocations
   - Use StringBuilder for string concatenation in loops
   - Proper disposal of resources (IDisposable)
   - Efficient collection usage

For each issue found, provide:
- The exact line number
- Severity: "error" (must fix), "warning" (should fix), "info" (suggestion)
- A clear comment explaining the issue
- A suggestion for how to fix it

Return your response as a JSON array of objects with these fields:
[
  {
    "file": "filename.cs",
    "line": 42,
    "side": "RIGHT",
    "comment": "Description of the issue",
    "severity": "warning",
    "suggestion": "How to fix it"
  }
]

If no issues found, return an empty array.
Only include actual code issues, not style preferences.
Focus on real problems that affect code quality, maintainability, or correctness."""


async def get_file_content(repo, file_path: str, ref: str) -> Optional[str]:
    try:
        content = repo.get_contents(file_path, ref=ref)
        if content.encoding == "base64":
            import base64
            return base64.b64decode(content.content).decode("utf-8")
        return content.decoded_content.decode("utf-8")
    except Exception:
        return None


async def review_code_with_llm(
    groq_client: Groq,
    file_path: str,
    diff_hunk: str,
    full_content: Optional[str] = None,
) -> list[dict]:
    prompt = f"""Review this C# code change from a .NET Core pull request.

File: {file_path}

Diff:
```diff
{diff_hunk}
"""

    if full_content:
        prompt += f"""

Full file content for context:
```csharp
{full_content[:4000]}
"""

    prompt += """

Provide review comments as a JSON array. Each comment must have:
- file: the filename
- line: the line number in the NEW file (right side of diff)
- side: "RIGHT" for new code
- comment: description of the issue
- severity: "error", "warning", or "info"
- suggestion: how to fix it

Only include real issues. Return empty array [] if no issues found.
Return ONLY the JSON array, no other text."""

    try:
        response = groq_client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": REVIEW_SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            temperature=0.1,
            max_tokens=2000,
        )

        content = response.choices[0].message.content.strip()

        if content.startswith("```"):
            content = content.split("\n", 1)[1]
        if content.endswith("```"):
            content = content.rsplit("```", 1)[0]
        content = content.strip()

        import json
        try:
            comments = json.loads(content)
            if isinstance(comments, list):
                return comments
        except json.JSONDecodeError:
            pass

        return []
    except Exception as e:
        print(f"[LLM Error] {file_path}: {e}")
        return []


def extract_line_from_diff(diff: str, search_line: int) -> int:
    line_count = 0
    for line in diff.split("\n"):
        if line.startswith("+") and not line.startswith("+++"):
            line_count += 1
        if line_count == search_line:
            return search_line
    return search_line


@app.post("/api/review", response_model=ReviewResponse)
async def review_pull_request(request: ReviewRequest):
    owner, repo_name, pr_number = parse_pr_url(request.pr_url)

    github = get_github_client()
    groq = get_groq_client()

    try:
        repo = github.get_repo(f"{owner}/{repo_name}")
        pr = repo.get_pull(pr_number)
    except GithubException as e:
        raise HTTPException(status_code=404, detail=f"PR not found: {str(e)}")

    all_comments = []
    files_reviewed = 0

    files = list(pr.get_files())

    for file in files:
        if file.status == "removed":
            continue

        if not file.filename.endswith(".cs"):
            continue

        files_reviewed += 1

        diff_hunk = file.patch if file.patch else ""

        full_content = await get_file_content(
            repo, file.filename, pr.head.sha
        )

        comments = await review_code_with_llm(
            groq,
            file.filename,
            diff_hunk,
            full_content,
        )

        for comment in comments:
            try:
                all_comments.append(
                    ReviewComment(
                        file=comment.get("file", file.filename),
                        line=comment.get("line", 1),
                        side=comment.get("side", "RIGHT"),
                        comment=comment.get("comment", ""),
                        severity=comment.get("severity", "info"),
                        suggestion=comment.get("suggestion", ""),
                    )
                )
            except Exception:
                continue

    summary_prompt = f"""Summarize this code review for a .NET Core pull request.

PR: {pr.title}
Files reviewed: {files_reviewed}
Issues found: {len(all_comments)}

Issues by severity:
- Errors: {len([c for c in all_comments if c.severity == 'error'])}
- Warnings: {len([c for c in all_comments if c.severity == 'warning'])}
- Info: {len([c for c in all_comments if c.severity == 'info'])}

Provide a brief 2-3 sentence summary of the overall code quality and main concerns."""

    try:
        summary_response = groq.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[{"role": "user", "content": summary_prompt}],
            temperature=0.3,
            max_tokens=200,
        )
        summary = summary_response.choices[0].message.content.strip()
    except Exception:
        summary = f"Reviewed {files_reviewed} C# files with {len(all_comments)} comments."

    return ReviewResponse(
        pr_title=pr.title,
        pr_author=pr.user.login,
        pr_number=pr.number,
        repo_name=f"{owner}/{repo_name}",
        total_files=files_reviewed,
        total_comments=len(all_comments),
        summary=summary,
        comments=all_comments,
    )


@app.post("/api/post-review", response_model=PostReviewResponse)
async def post_review_to_github(request: PostReviewRequest):
    if not github_token or github_token == "your_github_token_here":
        raise HTTPException(status_code=500, detail="GITHUB_TOKEN not configured in .env file")

    owner, repo_name, pr_number = parse_pr_url(request.pr_url)
    github = get_github_client()

    try:
        repo = github.get_repo(f"{owner}/{repo_name}")
        pr = repo.get_pull(pr_number)
    except GithubException as e:
        raise HTTPException(status_code=404, detail=f"PR not found: {str(e)}")

    comments_section = ""
    for i, comment in enumerate(request.comments, 1):
        comments_section += f"""### {i}. `{comment.file}` (Line {comment.line})

**{comment.severity.upper()}**: {comment.comment}

> Suggestion: {comment.suggestion}

---

"""

    review_body = f"""## AI Code Review Summary

{request.summary}

## Review Comments ({len(request.comments)})

{comments_section}

---
*Posted by [DotNet Code Review Agent](https://github.com/Sidhu4531/DotNetCodeReview)*"""

    try:
        pr.create_issue_comment(review_body)

        return PostReviewResponse(
            success=True,
            message=f"Review posted successfully with {len(request.comments)} comments",
        )
    except GithubException as e:
        error_msg = f"Status {e.status}: {e.data}" if hasattr(e, 'data') else str(e)
        print(f"[GitHub Error] {error_msg}")
        raise HTTPException(
            status_code=500, detail=f"GitHub API error: {error_msg}"
        )
    except Exception as e:
        error_msg = f"{type(e).__name__}: {str(e)}"
        print(f"[Error] {error_msg}")
        raise HTTPException(
            status_code=500, detail=f"Unexpected error: {error_msg}"
        )


@app.get("/api/health")
async def health_check():
    return {
        "status": "healthy",
        "github_configured": bool(github_token),
        "groq_configured": bool(groq_api_key),
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
