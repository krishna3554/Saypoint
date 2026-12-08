import threading
import time
from dataclasses import dataclass, field
from enum import StrEnum
from uuid import uuid4


class State(StrEnum):
    IDLE = "Ready"
    CONSENT = "Share this screen?"
    CAPTURING = "Choose a display"
    THINKING = "Thinking"
    ANSWER = "Answer"
    ERROR = "Needs attention"


@dataclass
class Turn:
    query: str
    turn_id: str = field(default_factory=lambda: uuid4().hex)
    deadline: float = field(default_factory=lambda: time.monotonic() + 20)
    cancelled: threading.Event = field(default_factory=threading.Event)
    consented: bool = False

    def check(self):
        if self.cancelled.is_set():
            raise InterruptedError("Turn cancelled")
        if time.monotonic() >= self.deadline:
            raise TimeoutError("Question timed out. Try again.")


class Session:
    def __init__(self):
        self.turn: Turn | None = None
        self.state = State.IDLE

    def begin(self, query: str) -> Turn:
        self.cancel()
        self.turn = Turn(query=query.strip())
        self.state = State.CONSENT
        return self.turn

    def allow(self) -> Turn:
        if self.state != State.CONSENT or self.turn is None:
            raise PermissionError("A new question needs one-frame consent")
        self.turn.check()
        self.turn.consented = True
        self.state = State.CAPTURING
        return self.turn

    def accepts(self, turn_id: str) -> bool:
        return bool(
            self.turn
            and self.turn.turn_id == turn_id
            and not self.turn.cancelled.is_set()
            and time.monotonic() < self.turn.deadline
        )

    def cancel(self):
        if self.turn:
            self.turn.cancelled.set()
        self.turn = None
        self.state = State.IDLE
