"""The Arcana & Page company: the Orchestrator that brings the agents together.

OOP notes (course role #01 CEO - Facade & Orchestrator):
- The outside world (main.py) only talks to Company: run_request() and run_feedback().
- Agents never know each other. The type of each message decides, via a routing
  table, which agent will handle it.
- Company never does an agent's work itself; it only routes and keeps records.
"""

from __future__ import annotations

import json
import logging

from arcana.agents import (Agent, CatalogEngineer, ComplianceOfficer, ContentEditor,
                           CurationDirector, ReaderExperienceSpecialist)
from arcana.console import BOLD, CYAN, DIM, ENDING, GREEN, MAGENTA, RED, TONE, YELLOW, c
from arcana.messages import Message, MessageType


class Company:
    NAME = "Arcana & Page"
    MIN_APPROVED = 2      # minimum number of approved series for a collection
    MAX_RESEARCH = 1      # how many times work can be sent back to the Catalog when approvals are short

    def __init__(self, director: CurationDirector, engineer: CatalogEngineer,
                 compliance: ComplianceOfficer, editor: ContentEditor,
                 reader_experience: ReaderExperienceSpecialist, trope_labels: dict | None = None):
        self.__agents: list[Agent] = [director, engineer, compliance, editor, reader_experience]
        self.__routes: dict[MessageType, Agent] = {
            MessageType.READER_REQUEST: director,
            MessageType.REVISION_REQUEST: director,
            MessageType.BRIEF: engineer,
            MessageType.CANDIDATES: compliance,
            MessageType.APPROVED_LIST: editor,
            MessageType.FEEDBACK: reader_experience,
        }
        self.__step = 0
        self.__trope_labels = dict(trope_labels or {})
        self._log = logging.getLogger("arcana")

    @property
    def agents(self) -> tuple[Agent, ...]:
        return tuple(self.__agents)

    # ------------------------------------------------------------------ public interface
    def run_request(self, reader_text: str) -> Message:
        msg = Message(MessageType.READER_REQUEST, "Reader", {"text": reader_text})
        return self._process(msg)

    def run_feedback(self, feedback_text: str, previous_collection: Message) -> Message:
        msg = Message(MessageType.FEEDBACK, "Reader", {
            "feedback": feedback_text,
            "previous_collection": dict(previous_collection.payload),
        })
        return self._process(msg)

    # ------------------------------------------------------------------ internal flow
    def _process(self, msg: Message) -> Message:
        research_left = self.MAX_RESEARCH
        while msg.msg_type is not MessageType.COLLECTION:
            if msg.msg_type is MessageType.COMPLIANCE_REPORT:
                msg, research_left = self._decide_after_compliance(msg, research_left)
                continue
            agent = self.__routes[msg.msg_type]
            msg = self._dispatch(agent, msg)
        return msg

    def _dispatch(self, agent: Agent, msg: Message) -> Message:
        self.__step += 1
        self._log.info("")
        self._log.info("%s %s  %s",
                       c(f"[{self.__step:02d}]", BOLD, CYAN), c(agent.name, BOLD),
                       c(f"{agent.role} · {agent.model_label}  ←  {msg.msg_type.value}", DIM))
        out = agent.act(msg)            # the same command for every agent: polymorphism
        for line in _screen_lines(out, self.__trope_labels):  # short summary on screen
            self._log.info("     %s", line)
        # detailed record in the log file
        self._log.debug("     output: %s", out.msg_type.value)
        self._log.debug(_indent(json.dumps(_summary(out), ensure_ascii=False, indent=2)))
        return out

    def _decide_after_compliance(self, report: Message, research_left: int) -> tuple[Message, int]:
        approved = report.get("approved")
        if len(approved) >= self.MIN_APPROVED or research_left == 0:
            if not approved:
                raise RuntimeError("No series passed the compliance check; no collection could be built.")
            self._log.info("")
            self._log.info("%s %d approved series → routing to the Editor",
                           c("[ORCHESTRATOR]", BOLD, MAGENTA), len(approved))
            return Message(MessageType.APPROVED_LIST, Company.NAME, dict(report.payload)), research_left

        exclude = set(report.get("exclude_ids", [])) | {r["id"] for r in report.get("rejected")}
        self._log.info("")
        self._log.info("%s %s", c("[ORCHESTRATOR]", BOLD, MAGENTA),
                       c(f"Only {len(approved)} series approved (at least {self.MIN_APPROVED} needed) "
                         "→ sending back to the Catalog, excluding rejected series", YELLOW))
        retry = Message(MessageType.BRIEF, Company.NAME,
                        {"brief": report.get("brief"), "exclude_ids": sorted(exclude)})
        return retry, research_left - 1


