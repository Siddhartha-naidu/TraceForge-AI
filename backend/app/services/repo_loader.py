"""Stage 1: Isolated workspace ingestion for Demo, GitHub URL, and ZIP uploads."""

import io
import os
import re
import shutil
import stat
import subprocess
import tempfile
import zipfile
from pathlib import Path


GITHUB_URL_PATTERN = re.compile(
    r"^https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?:\.git)?/?$"
)

MAX_ZIP_BYTES = 25 * 1024 * 1024  # 25 MB safety cap
MAX_ZIP_FILES = 2000


class RepoLoadError(ValueError):
    """Raised when workspace ingestion fails validation or safety checks."""


def create_isolated_workspace(prefix: str = "traceforge-") -> Path:
    """Create a fresh isolated temporary directory for an investigation."""
    return Path(tempfile.mkdtemp(prefix=prefix)).resolve()


def _handle_remove_readonly(func, path, exc_info):
    os.chmod(path, stat.S_IWRITE)
    func(path)


def cleanup_workspace(workspace: Path) -> None:
    """Safely remove an isolated temporary workspace."""
    if workspace.exists():
        shutil.rmtree(workspace, onerror=_handle_remove_readonly)


def load_demo_repo(target_dir: Path) -> Path:
    """Copy the built-in demo-target-repo into `target_dir`."""
    repo_root = Path(__file__).resolve().parents[3] / "demo-target-repo"
    if not repo_root.exists():
        raise RepoLoadError(f"Built-in demo repository not found at {repo_root}")

    shutil.copytree(
        repo_root,
        target_dir,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache", "*.pyc"),
    )
    return target_dir


def load_github_repo(repo_url: str, target_dir: Path) -> Path:
    """Shallow-clone a public GitHub repository into `target_dir`."""
    cleaned_url = repo_url.strip()
    if not GITHUB_URL_PATTERN.match(cleaned_url):
        raise RepoLoadError(
            "Invalid GitHub URL. Only public https://github.com/<owner>/<repo> URLs are allowed."
        )

    env = {
        "PATH": os.environ.get("PATH", ""),
        "GIT_TERMINAL_PROMPT": "0",
    }
    if os.name == "nt":
        for key in ("SYSTEMROOT", "COMSPEC", "WINDIR"):
            if key in os.environ:
                env[key] = os.environ[key]

    try:
        proc = subprocess.run(
            ["git", "clone", "--depth", "1", cleaned_url, str(target_dir)],
            capture_output=True,
            text=True,
            timeout=30,
            env=env,
        )
    except subprocess.TimeoutExpired as exc:
        raise RepoLoadError("Git clone timed out after 30 seconds.") from exc
    except FileNotFoundError as exc:
        raise RepoLoadError("git executable is not installed on the server.") from exc

    if proc.returncode != 0:
        raise RepoLoadError(
            f"Failed to clone repository: {proc.stderr.strip() or 'unknown git error'}"
        )
    return target_dir


def extract_zip_safe(zip_bytes: bytes, target_dir: Path) -> Path:
    """Extract a ZIP archive into `target_dir` with strict Zip-Slip protection."""
    if len(zip_bytes) > MAX_ZIP_BYTES:
        raise RepoLoadError("ZIP archive exceeds 25 MB limit.")

    target_root = target_dir.resolve()
    try:
        zf = zipfile.ZipFile(io.BytesIO(zip_bytes))
    except zipfile.BadZipFile as exc:
        raise RepoLoadError("Uploaded file is not a valid ZIP archive.") from exc

    with zf:
        infos = zf.infolist()
        if len(infos) > MAX_ZIP_FILES:
            raise RepoLoadError("ZIP archive contains too many files.")

        for info in infos:
            # Reject symlinks (POSIX mode 0o120000 in upper 16 bits)
            unix_mode = (info.external_attr >> 16) & 0o170000
            if unix_mode == 0o120000:
                raise RepoLoadError(f"Symlink entries are not allowed: {info.filename}")

            member_path = (target_root / info.filename).resolve()
            if member_path != target_root and target_root not in member_path.parents:
                raise RepoLoadError(
                    f"Unsafe ZIP entry detected (Zip-Slip blocked): {info.filename}"
                )

            if info.is_dir():
                member_path.mkdir(parents=True, exist_ok=True)
            else:
                member_path.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(info, "r") as src, open(member_path, "wb") as dst:
                    shutil.copyfileobj(src, dst)

    # Unwrap single top-level directory (e.g. repo-main/) if present
    entries = [p for p in target_root.iterdir() if p.name != "__MACOSX"]
    if len(entries) == 1 and entries[0].is_dir():
        nested_dir = entries[0]
        for child in list(nested_dir.iterdir()):
            shutil.move(str(child), str(target_root / child.name))
        nested_dir.rmdir()

    return target_root
