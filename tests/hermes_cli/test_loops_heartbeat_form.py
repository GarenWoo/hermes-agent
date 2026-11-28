"""/loop covers /heartbeat's command surface: its interval spellings and stop word, and status / pause /
resume / stop of the session's heartbeat (which keeps its own row and admission path, side by side with a loop)."""

from __future__ import annotations

import time

import pytest


@pytest.fixture
def hermes_home(tmp_path, monkeypatch):
    from pathlib import Path

    home = tmp_path / ".hermes"
    home.mkdir()
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setenv("HERMES_HOME", str(home))
    from hermes_cli import goals

    goals._DB_CACHE.clear()
    yield home
    goals._DB_CACHE.clear()


def test_loop_takes_heartbeat_interval_spellings_and_off(hermes_home):
    from hermes_cli.loops import LoopManager, dispatch_loop_command, parse_loop_args

    for token, seconds in (("1.5h", 5400), ("10min", 600), ("2hours", 7200), ("1d", 86400), ("90sec", 90)):
        assert parse_loop_args(f"{token} check CI")["interval_seconds"] == seconds
        assert parse_loop_args(f"every {token} check CI")["prompt"] == "check CI"
    dispatch_loop_command(LoopManager("s1"), "10min check CI")
    assert dispatch_loop_command(LoopManager("s1"), "off")["output"] == "✓ Loop stopped."
    assert not LoopManager("s1").has_loop()


def test_loop_controls_reach_the_sessions_heartbeat_beside_a_loop(hermes_home):
    from hermes_cli.heartbeat import HeartbeatManager, HeartbeatState, load_heartbeat, save_heartbeat
    from hermes_cli.loops import LoopManager, dispatch_loop_command

    # The row exactly as main's /heartbeat wrote it.
    save_heartbeat("s2", HeartbeatState(prompt="ping the queue", interval_seconds=120, created_at=time.time() - 300))

    def loop(arg):
        return dispatch_loop_command(LoopManager("s2"), arg, heartbeat=HeartbeatManager("s2"))

    assert HeartbeatManager("s2").due_prompt() is not None  # still fires through its own engine
    assert "♥ Heartbeat (every 2m" in loop("status")["output"]
    assert loop("pause")["heartbeat"] == "pause" and load_heartbeat("s2").status == "paused"
    assert loop("resume")["heartbeat"] == "resume" and load_heartbeat("s2").status == "active"
    loop("5m watch the deploy")  # side by side: setting a loop leaves the heartbeat alone
    status = loop("status")["output"]
    assert "Loop (active" in status and "Heartbeat (every 2m" in status
    assert loop("stop")["output"] == "✓ Loop stopped." and load_heartbeat("s2") is not None
    # The stopped loop's row stays on disk; a fresh manager must not let it swallow the heartbeat's resume.
    assert loop("pause")["heartbeat"] == "pause" and load_heartbeat("s2").status == "paused"
    assert loop("resume")["heartbeat"] == "resume" and load_heartbeat("s2").status == "active"
    assert loop("stop")["output"] == "✓ Heartbeat stopped." and load_heartbeat("s2") is None
