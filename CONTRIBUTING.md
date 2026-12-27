<div align="center">

# 🤝 Contributing to REGRAVA

**Official Contributor Guide for Elite Coders Winter of Code 2027 (ECWoC '27)**

[![ECWoC '27](https://img.shields.io/badge/ECWoC-2027%20Official%20Project-7657FF?style=for-the-badge)](https://github.com/Myparadox-creator/REGRAVA)
[![Project Admin](https://img.shields.io/badge/Project%20Admin-@Myparadox--creator-00f2fe?style=for-the-badge&logo=github)](https://github.com/Myparadox-creator)
[![PRs Welcome](https://img.shields.io/badge/PRs-Welcome%20%28Assigned%20Issues%29-00c853?style=for-the-badge)](https://github.com/Myparadox-creator/REGRAVA/pulls)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow?style=for-the-badge)](LICENSE)

*Catch what your diff could break.* • **Review &bull; Track &bull; Verify &bull; Merge with Confidence**

</div>

---

Welcome to **REGRAVA**! We are excited to have you contribute as part of **Elite Coders Winter of Code 2027 (ECWoC '27)** under the mentorship of Project Admin **Aditya R. Satapathy ([@Myparadox-creator](https://github.com/Myparadox-creator))**.

Whether you are fixing a bug, adding a new static AST security rule, improving the Obsidian Black React dashboard, or writing unit tests, please read this guide carefully before creating an issue or opening a Pull Request.

> [!IMPORTANT]
> **Mandatory ECWoC Rule — Get Assigned First:**  
> Please **do not submit unsolicited Pull Requests**. Always comment on an open issue to request assignment and wait for the **Project Admin** or a **Mentor** to assign it to you before starting work.

---

## 📑 Table of Contents

1. [Code of Conduct & Contributor Integrity](#-code-of-conduct--contributor-integrity)
2. [ECWoC '27 Contribution Workflow](#-ecwoc-27-contribution-workflow)
3. [Issue Labels & Difficulty Tiers](#-issue-labels--difficulty-tiers)
4. [Local Development Setup](#-local-development-setup)
5. [Project Structure & Key Documentation](#-project-structure--key-documentation)
6. [Coding Standards & Security Invariants](#-coding-standards--security-invariants)
7. [Commit Message Convention](#-commit-message-convention)
8. [Testing & Verification](#-testing--verification)
9. [Pull Request Checklist](#-pull-request-checklist)
10. [Getting Help & License](#-getting-help--license)

---

## 🌟 Code of Conduct & Contributor Integrity

* **Be Respectful & Collaborative:** Treat fellow contributors, mentors, and maintainers with respect across issues, pull requests, and program channels.
* **No Plagiarism:** Every line of code or documentation you submit must be your own work or properly attributed. Copying PRs from other contributors will result in immediate rejection and reporting to ECWoC organizers.
* **Zero AI-Spam / Hallucinated Issues:** REGRAVA is built specifically to combat noisy automation—our repository even includes **REGRAVA Issue Sentinel** (`backend/app/services/issue_verifier_service.py`) to ground issues against the actual codebase AST. Issues requesting already-implemented features, citing non-existent files/stacks, or pasting unverified AI output will be closed.

---

## 🚀 ECWoC '27 Contribution Workflow

### 1. Claim an Issue
1. Browse the [**Issues tab**](https://github.com/Myparadox-creator/REGRAVA/issues) for tasks tagged with `ECWoC27`, `good first issue`, or `help wanted`.
2. Comment on the issue stating your interest and a brief outline of how you plan to solve it.
3. Wait until the **Project Admin (`@Myparadox-creator`)** or a **Mentor** officially assigns the issue to you.
4. Work on **one assigned issue at a time** (unless otherwise approved) so everyone has a fair opportunity to contribute.

### 2. Propose a New Issue
Found a real bug or have a feature idea?
1. Search open and closed issues first—and review [`README.md`](README.md) and [`PROJECT_BRAIN.md`](PROJECT_BRAIN.md)—to verify the behavior isn't already implemented.
2. Open a new issue with:
   * Clear, descriptive title.
   * Exact file paths, endpoints, or UI routes involved.
   * Reproduction steps (expected vs. actual behavior) or clear architectural rationale.
3. Wait for issue triage and assignment before writing a PR.

### 3. Fork, Branch & Develop
```bash
# 1. Fork the repository via GitHub UI, then clone your fork
git clone https://github.com/<your-username>/REGRAVA.git
cd REGRAVA

# 2. Add the upstream remote to stay synced with main
git remote add upstream https://github.com/Myparadox-creator/REGRAVA.git
git fetch upstream
git checkout -b <type>/<issue-number>-<short-description> upstream/main
```

#### Branch Naming Convention
Never commit directly to `main`. Name your branch after its issue number and scope:
* `feat/42-add-ssrf-check`
* `fix/57-pr-diff-pagination`
* `docs/19-update-api-examples`
* `test/63-add-contract-tests`

---

## 🏷️ Issue Labels & Difficulty Tiers

Issues are categorized by the Project Admin to help you pick tasks suited to your skill level and ensure accurate ECWoC '27 tracking:

| Label | Meaning / Purpose |
| :--- | :--- |
| `ECWoC27` | Marks official **Elite Coders Winter of Code 2027** issues and PRs. |
| `Level 1` / `good first issue` | **Beginner** — Documentation updates, UI styling tweaks, small bug fixes, or unit tests. |
| `Level 2` | **Intermediate** — New security rules, API endpoints, React components, or integration tests. |
| `Level 3` | **Advanced** — Cross-file AST analysis, GitHub App / webhook flows, or architectural changes. |
| `bug` | Confirmed bug in backend static analysis, API endpoints, or frontend dashboard. |
| `enhancement` | New feature or improvement to REGRAVA, REVA AI Assistant, or Issue Sentinel. |
| `documentation` | Improvements to `README.md`, `docs/`, or inline developer documentation. |
| `security` | Security rules (7-layer analyzer) or application hardening. |
| `backend` / `frontend` / `tests` | Indicates the subsystem primarily affected by the task. |

---

## 🛠️ Local Development Setup

### Prerequisites
* **Python 3.10+** (Tested on Python 3.11, 3.12, and 3.14)
* **Node.js 18+** & **npm**
* **Git CLI**

### 1. Environment Configuration
Copy the sample environment file at the repository root:
```bash
cp .env.example .env
```
> [!NOTE]
> * **Zero-Credential Local Sandbox:** `REGRAVA_ALLOW_DEMO_LOGIN=true` is enabled by default, so you can test the full dashboard, PR analyzer, and demo repositories using **1-Click Demo Login** without creating any OAuth keys.
> * **Optional Keys:** To work on **REVA AI Assistant** locally, set `GEMINI_API_KEY` (or `OPENAI_API_KEY` / `ANTHROPIC_API_KEY`) in `.env`. To test against live GitHub repos, set `GITHUB_TOKEN` in `.env`.
> * **Never commit `.env`, API keys, or private `.pem` keys to Git.**

### 2. Start the Backend (FastAPI)
Open Terminal 1 from the repository root:
```bash
cd backend
python -m venv ../.venv

# Activate virtual environment:
# Windows PowerShell:
..\.venv\Scripts\Activate.ps1
# Linux / macOS:
source ../.venv/bin/activate

pip install -r requirements.txt
pip install pytest pytest-asyncio

python -m uvicorn app.main:app --reload --port 8000
```
The API will run at `http://127.0.0.1:8000` (Swagger Docs at `http://127.0.0.1:8000/api/docs`).

### 3. Start the Frontend (React + Vite)
Open Terminal 2 from the repository root:
```bash
cd frontend
npm install
npm run dev
```
The dashboard will run at `http://localhost:5173` and automatically proxy `/api/*` requests to `http://127.0.0.1:8000`.

### 4. TypeScript AST Subprocess Builder *(Optional)*
If your task modifies `analyzer_ts/analyze.ts`, rebuild its compiled output:
```bash
cd analyzer_ts
npm install
npm run build
```

---

## 🗺️ Project Structure & Key Documentation

Before making architectural changes, read [`PROJECT_BRAIN.md`](PROJECT_BRAIN.md) along with [`docs/architecture.md`](docs/architecture.md) and [`docs/security.md`](docs/security.md).

```text
REGRAVA/
├── backend/
│   ├── main.py                      # Vercel ASGI entrypoint bridge
│   ├── pyproject.toml               # Python project metadata & pytest config
│   ├── requirements.txt             # Backend runtime dependencies
│   ├── app/
│   │   ├── analyzer/                # 7-Layer AST security engine, Pydantic/TS parsers, contract comparator
│   │   ├── api/                     # FastAPI routers (auth, analysis, assistant, github_reviews, issues, security)
│   │   ├── db/session_db.py         # SQLite persistence layer & stateless HMAC fallbacks
│   │   ├── models/                  # Pydantic v2 domain models & schemas
│   │   └── services/                # Business logic (PR reviewer, REVA AI assistant, Issue Sentinel)
│   └── tests/                       # 178 automated pytest unit & integration tests across 16 modules
├── frontend/
│   └── src/
│       ├── components/              # Reusable UI components (Header, Sidebar, Modals)
│       ├── pages/                   # Dashboard pages (Overview, Repos, PullRequests, Issues, REVA AI, Settings)
│       ├── services/api.ts          # Centralized typed API client
│       └── types/index.ts           # Shared TypeScript interfaces
├── analyzer_ts/                     # Node.js TypeScript Compiler API AST extractor
├── examples/                        # Bundled deterministic demo scenarios
├── services/payments/               # Sample multi-language contract testing service
└── docs/                            # Architecture, threat model & supported AST patterns
```

### Great Areas to Contribute
* **7-Layer Security Engine (`backend/app/analyzer/security_analyzer.py`)**: Add low-false-positive AST detectors or refine context-aware middleware verification.
* **Cross-Boundary Contract Comparator (`backend/app/analyzer/`)**: Expand Pydantic-to-TypeScript schema and route extraction rules.
* **REVA AI Assistant (`backend/app/services/assistant_service.py`, `frontend/src/pages/AIAssistantPage.tsx`)**: Improve read-only repository context tools, source citations, and streaming UX.
* **REGRAVA Issue Sentinel (`backend/app/services/issue_verifier_service.py`, `frontend/src/pages/IssuesPage.tsx`)**: Enhance AST symbol grounding and triage reporting.
* **Frontend UX & Accessibility (`frontend/src/`)**: Refine responsive layouts, keyboard navigation, and interactive findings views.
* **Test Coverage (`backend/tests/`, `frontend/src/`)**: Add edge-case unit and integration tests.

---

## 📐 Coding Standards & Security Invariants

### Backend (Python / FastAPI)
1. **Strict Zero-Execution Policy:** REGRAVA inspects untrusted repositories statically. **Never** use `eval()`, `exec()`, dynamic imports (`importlib`) on target repository code, or `shell=True` in `subprocess` calls.
2. **Path Confinement:** Always canonicalize filesystem paths with `Path.resolve()` and check boundaries using `is_relative_to()` before reading repository files.
3. **Secret Redaction & Isolation:** Never return raw tokens, private keys, or internal stack secrets in API responses or logs. Run strings through the secret redactor when reporting findings.
4. **Python 3.12 / Serverless Compatibility:** Keep `from __future__ import annotations` where cross-referenced annotations exist, ensure top-level `app` export remains intact in `backend/main.py`, and keep SQLite operations resilient for ephemeral `/tmp` environments.
5. **Pydantic v2 Schemas:** Define explicit request/response models for all new API routes.

### Frontend (React 18 / TypeScript / Tailwind CSS)
1. **Strict TypeScript:** Avoid `any` wherever practical; add shared domain types in [`frontend/src/types/index.ts`](frontend/src/types/index.ts) and API helpers in [`frontend/src/services/api.ts`](frontend/src/services/api.ts).
2. **Preserve the Obsidian Black Design System:**
   * Primary background: `#08090C`
   * Elevated cards / surfaces: `#111318` / `#15181F`
   * Brand purple accent: `#7657FF`
3. **Responsive First:** Ensure views work cleanly across desktop and mobile (`360px+` viewports) without horizontal overflow.

---

## 📝 Commit Message Convention

This repository follows **Conventional Commits**. Keep commits atomic and descriptive:

```text
<type>(<scope>): <concise imperative summary>
```

Common types: `feat`, `fix`, `docs`, `test`, `refactor`, `chore`, `style`.

**Examples:**
* `feat(analyzer): detect unvalidated SSRF calls in httpx AsyncClient`
* `fix(auth): preserve authorized repositories across serverless sessions`
* `docs(contributing): clarify ECWoC 2027 issue assignment rules`
* `test(reviewer): add regression test for duplicate commit review prevention`

---

## 🧪 Testing & Verification

Before opening a Pull Request, **all existing tests and builds must pass**, and any new feature or bug fix should include corresponding tests.

### 1. Backend Test Suite (Pytest)
Run all **178 backend unit & integration tests** from the repository root (with `.venv` activated):
```bash
python -m pytest backend/tests -v
```
*(Or from inside `backend/`: `python -m pytest tests -v`)*

### 2. Frontend Unit Tests & Production Build
Verify Vitest tests and run TypeScript type-checking + Vite production bundling:
```bash
cd frontend
npm test -- --run
npm run build
```

---

## 📬 Pull Request Checklist

When your changes are ready and verified:

1. Rebase or merge the latest `upstream/main` into your branch and resolve any conflicts.
2. Push your branch to your fork:
   ```bash
   git push origin <your-branch-name>
   ```
3. Open a Pull Request against `Myparadox-creator/REGRAVA` (`main` branch) and include:
   * **Linked Issue:** `Closes #<issue-number>` or `Fixes #<issue-number>` in the PR description (required for ECWoC '27 tracking).
   * **Summary of Changes:** Concise explanation of what was modified and why.
   * **Verification Evidence:** Output showing `pytest` and `npm test` / `npm run build` passed.
   * **Screenshots / Recordings:** Attached for any frontend UI changes.
4. Keep changes focused on the assigned issue—avoid formatting unrelated files or committing build artifacts/local databases (`*.db`, `.env`).
5. Respond constructively to CI checks (`.github/workflows/reposentinel.yml`) and review feedback from Mentors or the Project Admin.

---

## 🙋 Getting Help & License

* **Questions or Clarifications?** Tag **@Myparadox-creator** directly on the relevant GitHub Issue or open a question in the repository Discussions/Issues.
* **License:** By contributing to REGRAVA, you agree that your contributions will be licensed under the [**MIT License**](LICENSE).

<div align="center">
<br/>

**Happy Contributing in ECWoC '27!** 🎉  
*Maintained by Project Admin **Aditya R. Satapathy** ([@Myparadox-creator](https://github.com/Myparadox-creator))*

</div>
