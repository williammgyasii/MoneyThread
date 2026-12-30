import datetime as dt
from dataclasses import dataclass, field
from typing import Literal

# Answered from a tool; nothing on the menu fits; or the model's tool use went wrong.
Outcome = Literal["answered", "chat", "unclear"]


@dataclass(frozen=True)
class Earlier:
    """A turn from earlier in the conversation, with the answer's amounts that matched nothing Coin was given."""

    question: str
    answer: str
    unmatched: tuple[str, ...] = ()


@dataclass(frozen=True)
class ToolUse:
    """One page an answer read, so he can check it there: "Categories, November 2026"."""

    page: str
    month: dt.date | None = None


@dataclass(frozen=True)
class Answer:
    text: str
    used: list[ToolUse]
    outcome: Outcome
    # What the answer took from the page he's on ("December 2026"), when the question left it out.
    from_page: list[str] = field(default_factory=list)
    note: str | None = None
    # Questions Coin can answer, offered when it couldn't answer this one.
    examples: list[str] = field(default_factory=list)
    # Dollar amounts in the text that no page, and nothing he said, gave Coin; the panel warns about them.
    unmatched: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Step:
    """A tool is running: the panel says where Coin is looking."""

    page: str
    month: dt.date | None = None


@dataclass(frozen=True)
class Text:
    """A piece of the answer, as the model writes it."""

    text: str


@dataclass(frozen=True)
class Done:
    """The whole answer; its text is the one to keep, even where the streamed words said something else."""

    answer: Answer


Event = Step | Text | Done