def _screen_lines(msg: Message, labels: dict) -> list[str]:
    """Readable summary lines shown in the terminal."""
    p, t = msg.payload, msg.msg_type
    if t is MessageType.BRIEF:
        b = p["brief"]
        lines = [f"Brief: line {c(TONE.get(b['collection_line'], b['collection_line']), BOLD)} · "
                 f"ending at most {c(ENDING.get(b['max_ending_weight'], b['max_ending_weight']), BOLD)} · "
                 f"{b['daily_pages']} pages/day · {b['budget_try']:.0f} TRY",
                 f"Tropes: {', '.join(labels.get(t, t) for t in b['preferred_tropes'])}"]
        if p.get("exclude_ids"):
            lines.append(c(f"To exclude: {', '.join(p['exclude_ids'])}", YELLOW))
        return lines
    if t is MessageType.CANDIDATES:
        return [f"Selected {len(p['candidates'])} candidates:"] + [
            f"  • {cand.get('series_title', cand['id'])}" for cand in p["candidates"]]
    if t is MessageType.COMPLIANCE_REPORT:
        lines = [c(f"✓ {a['series_title']} ({a['price_try']} TRY)", GREEN) for a in p["approved"]]
        lines += [c(f"✗ {r['series_title']} — {r['reason_code']}", RED) for r in p["rejected"]]
        lines.append(f"Budget: {p['total_try']:.0f} / {p['budget_try']:.0f} TRY")
        return lines
    if t is MessageType.COLLECTION:
        return [c(f"Collection ready: \"{p['collection_title']}\" ({len(p['items'])} series)", GREEN)]
    if t is MessageType.REVISION_REQUEST:
        r = p["revision"]
        lines = [f"Reader's objection: {r.get('issue_type')} · keep: {', '.join(r.get('keep', [])) or '-'}"]
        if p.get("excluded_titles"):
            lines.append(c(f"Series to remove: {', '.join(p['excluded_titles'])}", YELLOW))
        lines.append(f"Request: {r.get('request', '')}")
        return lines
    return [t.value]


def _summary(msg: Message) -> dict:
    """Readable summary of a message for the log (the brief is not repeated at every step)."""
    p = msg.payload
    t = msg.msg_type
    if t is MessageType.BRIEF:
        return {"brief": p["brief"], "exclude_ids": p.get("exclude_ids", [])}
    if t is MessageType.CANDIDATES:
        return {"candidates": p["candidates"]}
    if t is MessageType.COMPLIANCE_REPORT:
        return {"approved": [(a["id"], a["series_title"], a["price_try"]) for a in p["approved"]],
                "rejected": [(r["id"], r["series_title"], r["reason_code"]) for r in p["rejected"]],
                "total_try": p["total_try"], "budget_try": p["budget_try"],
                "summary": p["summary"], "notes": p["notes"]}
    if t is MessageType.COLLECTION:
        return {"collection_title": p["collection_title"],
                "items": [(i["id"], i["series_title"]) for i in p["items"]]}
    if t is MessageType.REVISION_REQUEST:
        return {"revision": p["revision"], "exclude_ids": p["exclude_ids"]}
    return dict(p)


def _indent(text: str) -> str:
    return "\n".join("         " + line for line in text.splitlines())
