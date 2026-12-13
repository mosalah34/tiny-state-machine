"""Table-driven finite state machine.

Order of work inside a transition, fixed here so it is predictable:

1. the exit hook of the current state runs;
2. the current state becomes the target;
3. the transition action runs;
4. the enter hook of the new state runs.

The state changes before the action runs, so an action that raises leaves the
machine in the target state. A half-applied transition is worse than a visible
one: the state and the log always agree.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Tuple

ANY_STATE = "*"


class TransitionError(Exception):
    """Raised when a transition or a machine is declared incorrectly."""


@dataclass(frozen=True)
class Transition:
    """One row of the transition table."""

    event: str
    source: str
    target: str
    guard: Optional[Callable[[], bool]] = None
    action: Optional[Callable[[], None]] = None

    def matches(self, event: str, state: str) -> bool:
        if self.event != event:
            return False
        return self.source == ANY_STATE or self.source == state

    def allowed(self) -> bool:
        return True if self.guard is None else bool(self.guard())


class StateMachine:
    """A state machine with string states and an ordered transition table."""

    def __init__(
        self,
        initial: str,
        states: Optional[Iterable[str]] = None,
        on_enter: Optional[Dict[str, Callable[[], None]]] = None,
        on_exit: Optional[Dict[str, Callable[[], None]]] = None,
    ) -> None:
        self._states = set(states) if states is not None else None
        if self._states is not None and initial not in self._states:
            raise TransitionError("initial state %r is not in states" % (initial,))
        self.state = initial
        self._transitions: List[Transition] = []
        self._on_enter: Dict[str, Callable[[], None]] = dict(on_enter or {})
        self._on_exit: Dict[str, Callable[[], None]] = dict(on_exit or {})
        self.history: List[Tuple[str, str, str]] = []
        self.unhandled: List[Tuple[str, str]] = []

    # -- declaration -------------------------------------------------------

    def add(
        self,
        event: str,
        source: str,
        target: str,
        guard: Optional[Callable[[], bool]] = None,
        action: Optional[Callable[[], None]] = None,
    ) -> Transition:
        """Append a transition. Earlier transitions win when two both match."""
        if not event:
            raise TransitionError("event must not be empty")
        if source != ANY_STATE:
            self._check_state(source)
        self._check_state(target)
        if guard is not None and not callable(guard):
            raise TransitionError("guard must be callable")
        if action is not None and not callable(action):
            raise TransitionError("action must be callable")
        transition = Transition(event=event, source=source, target=target, guard=guard, action=action)
        self._transitions.append(transition)
        return transition

    def _check_state(self, name: str) -> None:
        if not name:
            raise TransitionError("state name must not be empty")
        if self._states is not None and name not in self._states:
            raise TransitionError(
                "unknown state %r, known: %s" % (name, ", ".join(sorted(self._states)))
            )

    # -- inspection --------------------------------------------------------

    @property
    def transitions(self) -> List[Transition]:
        return list(self._transitions)

    def transitions_from(self, state: Optional[str] = None) -> List[Transition]:
        """Transitions that apply in a state, wildcards included."""
        state = self.state if state is None else state
        return [
            t for t in self._transitions if t.source == ANY_STATE or t.source == state
        ]

    def _find(self, event: str) -> Optional[Transition]:
        for transition in self._transitions:
            if transition.matches(event, self.state) and transition.allowed():
                return transition
        return None

    def can(self, event: str) -> bool:
        """Whether ``event`` would be accepted now. Runs guards, changes nothing."""
        return self._find(event) is not None

    # -- running -----------------------------------------------------------

    def handle(self, event: str) -> bool:
        """Apply the first matching transition for ``event``.

        Returns True when the event was accepted. An event with no matching
        transition, or whose guard said no, is recorded in ``unhandled`` and
        leaves the state alone.
        """
        transition = self._find(event)
        if transition is None:
            self.unhandled.append((event, self.state))
            return False

        source = self.state
        exit_hook = self._on_exit.get(source)
        if exit_hook is not None:
            exit_hook()
        self.state = transition.target
        if transition.action is not None:
            transition.action()
        enter_hook = self._on_enter.get(self.state)
        if enter_hook is not None:
            enter_hook()
        self.history.append((event, source, self.state))
        return True

    def handle_all(self, events: Sequence[str]) -> int:
        """Feed a sequence of events, returning how many were accepted."""
        return sum(1 for event in events if self.handle(event))

    def __repr__(self) -> str:
        return "StateMachine(state=%r, transitions=%d)" % (self.state, len(self._transitions))
