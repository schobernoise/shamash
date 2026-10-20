from __future__ import annotations

import os
import sys

from rich.console import Console
from rich.prompt import Prompt

import shamash as sh


def stdin_is_terminal() -> bool:
    if not sys.stdin.isatty():
        return False
    if os.name != "nt":
        return True
    import ctypes
    import msvcrt

    handle = msvcrt.get_osfhandle(sys.stdin.fileno())
    mode = ctypes.c_ulong()
    return bool(ctypes.windll.kernel32.GetConsoleMode(handle, ctypes.byref(mode)))


def refuse_to_ask(questions: list) -> dict:
    raise sh.core.exceptions.AdditionalInputRequiredError(questions)


class InteractionService:
    def __init__(self, answers: dict | None = None, console: Console | None = None):
        self.answers = dict(answers or {})
        self.console = console or Console(stderr=True)

    def ask(self, questions: list) -> dict:
        pending = [q for q in questions if q["name"] not in self.answers]
        if pending and not stdin_is_terminal():
            refuse_to_ask(pending)
        return {q["name"]: self._answer(q) for q in questions}

    def _answer(self, question: dict) -> str:
        name = question["name"]
        if name not in self.answers:
            return self._ask_one(question)
        answer = self.answers[name]
        options = question.get("options")
        if options and answer not in options:
            raise sh.core.exceptions.InvalidAnswerError(name, answer, sorted(options))
        return answer

    def _ask_one(self, question: dict) -> str:
        self.console.print(question["question"])
        options = question.get("options")
        if not options:
            return Prompt.ask(
                "  >", default=question.get("default"), console=self.console
            )
        values = list(options)
        for number, value in enumerate(values, 1):
            self.console.print("  {}) {}".format(number, options[value]))
        default = question.get("default")
        choice = Prompt.ask(
            "  >",
            choices=[str(n) for n in range(1, len(values) + 1)],
            default=str(values.index(default) + 1) if default in values else None,
            console=self.console,
        )
        return values[int(choice) - 1]
