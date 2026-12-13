"""A small table-driven finite state machine for device logic.

States are strings, transitions are declared once, and every event goes through
one ``handle`` call that returns whether it was accepted. That makes device logic
readable and makes the sequence of states testable.
"""

from .machine import StateMachine, Transition, TransitionError

__all__ = ["StateMachine", "Transition", "TransitionError"]

__version__ = "0.1.0"
