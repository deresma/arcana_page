"""Base class of every agent.

OOP notes:
- Agent is an abstract class; it cannot be instantiated directly (Abstraction).
- Every corporate role inherits from this class (Inheritance).
- act() is implemented differently by each role; Company gives all of them the
  same command (Polymorphism).
- The model client and the system prompt are private fields that cannot be
  changed from outside (Encapsulation).
"""

from __future__ import annotations

import json
import logging
from abc import ABC, abstractmethod
from pathlib import Path

from arcana.llm_clients import LLMClient, LLMError
from arcana.messages import Message

PROMPTS_DIR = Path(__file__).resolve().parents[2] / "prompts"


class AgentOutputError(Exception):
    """Raised when an agent cannot produce output that follows the contract."""


class Agent(ABC):
    # Subclasses provide their own values (class-level override).
    ROLE: str = "Undefined role"
    DEPARTMENT: str = "Undefined department"
    PROMPT_FILE: str = ""
    TEMPERATURE: float = 0.3

    def __init__(self, name: str, client: LLMClient):
        self.__name = name
        self.__client = client
        prompt_path = PROMPTS_DIR / self.PROMPT_FILE
        if not prompt_path.is_file():
            raise FileNotFoundError(f"System prompt not found: {prompt_path}")
        self.__system_prompt = prompt_path.read_text(encoding="utf-8")
        self._log = logging.getLogger("arcana")

    # --- read-only identity ---
    @property
    def name(self) -> str:
        return self.__name

    @property
    def role(self) -> str:
        return self.ROLE

    @property
    def model_label(self) -> str:
        return self.__client.label

    def __str__(self) -> str:
        return f"{self.name} ({self.ROLE}, {self.model_label})"

    # --- the shared command every role implements in its own way ---
    @abstractmethod
    def act(self, message: Message) -> Message:
        """Processes the incoming message according to the role and returns a new message."""

    # --- helper shared by subclasses ---
    def _ask_llm(self, task: dict) -> dict:
        """Sends the task to the model as JSON and returns the JSON answer as a dict."""
        user_content = json.dumps(task, ensure_ascii=False, indent=2)
        for attempt in (1, 2):
            raw = self.__client.generate(self.__system_prompt, user_content,
                                         json_mode=True, temperature=self.TEMPERATURE)
            try:
                return json.loads(_strip_code_fence(raw))
            except json.JSONDecodeError:
                self._log.warning("     \033[33m⚠ %s returned invalid JSON, asking again (attempt %d)\033[0m",
                                  self.name, attempt)
                user_content += "\n\nIMPORTANT: Return only a valid JSON object."
        raise AgentOutputError(f"{self.name} could not produce valid JSON.")


def _strip_code_fence(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else text
        text = text.rsplit("```", 1)[0]
    return text.strip()


__all__ = ["Agent", "AgentOutputError", "LLMError"]
