"""Run a text-only Codex request with the local CLI sign-in."""
import shutil
import subprocess
import tempfile
from pathlib import Path


def executable():
    path = shutil.which("codex.exe") or shutil.which("codex")
    if not path:
        raise ValueError("Install the Codex CLI, sign in with ChatGPT, and restart the editor.")
    return path


def complete(prompt):
    with tempfile.TemporaryDirectory(prefix="clip-review-") as work:
        answer = Path(work) / "answer.txt"
        args = [executable(), "exec", "--skip-git-repo-check", "--ephemeral",
                "--sandbox", "read-only", "--output-last-message", str(answer), "-"]
        result = subprocess.run(args, input=prompt, cwd=work, capture_output=True,
                                encoding="utf-8", errors="replace", timeout=240)
        if result.returncode or not answer.exists():
            raise ValueError("Codex request failed. Check codex login status, connectivity and usage limits.")
        return answer.read_text(encoding="utf-8").strip()
