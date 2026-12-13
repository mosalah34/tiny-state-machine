# tiny-state-machine

A small table-driven finite state machine for device logic, in pure Python.

Device code tends to grow a pile of boolean flags that describe the same thing:
`is_running`, `is_faulted`, `has_started`. A state machine replaces them with one
current state and an explicit table of allowed transitions, which is easier to
review, easier to log, and easy to test because every event goes through one
`handle` call that returns whether it was accepted.

No dependencies, Python 3.8+.

## What is in the box

| Module | Purpose |
| --- | --- |
| `tiny_fsm/machine.py` | `StateMachine`, `Transition`, `TransitionError` |

## Quick start

```python
from tiny_fsm import StateMachine

machine = StateMachine(initial="IDLE", states={"IDLE", "RUNNING", "FAULT"})
machine.add("start", "IDLE", "RUNNING")
machine.add("stop", "RUNNING", "IDLE")
machine.add("fault", "*", "FAULT")          # from any state

machine.handle("start")     # True
print(machine.state)        # RUNNING
machine.handle("start")     # False, not valid from RUNNING
print(machine.unhandled)    # [('start', 'RUNNING')]
print(machine.history)      # [('start', 'IDLE', 'RUNNING')]
```

## Rules the machine keeps

- **One current state.** `machine.state` is the only place the state lives.
- **First match wins.** Transitions are checked in the order they were added, so
  a guarded transition can be listed before a general one.
- **`*` as a source** makes a transition apply from every state, which is what a
  fault or a reset usually needs.
- **Guards are checked, not assumed.** `can(event)` runs the guards and reports
  whether the event would be accepted, without changing anything.
- **Refused events are recorded.** `unhandled` keeps `(event, state)` pairs, so a
  device log can show what arrived and was ignored, and `history` keeps every
  accepted `(event, from, to)`.

The order inside an accepted transition is fixed: the exit hook of the old state,
then the state change, then the transition action, then the enter hook of the new
state. Because the state changes before the action, an action that raises leaves
the machine in the target state rather than half-way between two, and the
exception still reaches the caller.

## Example output

`python examples/demo.py` runs a device lifecycle:

```
Device lifecycle
  states: BOOT, IDLE, RUNNING, FAULT
  transitions: ready:BOOT->IDLE, start:IDLE->RUNNING, stop:RUNNING->IDLE, fault:*->FAULT, reset:FAULT->BOOT

Event trace
  step  event    from       to         accepted
     1  ready    BOOT       IDLE       yes
     2  start    IDLE       RUNNING    yes
     3  stop     RUNNING    IDLE       yes
     4  fault    IDLE       FAULT      yes
     5  start    FAULT      FAULT      no
     6  reset    FAULT      BOOT       yes
     7  ready    BOOT       IDLE       yes
     8  start    IDLE       RUNNING    yes
     9  start    RUNNING    RUNNING    no

Unhandled events
  start while in FAULT
  start while in RUNNING

Hooks, in order
  enter IDLE
  enter RUNNING
  exit RUNNING
  enter IDLE
  enter FAULT
  enter IDLE
  enter RUNNING

With the sensor not OK, a start from IDLE is refused:
  state before: IDLE
  accepted: False
  state after: IDLE
  can(start): False
```

The run is deterministic: fixed event list, no clock and no randomness.

## Tests

```
python -m pytest -q
```

The suite covers accepted and refused events, events that are valid but wrong for
the current state, guard pass and fail, the wildcard source, self transitions,
first-match priority, hook order, history and unhandled recording, `can` having no
side effects, an action that raises, and the declaration errors (unknown states,
bad callables, empty event names).

## Notes and limits

- States and events are strings. There is no enum enforcement, so a typo in an
  event name is a refused event at runtime, not a compile error; keep the names in
  one place.
- The machine is synchronous and single-threaded. It has no locks and no notion of
  time; if a state should time out, feed it a tick event from a timer.
- No hierarchical or parallel states, no deferred events, no entry/exit actions
  per transition edge beyond the one action. If the logic needs those, a bigger
  library is the honest answer.
- Hooks are looked up per state, so one callable can serve several states, but
  they receive no arguments. State that needs to be shared lives in the closure.
- Nothing here has been run on hardware, and no claims are made about memory or
  timing on a device.

## Layout

```
tiny_fsm/            package
tests/               pytest suite
examples/demo.py     the trace above
```
