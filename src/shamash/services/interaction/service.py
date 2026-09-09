"""Asking the user something, in one place.

A question is a mapping::

    {"name": "strategy",
     "question": "'sol' already has 2 orbits.",
     "options": {"add": "add another", "regenerate": "respace them"},
     "default": "add"}

`options` is an ordered value -> label mapping rendered as a numbered menu;
the answer is the value, never the label. Without `options` the question is
free input. `ask` takes a list of them and returns `{name: answer}`, so a
service that needs three things asks once and gets one dict back.

Answers are **strings**. This module collects text and knows nothing about
what a field holds; coercion belongs to the caller that knows the field's
type and unit -- which is `CreateService`, since it is reading the same
metadata to build the question in the first place.

Nothing here is imported by a service that might run under HTTP. Services
take an `ask` callable instead (see `refuse_to_ask`), and only `cli.py`
hands them this one -- a uvicorn worker blocked on stdin never returns, so
"the CLI asks" has to be an injected capability rather than a call.
"""

from __future__ import annotations

import sys

from rich.console import Console
from rich.prompt import Prompt

import shamash as sh


def refuse_to_ask(questions: list) -> dict:
    """The default asker: report what would have been asked, and stop.

    Used wherever there is no terminal to ask at -- an HTTP request, a
    piped run, a cron job. Raising beats returning a default: every
    question this codebase asks exists precisely because no answer is
    safe to assume.
    """
    raise sh.core.exceptions.AdditionalInputRequiredError(questions)


class InteractionService:
    """Prompts on a terminal. The only place in the package that reads stdin."""

    def __init__(self, answers: dict | None = None, console: Console | None = None):
        """answers: replies given up front, by question name, so a run can
        be scripted end to end (`--answer strategy=add`). Only what is left
        over is actually asked, which is what lets the same command work
        both at a terminal and in a pipeline.
        """
        self.answers = dict(answers or {})
        self.console = console or Console(stderr=True)

    def ask(self, questions: list) -> dict:
        """Ask each question in order; return {name: answer as text}.

        The terminal check is per *unanswered* question, not up front: a
        run that pre-answered everything has nothing to ask and must work
        with no terminal at all. Whatever is left when there is no terminal
        goes to `refuse_to_ask`, so it fails naming what it needed instead
        of blocking on a read that will never return.
        """
        pending = [q for q in questions if q["name"] not in self.answers]
        if pending and not sys.stdin.isatty():
            refuse_to_ask(pending)
        return {q["name"]: self._answer(q) for q in questions}

    def _answer(self, question: dict) -> str:
        """A pre-seeded answer, checked against the menu, or a prompt."""
        name = question["name"]
        if name not in self.answers:
            return self._ask_one(question)
        answer = self.answers[name]
        options = question.get("options")
        if options and answer not in options:
            raise sh.core.exceptions.InvalidAnswerError(name, answer, sorted(options))
        return answer

    def _ask_one(self, question: dict) -> str:
        """One question: a numbered menu if it has options, else free input.

        Prompting goes to **stderr**, like every other message the CLI
        writes, so `shamash create ... -p > world.yml` still redirects only
        the world.
        """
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
