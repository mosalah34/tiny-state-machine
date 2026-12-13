"""Run a device lifecycle through the state machine and print the trace.

The states and events are made up for the example; the point is the trace, which
is what a device would log and what a test would assert on.

Run with:  python examples/demo.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tiny_fsm import StateMachine

STATES = ["BOOT", "IDLE", "RUNNING", "FAULT"]
EVENTS = ["ready", "start", "stop", "fault", "start", "reset", "ready", "start", "start"]


def main():
    sensor_ok = {"value": True}
    hooks = []

    def hook(label):
        return lambda: hooks.append(label)

    machine = StateMachine(
        initial="BOOT",
        states=STATES,
        on_enter={
            "IDLE": hook("enter IDLE"),
            "RUNNING": hook("enter RUNNING"),
            "FAULT": hook("enter FAULT"),
        },
        on_exit={"RUNNING": hook("exit RUNNING")},
    )

    machine.add("ready", "BOOT", "IDLE")
    machine.add("start", "IDLE", "RUNNING", guard=lambda: sensor_ok["value"])
    machine.add("stop", "RUNNING", "IDLE")
    machine.add("fault", "*", "FAULT")
    machine.add("reset", "FAULT", "BOOT")

    print("Device lifecycle")
    print("  states: %s" % ", ".join(STATES))
    print(
        "  transitions: %s"
        % ", ".join(
            "%s:%s->%s" % (t.event, t.source, t.target) for t in machine.transitions
        )
    )
    print()

    print("Event trace")
    print("  step  event    from       to         accepted")
    for step, event in enumerate(EVENTS, start=1):
        before = machine.state
        accepted = machine.handle(event)
        print(
            "  %4d  %-8s %-10s %-10s %s"
            % (step, event, before, machine.state, "yes" if accepted else "no")
        )
    print()

    print("Unhandled events")
    for event, state in machine.unhandled:
        print("  %s while in %s" % (event, state))
    print()

    print("Hooks, in order")
    for entry in hooks:
        print("  %s" % entry)
    print()

    sensor_ok["value"] = False
    print("With the sensor not OK, a start from IDLE is refused:")
    machine.handle("fault")
    machine.handle("reset")
    machine.handle("ready")
    print("  state before: %s" % machine.state)
    print("  accepted: %s" % machine.handle("start"))
    print("  state after: %s" % machine.state)
    print("  can(start): %s" % machine.can("start"))


if __name__ == "__main__":
    main()
