import sys

import pytest

from lguitou_ingest import service
from lguitou_ingest.service import Journal, Step


def journal(tmp_path=None) -> Journal:
    return Journal(tmp_path / "logs" / "service.log" if tmp_path else None)


def run(steps, codes, *, free=100.0, minimum=1.0):
    seen = []

    def runner(step):
        seen.append(step.name)
        return codes.get(step.name, 0)

    result = service.run_cycle(
        steps, runner, journal(), free_gb=lambda: free, min_free_gb=minimum
    )
    return seen, result


def test_a_cycle_deletes_old_posts_first_then_reads_and_indexes():
    steps = service.cycle_steps(backfill_pages=100)
    assert [step.name for step in steps] == [
        "retention", "collect", "extract", "textindex", "photos", "cluster",
    ]
    collect = steps[1]
    assert collect.args == ("--limit", "20", "--backfill-pages", "100")


def test_steps_can_be_left_out():
    steps = service.cycle_steps(backfill_pages=5, collect=False, photos=False)
    assert [step.name for step in steps] == ["retention", "extract", "textindex"]


@pytest.mark.parametrize("code", [1, service.EXIT_RATE_LIMITED, service.EXIT_TIMEOUT])
def test_a_failing_collector_does_not_stop_the_other_steps(code):
    seen, codes = run(service.cycle_steps(backfill_pages=1), {"collect": code})
    assert seen == [
        "retention", "collect", "extract", "textindex", "photos", "cluster",
    ]
    assert codes["collect"] == code
    assert not service.cycle_ok(codes)


def test_a_full_disk_stops_the_collector_only():
    seen, codes = run(service.cycle_steps(backfill_pages=1), {}, free=0.4)
    assert "collect" not in seen
    assert seen[0] == "retention" and "textindex" in seen
    assert codes["collect"] is None
    assert not service.cycle_ok(codes)


def test_a_cycle_without_failure_is_ok():
    _, codes = run(service.cycle_steps(backfill_pages=1), {})
    assert service.cycle_ok(codes)


def test_cycles_start_one_interval_apart():
    times = iter([0.0, 100.0, 10_800.0, 10_900.0])
    pauses = []
    ok = service.serve(
        lambda: {"collect": 0},
        journal(),
        interval=10_800,
        sleep=pauses.append,
        clock=lambda: next(times),
        cycles=2,
    )
    assert ok and pauses == [10_700.0]


def test_a_long_cycle_still_leaves_a_pause():
    times = iter([0.0, 20_000.0, 20_000.0])
    pauses = []
    ok = service.serve(
        lambda: {"collect": 1},
        journal(),
        interval=3600,
        sleep=pauses.append,
        clock=lambda: next(times),
        cycles=2,
    )
    assert not ok
    assert pauses == [service.MIN_PAUSE]


def test_child_command_uses_the_same_python():
    step = Step("collect", "lguitou_ingest", ("--limit", "20"))
    assert service.command(step, no_site=False) == [
        sys.executable, "-m", "lguitou_ingest", "--limit", "20",
    ]
    under_venv_run = service.command(step, no_site=True)
    assert under_venv_run[:2] == [sys.executable, "-S"]
    assert under_venv_run[2].endswith("venv_run.py")
    assert under_venv_run[3:] == ["lguitou_ingest", "--limit", "20"]


def child(monkeypatch, code: str) -> None:
    """Make every step run this small Python program."""
    monkeypatch.setattr(
        service, "command", lambda step: [sys.executable, "-S", "-c", code]
    )


def test_step_output_goes_to_the_log(tmp_path, monkeypatch):
    child(
        monkeypatch,
        "import sys; print('extract: عرض 3'); print(); "
        "print('oops', file=sys.stderr); sys.exit(2)",
    )
    log = journal(tmp_path)
    assert service.run_step(Step("extract", "x"), log) == 2
    text = log.path.read_text(encoding="utf-8")
    assert "extract| extract: عرض 3" in text
    assert "extract| oops" in text
    assert len(text.splitlines()) == 2


def test_long_lines_are_cut(tmp_path, monkeypatch):
    child(monkeypatch, "print('x' * 5000)")
    log = journal(tmp_path)
    assert service.run_step(Step("collect", "x"), log) == 0
    assert len(log.path.read_text(encoding="utf-8")) < service.MAX_LINE + 50


def test_a_step_that_hangs_is_ended(tmp_path, monkeypatch):
    child(monkeypatch, "import time; print('started'); time.sleep(60)")
    monkeypatch.setattr(service, "STEP_TIMEOUT", 1.0)
    log = journal(tmp_path)
    assert service.run_step(Step("photos", "x"), log) == service.EXIT_TIMEOUT
    assert "photos| started" in log.path.read_text(encoding="utf-8")


def test_a_step_that_cannot_start_is_reported(tmp_path, monkeypatch):
    monkeypatch.setattr(service, "command", lambda step: [str(tmp_path / "missing")])
    assert service.run_step(Step("collect", "x"), journal(tmp_path)) == (
        service.EXIT_NOT_STARTED
    )


def test_a_big_log_is_set_aside(tmp_path, monkeypatch):
    monkeypatch.setattr(service, "MAX_LOG_BYTES", 10)
    log = journal(tmp_path)
    log.write("first line, longer than ten bytes")
    log.write("second")
    assert "second" in log.path.read_text(encoding="utf-8")
    old = log.path.with_name("service.log.1")
    assert "first" in old.read_text(encoding="utf-8")


def test_a_log_that_cannot_be_written_does_not_stop(tmp_path):
    # A folder where the file should be.
    (tmp_path / "service.log").mkdir()
    Journal(tmp_path / "service.log").write("still running")


@pytest.mark.parametrize(
    "argv",
    [["--every-hours", "0.1"], ["--every-hours", "nan"], ["--backfill-pages", "0"]],
)
def test_bad_arguments_are_refused(argv):
    with pytest.raises(SystemExit) as stop:
        service.main(argv)
    assert stop.value.code == 2
