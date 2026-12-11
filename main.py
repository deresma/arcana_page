"""Arcana & Page - entry point.

Run:       python main.py
Scenario:  data/scenario.json  (two rounds: reader request + feedback)
Log:       logs/run_YYYYMMDD_HHMMSS.log
"""

from __future__ import annotations

import json
import logging
import os
import sys
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

from arcana.agents import (CatalogEngineer, ComplianceOfficer, ContentEditor,
                           CurationDirector, ReaderExperienceSpecialist)
from arcana.catalog import Catalog
from arcana.company import Company
from arcana.console import BOLD, CYAN, DIM, GREEN, MAGENTA, PlainFormatter, c
from arcana.llm_clients import ConfigError, clients_from_env

ROOT = Path(__file__).resolve().parent


def setup_logging() -> Path:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # so special characters print correctly on Windows
    log_dir = ROOT / "logs"
    log_dir.mkdir(exist_ok=True)
    log_path = log_dir / f"run_{datetime.now():%Y%m%d_%H%M%S}.log"
    logger = logging.getLogger("arcana")
    logger.setLevel(logging.DEBUG)
    if os.name == "nt":
        os.system("")                           # enables colour codes in the Windows console
    console = logging.StreamHandler(sys.stdout)
    console.setLevel(logging.INFO)              # readable summary only on screen
    console.setFormatter(logging.Formatter("%(message)s"))
    file = logging.FileHandler(log_path, encoding="utf-8")
    file.setLevel(logging.DEBUG)                # detailed JSON record of every step in the file
    file.setFormatter(PlainFormatter("%(message)s"))
    logger.addHandler(console)
    logger.addHandler(file)
    return log_path


def build_company() -> Company:
    """Builds the company: this is where each agent's model is chosen."""
    gemini, groq = clients_from_env()
    catalog = Catalog(ROOT / "data" / "catalog.json")
    return Company(
        director=CurationDirector(gemini, catalog.trope_labels),   # Gemini: nuance, interpretation
        engineer=CatalogEngineer(groq, catalog),                    # Groq: fast structured selection
        compliance=ComplianceOfficer(groq, catalog),                # Groq: short justification text
        editor=ContentEditor(gemini, catalog),                      # Gemini: creative writing
        reader_experience=ReaderExperienceSpecialist(groq),         # Groq: feedback classification
        trope_labels=catalog.trope_labels,                          # readable trope names on screen
    )


def print_collection(log: logging.Logger, msg) -> None:
    p = msg.payload
    line = c("═" * 72, MAGENTA)
    log.info("")
    log.info(line)
    log.info("  %s", c(p["collection_title"], BOLD, MAGENTA))
    log.info(line)
    log.info(p["intro"])
    for n, item in enumerate(p["items"], 1):
        plan = item["reading_plan"]
        log.info("")
        log.info("%s %s",
                 c(f"{n}) {item['series_title']}", BOLD),
                 c(f"— {item['author']}  |  {item['price_try']} TRY  |  ~{plan['total_days']} days "
                   f"({plan['daily_pages']} pages/day)", DIM))
        log.info("   %s", item.get("blurb", ""))
        log.info("   %s %s", c("Reading guide:", CYAN), item.get("reading_guide", ""))
        log.info("   %s %s", c("Pause point:", CYAN), item.get("pause_point", ""))
    log.info("")
    log.info(c(f"Total: {p['total_try']:.0f} TRY / Budget: {p['budget_try']:.0f} TRY", GREEN))
    log.info(p["closing"])
    log.info(line)


def banner(log: logging.Logger, title: str, text: str) -> None:
    log.info("")
    log.info(c("▌ " + title, BOLD, CYAN))
    log.info(c(f'  "{text}"', DIM))


def main() -> int:
    log_path = setup_logging()
    log = logging.getLogger("arcana")
    load_dotenv(ROOT / ".env")
    scenario = json.loads((ROOT / "data" / "scenario.json").read_text(encoding="utf-8"))

    try:
        company = build_company()
    except ConfigError as exc:
        log.error("Configuration error: %s", exc)
        return 1

    log.info(c(f"{Company.NAME} — agentic curation studio", BOLD, MAGENTA))
    log.info(c("Run: " + datetime.now().strftime("%d.%m.%Y %H:%M:%S"), DIM))
    log.info("Team:")
    for agent in company.agents:
        log.info("  • %-36s %s", agent.name, c(f"{agent.role} · {agent.model_label}", DIM))

    reader = scenario["reader_name"]
    try:
        banner(log, f"ROUND 1 — {reader}'s request", scenario["round_1_request"])
        first = company.run_request(scenario["round_1_request"])
        print_collection(log, first)

        banner(log, f"ROUND 2 — {reader}'s feedback", scenario["round_2_feedback"])
        second = company.run_feedback(scenario["round_2_feedback"], first)
        print_collection(log, second)
    except KeyboardInterrupt:
        log.error("")
        log.error("RUN STOPPED BY THE USER (Ctrl+C).")
        log.error("Log file: %s", log_path)
        return 1
    except Exception as exc:  # LLMError, AgentOutputError etc. are reported with a clear message
        log.error("")
        log.error("RUN STOPPED: %s: %s", type(exc).__name__, exc)
        log.debug("Details:", exc_info=True)
        log.error("Log file: %s", log_path)
        return 1

    log.info("")
    log.info("Scenario completed. Log file: %s", log_path.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
