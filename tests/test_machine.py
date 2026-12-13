import pytest

from tiny_fsm import StateMachine, Transition, TransitionError


def build():
    log = []
    machine = StateMachine(
        initial="IDLE",
        states={"IDLE", "RUNNING", "FAULT"},
        on_enter={"RUNNING": lambda: log.append("enter:RUNNING")},
        on_exit={"IDLE": lambda: log.append("exit:IDLE")},
    )
    machine.add("start", "IDLE", "RUNNING", action=lambda: log.append("action:start"))
    machine.add("stop", "RUNNING", "IDLE")
    machine.add("fault", "*", "FAULT")
    return machine, log


def test_a_declared_transition_fires():
    machine, _ = build()
    assert machine.state == "IDLE"
    assert machine.handle("start") is True
    assert machine.state == "RUNNING"


def test_an_unknown_event_is_refused_and_recorded():
    machine, _ = build()
    assert machine.handle("explode") is False
    assert machine.state == "IDLE"
    assert machine.unhandled == [("explode", "IDLE")]
    assert machine.history == []


def test_an_event_from_the_wrong_state_is_refused():
    machine, _ = build()
    assert machine.handle("stop") is False
    assert machine.state == "IDLE"
    assert machine.unhandled == [("stop", "IDLE")]


def test_hooks_run_in_a_fixed_order():
    machine, log = build()
    machine.handle("start")
    assert log == ["exit:IDLE", "action:start", "enter:RUNNING"]


def test_a_guard_can_refuse_an_otherwise_valid_event():
    machine = StateMachine(initial="IDLE", states={"IDLE", "RUNNING"})
    machine.add("start", "IDLE", "RUNNING", guard=lambda: False)
    assert machine.can("start") is False
    assert machine.handle("start") is False
    assert machine.state == "IDLE"


def test_a_guard_can_allow_the_event():
    allowed = {"value": False}
    machine = StateMachine(initial="IDLE", states={"IDLE", "RUNNING"})
    machine.add("start", "IDLE", "RUNNING", guard=lambda: allowed["value"])
    allowed["value"] = True
    assert machine.can("start") is True
    assert machine.handle("start") is True
    assert machine.state == "RUNNING"


def test_a_wildcard_source_applies_everywhere():
    machine, _ = build()
    machine.handle("start")
    assert machine.handle("fault") is True
    assert machine.state == "FAULT"
    assert machine.handle("fault") is True
    assert machine.state == "FAULT"


def test_a_self_transition_still_runs_the_hooks():
    log = []
    machine = StateMachine(
        initial="ON",
        states={"ON"},
        on_exit={"ON": lambda: log.append("exit")},
        on_enter={"ON": lambda: log.append("enter")},
    )
    machine.add("tick", "ON", "ON", action=lambda: log.append("action"))
    assert machine.handle("tick") is True
    assert machine.state == "ON"
    assert log == ["exit", "action", "enter"]
    assert machine.history == [("tick", "ON", "ON")]


def test_the_first_matching_transition_wins():
    machine = StateMachine(initial="A", states={"A", "B", "C"})
    machine.add("go", "A", "B", guard=lambda: False)
    machine.add("go", "A", "C")
    assert machine.handle("go") is True
    assert machine.state == "C"


def test_can_does_not_change_anything():
    machine, _ = build()
    assert machine.can("start") is True
    assert machine.state == "IDLE"
    assert machine.history == []


def test_history_records_each_transition():
    machine, _ = build()
    machine.handle("start")
    machine.handle("stop")
    assert machine.history == [("start", "IDLE", "RUNNING"), ("stop", "RUNNING", "IDLE")]


def test_handle_all_counts_accepted_events():
    machine, _ = build()
    accepted = machine.handle_all(["start", "start", "stop", "fault"])
    assert accepted == 3
    assert machine.state == "FAULT"


def test_an_action_that_raises_leaves_the_target_state():
    machine = StateMachine(initial="A", states={"A", "B"})

    def boom():
        raise RuntimeError("action failed")

    machine.add("go", "A", "B", action=boom)
    with pytest.raises(RuntimeError):
        machine.handle("go")
    assert machine.state == "B"
    assert machine.history == []


def test_transitions_from_lists_wildcards():
    machine, _ = build()
    events = sorted(t.event for t in machine.transitions_from())
    assert events == ["fault", "start"]
    assert sorted(t.event for t in machine.transitions_from("RUNNING")) == ["fault", "stop"]


def test_an_unknown_initial_state_is_rejected():
    with pytest.raises(TransitionError):
        StateMachine(initial="NOPE", states={"IDLE"})


def test_unknown_states_in_a_transition_are_rejected():
    machine = StateMachine(initial="A", states={"A", "B"})
    with pytest.raises(TransitionError):
        machine.add("go", "A", "C")
    with pytest.raises(TransitionError):
        machine.add("go", "C", "B")


def test_bad_declarations_are_rejected():
    machine = StateMachine(initial="A", states={"A", "B"})
    with pytest.raises(TransitionError):
        machine.add("", "A", "B")
    with pytest.raises(TransitionError):
        machine.add("go", "A", "B", guard="not callable")
    with pytest.raises(TransitionError):
        machine.add("go", "A", "B", action=42)


def test_states_can_be_inferred_from_transitions():
    machine = StateMachine(initial="A")
    machine.add("go", "A", "B")
    assert machine.transitions[0] == Transition(event="go", source="A", target="B")
    assert "state='A'" in repr(machine)


def test_an_empty_machine_refuses_everything():
    machine = StateMachine(initial="A")
    assert machine.handle("anything") is False
    assert machine.unhandled == [("anything", "A")]
