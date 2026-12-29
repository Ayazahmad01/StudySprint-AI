<div align="center">
  <img src="docs/project-cover.svg" alt="StudySprint AI project cover" width="100%">
</div>

[![Offline Python tests](https://github.com/Ayazahmad01/StudySprint-AI/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Ayazahmad01/StudySprint-AI/actions/workflows/ci.yml)

# StudySprint AI

**Learn something today. Take your next step tomorrow.**

An AI-powered learning companion for understanding concepts, practising through quizzes, reviewing mistakes and deciding what to study next.

Python · Streamlit · Amazon Bedrock Mantle · OpenAI Python SDK

[Capabilities](#capabilities) · [Interface](#interface) · [Architecture](#architecture) · [Quick start](#quick-start) · [Verification](#verification)

## Capabilities

| Learning workflow | What it provides |
| --- | --- |
| **Explain a topic** | Topic explanations, practical examples, common mistakes, a practice exercise and a next-step recommendation. |
| **Create a quiz** | Interactive multiple-choice practice by subject, topic and difficulty; question counts from 1 to 200, generated in batches. |
| **Review and improve** | Automatic scoring, percentages, correct answers, explanations, study recommendations and a retry option. |
| **Validate questions** | JSON parsing, field/type validation, non-empty distinct options, answer-key checks and exact/near-duplicate detection. |

## Interface

Repository screenshots provide a visual reference for the learning and quiz workflows.

<p align="center">
  <img src="screenshots/Main.jpg" alt="StudySprint AI interface screenshot" width="780">
</p>

| Quiz workflow | Results |
| --- | --- |
| <img src="screenshots/Quiz1.jpg" alt="Quiz interface screenshot" width="420"> | <img src="screenshots/Quiz_Result.jpg" alt="Quiz results screenshot" width="420"> |

[Browse all repository screenshots](screenshots/)

## Architecture

```mermaid
flowchart TD
    UI["Streamlit: choose subject, topic and difficulty"] --> Mode{"Learning activity"}
    Mode -->|Explain| LP["Lesson prompt"]
    LP --> API["OpenAI-compatible Bedrock Mantle endpoint"]
    API --> L["Lesson response"]
    Mode -->|Quiz| QP["Question-batch prompt"]
    QP --> QB["Bedrock Mantle model response"]
    QB --> V["Parse JSON, validate, deduplicate"]
    V -->|Invalid or insufficient: retry limit| QP
    V -->|Accepted| S["Session-state quiz"]
    S --> A["Learner answers and submits"]
    A --> R["Score, explanations and next steps"]
```

Quiz generation runs in batches of up to five questions. Invalid or duplicate candidates are rejected; Unicode letters, numeric expressions and inline code are preserved when detecting duplicates. The generator has up to three attempts per batch and reports an error if it cannot collect the requested number of valid questions. Validation checks structure and consistency, but does not independently verify the factual accuracy of generated content.

## Quick start

### Prerequisites

- Python 3.11 (the repository's optional development container uses Python 3.11), or a compatible local Python environment.
- Access to an Amazon Bedrock Mantle OpenAI-compatible endpoint, a supported model and a valid API key. A configured AWS account is required for actual model requests; usage may incur charges.

```bash
git clone https://github.com/Ayazahmad01/StudySprint-AI.git
cd StudySprint-AI
python -m venv .venv
```

Activate the virtual environment:

| Platform | Command |
| --- | --- |
| Windows PowerShell | `.\.venv\Scripts\Activate.ps1` |
| macOS / Linux | `source .venv/bin/activate` |

```bash
python -m pip install -r requirements.txt
```

Copy the provided [.env.example](.env.example) to a local `.env` file:

| Platform | Command |
| --- | --- |
| Windows PowerShell | `Copy-Item .env.example .env` |
| macOS / Linux | `cp .env.example .env` |

Enter your own credentials locally, then start the application:

```bash
streamlit run app.py
```

### Configuration

| Variable | Purpose |
| --- | --- |
| `OPENAI_API_KEY` | Required Bedrock Mantle API key used by the OpenAI client. |
| `OPENAI_BASE_URL` | Bedrock Mantle OpenAI-compatible API endpoint. |
| `BEDROCK_MODEL_ID` | Model identifier for inference. |
| `AWS_REGION` | Region value included in the example configuration; select a matching endpoint and model for your account. |

The current application reads settings from environment variables first, then Streamlit Secrets if available. The example uses the `eu-north-1` endpoint and `openai.gpt-oss-120b`; confirm those settings are available for your account before using them. Never commit real API keys, passwords or secret configuration files.

## Project structure

| Path | Purpose |
| --- | --- |
| [app.py](app.py) | Streamlit interface, client setup, prompting and scoring. |
| [quiz_helpers.py](quiz_helpers.py) | Quiz parsing, validation, deduplication and batch-generation logic. |
| [tests/](tests/) | Offline regression tests using mocked model responses. |
| [test_bedrock.py](test_bedrock.py) | Configuration check with an explicit opt-in live Bedrock Mantle request. |
| [requirements.txt](requirements.txt) | Python application dependencies. |
| [.env.example](.env.example) | Configuration template with a placeholder key. |
| [screenshots/](screenshots/) | Committed interface screenshots. |
| [.devcontainer/](.devcontainer/) | Optional development environment configuration. |

## Verification

Run a syntax-only check without making a model request:

```bash
python -m py_compile app.py test_bedrock.py
```

The configuration check uses the same environment variable names and defaults as the app, without contacting the model or printing keys:

```bash
python test_bedrock.py
```

To make one actual connection check, explicitly opt in after checking your endpoint/model access and usage costs:

```bash
python test_bedrock.py --live
```

A failed check exits nonzero; no automatic retries are made.

For authorized live testing:

1. Choose a subject, difficulty and a small topic; verify a non-empty explanation.
2. Generate a short quiz; confirm each question has four distinct choices and a valid answer key.
3. Submit answers and inspect the score, explanations and recommendations.
4. Try an empty topic or invalid credentials; check the application's error messages.
5. Review generated explanations and answers against reliable study materials.

For the offline regression suite (no Bedrock credentials or network requests needed):

```bash
python -m unittest discover -s tests -v
```

The suite checks field validation, malformed JSON recovery, Unicode/code/math duplicate handling, retry limits and opt-in diagnostic behavior with mocked model responses. These checks do not guarantee AI-generated content is factually correct.

## Project status

StudySprint AI is a learning-focused prototype. AI-generated explanations and questions should be reviewed for accuracy. Generated response quality and service availability depend on the selected model. Avoid submitting sensitive or personal data to the hosted inference endpoint.

---

Developed by [Ayaz Ahmad](https://github.com/Ayazahmad01).
