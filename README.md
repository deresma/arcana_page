# Arcana & Page: An Agentic Romantasy Curation Studio

**GitHub:** https://github.com/deresma/arcana_page

**Course:** YBS316 Object-Oriented Programming, Piri Reis University, 2026–2027 Fall
**Student:** Esmanur Dere, 20230305003, Section 1

Arcana & Page is a fictional company that curates spoiler-free, boutique ebook collections for romantasy readers based on their mood, reading pace and favourite tropes. Its employees are 5 AI agents modelled in object-oriented Python. The agents use two different language model providers (Google Gemini and Groq).

> Every book, series, author and publisher in the catalog is fictional.

## Team

| Agent | Corporate department | Model |
|---|---|---|
| Curation & Strategy Director | Executive Management & Strategy | Google Gemini |
| Catalog & Recommendation Engineer | IT, Data & Product | Groq (gpt-oss-120b) |
| License & Budget Compliance Officer | Finance, Legal & HR | Groq (gpt-oss-120b) |
| Content & Experience Editor | Sales, Marketing & Customer Relations | Google Gemini |
| Community & Reader Experience Specialist | Operations & Sector-Specific | Groq (gpt-oss-120b) |

The `Company` class manages the flow of work between agents (Orchestrator / Facade).

## Requirements
- Python 3.11 or later (the google-genai library requires 3.11)
- A free Google Gemini API key: https://aistudio.google.com/apikey
- A free Groq API key: https://console.groq.com/keys

## Setup (Windows / PowerShell)

```powershell
# 1) Go to the project folder
cd arcana_page

# 2) Create and activate a virtual environment
python -m venv .venv
.venv\Scripts\Activate.ps1

# 3) Install the libraries
pip install -r requirements.txt

# 4) Create the key file and write your keys into .env
copy .env.example .env
```

On macOS / Linux, step 2 is `python3 -m venv .venv && source .venv/bin/activate` and step 4 is `cp .env.example .env`.

`.env` is listed in `.gitignore` and is never pushed to GitHub. No key appears in the code or the report.

## Running

```powershell
python main.py
```

The program runs the two-round scenario in `data/scenario.json`:
1. **Round 1:** Reader request → Director (brief) → Catalog Engineer (candidates) → Compliance Officer (license/budget) → Editor (collection)
2. **Round 2:** Reader feedback → Reader Experience Specialist (revision request) → Director (new brief) → ... → new collection

The terminal shows a short, coloured summary of every step. A detailed JSON record of every step (which agent, which model, what it received, what it produced) is written to `logs/run_YYYYMMDD_HHMMSS.log`.

To try a different reader, edit the two texts in `data/scenario.json` and run again.

## Project structure

```
main.py                     Entry point: builds the company and runs the scenario
arcana/
  company.py                Company: routing table and workflow (Facade / Orchestrator)
  messages.py               Message: immutable message contract between agents
  console.py                Terminal presentation (colours; written to the log without colours)
  llm_clients.py            LLMClient → GeminiClient, GroqClient
  catalog.py                Catalog: fictional catalog repository, reading-time calculation
  compliance_rules.py       ComplianceRule → LicenseRule, BudgetRule; BudgetGuard
  agents/
    base.py                 Agent: abstract base class
    director.py             CurationDirector
    catalog_engineer.py     CatalogEngineer
    compliance.py           ComplianceOfficer
    editor.py               ContentEditor
    reader_experience.py    ReaderExperienceSpecialist
prompts/                    Each agent's system prompt (separate files)
data/catalog.json           18 fictional series
data/scenario.json          Sample scenario texts
logs/                       Run logs
docs/                       Report
```

## Where the OOP concepts are in the code

| Concept | Where |
|---|---|
| Class and object | `main.build_company()` creates one object from each agent class |
| Inheritance | `Agent` → 5 role classes; `LLMClient` → `GeminiClient`, `GroqClient`; `ComplianceRule` → `LicenseRule`, `BudgetRule` |
| Encapsulation | `Agent.__client` and `__system_prompt`; `BudgetGuard.__limit` (no setter); `Catalog.__series` (spoiler notes never leave it); `Message` is frozen and read-only |
| Polymorphism | `Company` gives every agent the same `act(message)` command and each role carries it out differently; `client.generate()`; `rule.check()` |
| Abstraction | `Agent`, `LLMClient` and `ComplianceRule` are abstract classes (`abc.ABC`) |

## Troubleshooting
- **`GEMINI_API_KEY not found`**: the `.env` file is missing or the key is empty.
- **Model not found (404)**: free model names change from time to time. Replace `GEMINI_MODEL` / `GROQ_MODEL` in `.env` with a name from the provider's current model list.
- **429 / quota error**: the free quota may be used up. The program waits and retries a few times. If it persists, wait a few minutes.
- **PowerShell script execution error**: run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once.
