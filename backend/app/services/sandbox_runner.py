"""Stage 3 & 6: Dual-mode sandboxed Pytest runner (Docker + restricted subprocess)."""

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Dict, List, Literal, Optional

from app.config import Settings
from app.models.schemas import TestCaseResult, TestRunSummary

RunnerModeLiteral = Literal["docker-isolated", "subprocess-restricted-fallback"]

_SAFE_POSIX_ENV_KEYS = ("PATH", "LANG", "LC_ALL", "TMPDIR")
_SAFE_WINDOWS_ENV_KEYS = ("PATH", "SYSTEMROOT", "COMSPEC", "WINDIR", "TMP", "TEMP")


def is_docker_available() -> bool:
    """Return True if Docker CLI and daemon are available."""
    if not shutil.which("docker"):
        return False
    try:
        proc = subprocess.run(
            ["docker", "info"],
            capture_output=True,
            text=True,
            timeout=3,
        )
        return proc.returncode == 0
    except (subprocess.TimeoutExpired, OSError):
        return False


def resolve_runner_mode(settings: Settings) -> RunnerModeLiteral:
    """Determine which sandbox runner mode to use based on settings and host."""
    if settings.runner_mode == "subprocess":
        return "subprocess-restricted-fallback"
    if settings.runner_mode == "docker":
        if not is_docker_available():
            raise RuntimeError(
                "RUNNER_MODE=docker is set, but Docker daemon is not available."
            )
        return "docker-isolated"
    # auto
    return "docker-isolated" if is_docker_available() else "subprocess-restricted-fallback"


def build_sanitized_env(workspace: Path) -> Dict[str, str]:
    """Build a strictly sanitized environment with NO host secrets (strips GEMINI_API_KEY)."""
    keys = _SAFE_WINDOWS_ENV_KEYS if os.name == "nt" else _SAFE_POSIX_ENV_KEYS
    env: Dict[str, str] = {}
    for key in keys:
        if key in os.environ:
            env[key] = os.environ[key]

    env["PYTHONPATH"] = str(workspace.resolve())
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONNOUSERSITE"] = "1"
    return env


def _parse_json_report(
    report_path: Path,
    runner_mode: RunnerModeLiteral,
    duration_seconds: float,
    raw_output: str,
    timed_out: bool,
) -> TestRunSummary:
    if timed_out:
        return TestRunSummary(
            passed=0,
            failed=1,
            errors=0,
            skipped=0,
            total=1,
            duration_seconds=round(duration_seconds, 3),
            runner_mode=runner_mode,
            timed_out=True,
            raw_output=raw_output,
            failures=[
                TestCaseResult(
                    nodeid="sandbox::timeout",
                    outcome="failed",
                    duration=duration_seconds,
                    traceback="Test execution exceeded sandbox timeout.",
                )
            ],
        )

    if not report_path.exists():
        return TestRunSummary(
            passed=0,
            failed=0,
            errors=1,
            skipped=0,
            total=1,
            duration_seconds=round(duration_seconds, 3),
            runner_mode=runner_mode,
            timed_out=False,
            raw_output=raw_output,
            failures=[
                TestCaseResult(
                    nodeid="pytest::collection",
                    outcome="error",
                    duration=duration_seconds,
                    traceback=raw_output or "pytest did not produce a JSON report.",
                )
            ],
        )

    try:
        data = json.loads(report_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return TestRunSummary(
            passed=0,
            failed=0,
            errors=1,
            skipped=0,
            total=1,
            duration_seconds=round(duration_seconds, 3),
            runner_mode=runner_mode,
            timed_out=False,
            raw_output=raw_output,
            failures=[
                TestCaseResult(
                    nodeid="pytest::report_parse",
                    outcome="error",
                    traceback=f"Failed to parse pytest JSON report: {exc}",
                )
            ],
        )

    summary = data.get("summary", {})
    passed = int(summary.get("passed", 0))
    failed = int(summary.get("failed", 0))
    errors = int(summary.get("error", 0))
    skipped = int(summary.get("skipped", 0))
    total = int(summary.get("total", passed + failed + errors + skipped))

    failures: List[TestCaseResult] = []
    for test in data.get("tests", []):
        outcome = test.get("outcome", "passed")
        if outcome in ("failed", "error"):
            tb = ""
            for phase in ("call", "setup", "teardown"):
                phase_data = test.get(phase, {})
                if isinstance(phase_data, dict) and phase_data.get("longrepr"):
                    tb = str(phase_data["longrepr"])
                    break
            failures.append(
                TestCaseResult(
                    nodeid=str(test.get("nodeid", "unknown")),
                    outcome=outcome,
                    duration=float(test.get("call", {}).get("duration", 0.0) or 0.0),
                    traceback=tb or raw_output,
                )
            )

    # Also capture collector errors if any
    for collector in data.get("collectors", []):
        if collector.get("outcome") == "failed":
            failures.append(
                TestCaseResult(
                    nodeid=str(collector.get("nodeid", "collector")),
                    outcome="error",
                    traceback=str(collector.get("longrepr", raw_output)),
                )
            )
            if errors == 0:
                errors += 1
                total += 1

    return TestRunSummary(
        passed=passed,
        failed=failed,
        errors=errors,
        skipped=skipped,
        total=total,
        duration_seconds=round(duration_seconds, 3),
        runner_mode=runner_mode,
        timed_out=False,
        raw_output=raw_output[-6000:],
        failures=failures,
    )


def run_pytest_sandbox(
    workspace: Path,
    settings: Settings,
    target_path: Optional[str] = None,
) -> TestRunSummary:
    """Execute pytest inside Docker (primary) or restricted subprocess (fallback)."""
    runner_mode = resolve_runner_mode(settings)
    report_filename = ".traceforge_pytest_report.json"
    report_path = workspace / report_filename
    if report_path.exists():
        report_path.unlink()

    timeout = settings.sandbox_timeout_seconds
    start = time.monotonic()
    timed_out = False
    raw_output = ""

    if runner_mode == "docker-isolated":
        cmd = [
            "docker",
            "run",
            "--rm",
            "--network",
            "none",
            "--memory",
            "256m",
            "--cpus",
            "0.5",
            "--pids-limit",
            "64",
            "-v",
            f"{workspace.resolve()}:/workspace",
            "-w",
            "/workspace",
            settings.docker_image,
            "pytest",
            "-q",
            "-p",
            "no:cacheprovider",
            "--disable-warnings",
            "--json-report",
            f"--json-report-file=/workspace/{report_filename}",
            "--tb=short",
        ]
        if target_path:
            cmd.append(target_path)

        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            raw_output = (proc.stdout or "") + "\n" + (proc.stderr or "")
        except subprocess.TimeoutExpired as exc:
            timed_out = True
            raw_output = str(exc)
    else:
        env = build_sanitized_env(workspace)
        cmd = [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "-p",
            "no:cacheprovider",
            "--disable-warnings",
            "--json-report",
            f"--json-report-file={report_filename}",
            "--tb=short",
        ]
        if target_path:
            cmd.append(target_path)

        try:
            proc = subprocess.run(
                cmd,
                cwd=str(workspace.resolve()),
                env=env,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            raw_output = (proc.stdout or "") + "\n" + (proc.stderr or "")
        except subprocess.TimeoutExpired as exc:
            timed_out = True
            raw_output = str(exc)

    elapsed = time.monotonic() - start
    return _parse_json_report(
        report_path=report_path,
        runner_mode=runner_mode,
        duration_seconds=elapsed,
        raw_output=raw_output.strip(),
        timed_out=timed_out,
    )
