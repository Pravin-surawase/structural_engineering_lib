import runpy
import sys

import pytest

from structural_lib.services import job_cli


def test_job_cli_main_run_invokes_runner(monkeypatch, tmp_path):
    called = {}

    def _fake_run_job(*, job_path: str, out_dir: str) -> None:
        called["job_path"] = job_path
        called["out_dir"] = out_dir

    monkeypatch.setattr(job_cli.job_runner, "run_job", _fake_run_job)

    rc = job_cli.main(["run", "--job", "job.json", "--out", str(tmp_path)])
    assert rc == 0
    assert called["job_path"] == "job.json"
    assert called["out_dir"] == str(tmp_path)


def test_job_cli_requires_subcommand():
    with pytest.raises(SystemExit):
        job_cli.main([])


def test_job_cli_suggest_reports_inconsistent_depth_as_an_input_error(tmp_path, capsys):
    output = tmp_path / "suggestions.json"
    args = [
        "suggest",
        "--span",
        "5000",
        "--mu",
        "120",
        "--vu",
        "80",
        "--b",
        "300",
        "--D",
        "500",
        "--output",
        str(output),
    ]
    assert job_cli.main([*args, "--d", "450"]) == 1
    captured = capsys.readouterr()
    assert "DETAILING_EFFECTIVE_DEPTH_MISMATCH" in captured.err
    assert not captured.out
    assert not output.exists()

    assert job_cli.main([*args, "--d", "444"]) == 0
    assert output.exists()


def test_job_cli_unreachable_guard(monkeypatch):
    import structural_lib.services.job_cli as job_cli_svc

    class _Parser:
        def parse_args(self, _argv):
            # Force the post-parse unreachable guard without relying on argparse internals.
            return type("Args", (), {"cmd": "nope"})()

    monkeypatch.setattr(job_cli_svc, "_build_parser", lambda: _Parser())

    with pytest.raises(AssertionError):
        job_cli.main(["anything"])


def test_job_cli_module_executes_main(monkeypatch, tmp_path):
    called = {}

    def _fake_run_job(*, job_path: str, out_dir: str) -> None:
        called["job_path"] = job_path
        called["out_dir"] = out_dir

    # Patch the underlying module so runpy (which runs a fresh __main__ module)
    # still hits our stub.
    import structural_lib.services.job_runner as job_runner

    monkeypatch.setattr(job_runner, "run_job", _fake_run_job)
    # Ensure runpy gets a clean module execution (and avoid its sys.modules warning).
    sys.modules.pop("structural_lib.job_cli", None)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "structural_lib.job_cli",
            "run",
            "--job",
            "job.json",
            "--out",
            str(tmp_path),
        ],
    )

    with pytest.raises(SystemExit) as exc:
        runpy.run_module("structural_lib.job_cli", run_name="__main__")

    assert exc.value.code == 0
    assert called["job_path"] == "job.json"
    assert called["out_dir"] == str(tmp_path)
