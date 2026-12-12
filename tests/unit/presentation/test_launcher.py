from __future__ import annotations

from gow1_local_controller import launcher


def test_wait_for_backend_returns_when_health_is_available() -> None:
    times = iter((0.0, 0.1, 0.2))
    probes = iter((False, True))
    sleeps: list[float] = []

    assert launcher.wait_for_backend(
        timeout_seconds=1,
        poll_interval_seconds=0.1,
        health_probe=lambda: next(probes),
        monotonic=lambda: next(times),
        sleep=sleeps.append,
    )
    assert sleeps == [0.1]


def test_wait_for_backend_stops_when_child_exits() -> None:
    probes = iter((False, False))
    clock = iter((0.0,))
    result = launcher.wait_for_backend(
        timeout_seconds=1,
        health_probe=lambda: next(probes),
        process_poll=lambda: 1,
        monotonic=lambda: next(clock),
        sleep=lambda _delay: None,
    )
    assert not result


def test_wait_for_backend_times_out_without_health() -> None:
    clock_values = iter((0.0, 0.5, 1.0))
    result = launcher.wait_for_backend(
        timeout_seconds=0.5,
        poll_interval_seconds=0.5,
        health_probe=lambda: False,
        monotonic=lambda: next(clock_values),
        sleep=lambda _delay: None,
    )
    assert not result


def test_open_browser_uses_chrome_application_mode(monkeypatch) -> None:
    calls: list[list[str]] = []
    monkeypatch.setattr(launcher, "chrome_executable", lambda: "chrome.exe")
    monkeypatch.setattr(
        launcher.subprocess,
        "Popen",
        lambda command, **_kwargs: calls.append(command),
    )
    assert launcher.open_browser()
    assert calls == [["chrome.exe", "--app=http://127.0.0.1:8000", "--no-first-run"]]


def test_open_browser_falls_back_to_default_browser(monkeypatch) -> None:
    opened: list[str] = []
    monkeypatch.setattr(launcher, "chrome_executable", lambda: None)
    monkeypatch.setattr(
        launcher.webbrowser,
        "open",
        lambda url, **_kwargs: opened.append(url) is None,
    )
    assert launcher.open_browser()
    assert opened == [launcher.LOCAL_URL]


def test_launcher_reuses_healthy_server_without_starting_another_worker(
    monkeypatch,
) -> None:
    monkeypatch.setattr(launcher, "health_check", lambda: True)
    monkeypatch.setattr(launcher, "open_browser", lambda: True)
    monkeypatch.setattr(
        launcher.subprocess,
        "Popen",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            AssertionError("No debe iniciarse un segundo backend.")
        ),
    )
    assert launcher.run() == 0


def test_launcher_reports_occupied_port_without_starting_backend(monkeypatch) -> None:
    messages: list[tuple[str, bool]] = []
    monkeypatch.setattr(launcher, "health_check", lambda: False)
    monkeypatch.setattr(launcher, "port_is_open", lambda: True)
    monkeypatch.setattr(
        launcher,
        "show_message",
        lambda message, *, error: messages.append((message, error)),
    )
    assert launcher.run() == 1
    assert messages and "8000" in messages[0][0] and messages[0][1]
