"""Checks the project before saving it in git: no passwords, no forgotten files, and all tests pass.

    venv/Scripts/python.exe tools/check.py          # the files as they are now
    venv/Scripts/python.exe tools/check.py --clean  # only what is saved in git, as another computer would get it
"""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE_FOLDERS = ("client", "server", "shared", "tests", "tools", "assets")
PRIVATE = re.compile(r"(^|/)(\.env|data/)|\.(db|key)$")  # characters and passwords of the players
SECRETS = [
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----|gh[pousr]_[A-Za-z0-9]{30,}|sk-[A-Za-z0-9_-]{24,}"),
    re.compile(r"""(password|secret|api_?key|token)\w*["']?\s*[:=]\s*["'][^"'<>{}\s]{12,}["']""", re.IGNORECASE),
]


def git(*words: str, folder: Path = ROOT) -> list[str]:
    result = subprocess.run(["git", "-c", "core.quotepath=off", *words], cwd=folder, capture_output=True, encoding="utf-8", check=True)
    return result.stdout.splitlines()


def find_private_files() -> list[str]:
    return [name for name in git("ls-files") if PRIVATE.search(name)]


def find_secrets() -> list[str]:
    found = []
    for name in git("ls-files", "--cached", "--others", "--exclude-standard", "*.py", "*.md", "*.txt", "*.json"):
        path = ROOT / name
        if name.startswith("tests/") or not path.exists():  # tests have invented passwords
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if any(secret.search(line) for secret in SECRETS):
                found.append(f"{name}:{number}")  # without the line itself, so the secret is not shown again
    return found


def find_forgotten_files() -> list[str]:
    """Files that work here, but would be missing for everybody else."""
    new = git("ls-files", "--others", "--exclude-standard", "--", *SOURCE_FOLDERS)
    ignored = git("ls-files", "--others", "--ignored", "--exclude-standard", "--", *SOURCE_FOLDERS)
    return new + [name for name in ignored if "__pycache__" not in name]


def tests_pass(folder: Path) -> bool:
    return subprocess.run([sys.executable, "-m", "unittest"], cwd=folder, stdin=subprocess.DEVNULL).returncode == 0


def clean_copy_passes() -> bool:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        copy = Path(folder) / "copy"
        git("clone", "--quiet", str(ROOT), str(copy))
        return tests_pass(copy)


def main() -> None:
    is_clean = "--clean" in sys.argv
    problems = {
        "Private files are in git": find_private_files(),
        "These lines look like passwords": find_secrets(),
        "Not added to git yet": find_forgotten_files(),
    }
    for title, names in problems.items():
        if names:
            print(f"{title}:", *names, sep="\n    ")
    passed = clean_copy_passes() if is_clean else tests_pass(ROOT)
    if any(problems.values()) or not passed:
        sys.exit("NOT READY")
    print("READY")


if __name__ == "__main__":
    main()
