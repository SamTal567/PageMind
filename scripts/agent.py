"""Read PageMind context, check its references and run isolated development tasks."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]
MAP = ROOT / "docs/agent-map.md"
HANDOFF = ROOT / "NEXT_SESSION_PROMPT.md"
GUIDE = ROOT / "AGENTS.md"
POINTERS = (".claude/CLAUDE.md", "GEMINI.md", ".github/copilot-instructions.md",
            ".cursor/rules/pagemind.mdc")
VENV = ROOT / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
PYTHON = str(VENV) if VENV.is_file() else sys.executable
NPM = shutil.which("npm.cmd" if os.name == "nt" else "npm")


def read(path):
    try:
        return path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        # The original backend guide was saved with Windows punctuation.
        if path != ROOT / "backend/AGENTS.md":
            raise
        return path.read_text(encoding="cp1252")


def git(*args):
    return subprocess.check_output(
        ["git", *args], cwd=ROOT, text=True, encoding="utf-8", errors="replace",
        stderr=subprocess.DEVNULL,
    ).strip("\n")


def context(topic, portable=False):
    if portable:
        print(read(GUIDE))
        print(read(ROOT / "backend/AGENTS.md"))
    else:
        print("PageMind | Read AGENTS.md first")
    try:
        branch = git("branch", "--show-current") or "detached"
        print(f"Checkout: {branch} @ {git('rev-parse', '--short', 'HEAD')}")
        changes = git("status", "--porcelain", "--untracked-files=normal").splitlines()
        counts = Counter()
        for line in changes:
            area = line[3:].split("/")[0]
            counts[area if area in {"frontend", "backend", "docs", "scripts"} else "other"] += 1
        print("Changed entries:", ", ".join(f"{k} {v}" for k, v in sorted(counts.items())) or "clean")
        if changes:
            print("Inspect git status --short and relevant diffs locally. Preserve existing work.")
    except (OSError, subprocess.CalledProcessError):
        print("Git state unavailable. Check the working copy manually.")
    package = json.loads(read(ROOT / "frontend/package.json"))
    print("Declared React", package["dependencies"]["react"], "| Python runner:",
          ".venv" if VENV.is_file() else "invoking interpreter", "| npm:", "found" if NPM else "missing")
    print("\n" + read(HANDOFF))
    sections = read(MAP).split("\n## ")
    for section in sections[1:]:
        if not topic or section.splitlines()[0].lower() == topic:
            print("## " + section)


def check():
    errors = []
    for name in POINTERS:
        path = ROOT / name
        if not path.is_file() or "AGENTS.md" not in read(path):
            errors.append(f"{name} must point to AGENTS.md")
    api = read(ROOT / "backend/main.py")
    routes = {(verb.upper(), path) for verb, path in re.findall(
        r"""@app\.(get|post|patch|put|delete)\(\s*["']([^"']+)""", api)}
    for doc in (GUIDE, HANDOFF, MAP):
        text = read(doc)
        for link in re.findall(r"\]\(([^)]+)\)", text):
            if "://" in link:
                continue
            filename, _, anchor = link.partition("#")
            target = doc.parent / filename if filename else doc
            if not target.exists():
                errors.append(f"{doc.name} has a missing target: {link}")
            elif anchor and target.suffix == ".md":
                headings = re.findall(r"^#+ (.+)$", read(target).lower(), re.M)
                if anchor not in {re.sub(r"[^\w -]", "", h).replace(" ", "-") for h in headings}:
                    errors.append(f"{doc.name} has a missing heading: {link}")
        for verb, path in re.findall(r"`(GET|POST|PATCH|PUT|DELETE) (/[^\s`]+)`", text):
            if (verb, path) not in routes:
                errors.append(f"{doc.name} references a missing route: {verb} {path}")
    scripts = json.loads(read(ROOT / "frontend/package.json"))["scripts"]
    for script in ("dev", "test", "build", "test:browser"):
        if script not in scripts:
            errors.append(f"Missing frontend script: {script}")
    if errors:
        raise SystemExit("\n".join(errors))
    print("OK: PageMind instruction pointers, local links, documented routes and npm scripts.")


def run(args, env, cwd):
    print("Running", " ".join(args[1:]), flush=True)
    subprocess.run(args, cwd=cwd, env=env, check=True)


def execute(suite, keyword=None):
    if suite == "all":
        check()
    if suite in {"frontend", "browser", "workflow", "all"} and not NPM:
        raise SystemExit("Install Node and npm first. See docs/agent-map.md#setup.")
    with TemporaryDirectory(prefix="pagemind-") as directory:
        # Export before import. Older python-dotenv releases ignore PYTHON_DOTENV_DISABLED.
        env = dict(os.environ, DB_PATH=str(Path(directory) / "qa.db"),
                   STORAGE_PATH=str(Path(directory) / "storage"),
                   PYTHON_DOTENV_DISABLED="1", PAGEMIND_AUTO_INDEX="0",
                   PAGEMIND_TEXT_PROVIDER="", PAGEMIND_IMAGE_PROVIDER="off",
                   OPENAI_API_KEY="", GEMINI_API_KEY="", SARVAM_API_KEY="",
                   FISH_API_KEY="", FAL_KEY="", GOOGLE_API_KEY="")
        if suite == "workflow":
            run([PYTHON, str(ROOT / "scripts/reader_workflow.py")], env, directory)
            return
        if suite == "serve":
            print("Temporary empty library. Stop with Ctrl+C to discard it.", flush=True)
            run([PYTHON, "-m", "uvicorn", "main:app", "--app-dir", str(ROOT / "backend"),
                 "--host", "127.0.0.1", "--port", "8000"], env, directory)
            return
        if suite in {"backend", "all"}:
            args = [PYTHON, "-m", "pytest", "backend/tests", "-q", "--tb=short"]
            if keyword:
                args.extend(["-k", keyword])
            run(args, env, ROOT)
        if suite in {"frontend", "all"}:
            run([NPM, "test"], env, ROOT / "frontend")
            run([NPM, "run", "build"], env, ROOT / "frontend")
        if suite in {"browser", "all"}:
            run([NPM, "run", "test:browser"], env, ROOT / "frontend")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command")
    report = commands.add_parser("context", help="show current checkout, handoff and map")
    report.add_argument("--portable", action="store_true", help="include root and backend instructions for copying")
    report.add_argument("topic", nargs="?", choices=re.findall(r"^## (.+)$", read(MAP).lower(), re.M))
    commands.add_parser("check", help="check agent guidance against the working tree")
    commands.add_parser("serve", help="start a disposable local API on port 8000")
    tests = commands.add_parser("test", help="run project checks with temporary data")
    tests.add_argument("suite", choices=["backend", "frontend", "browser", "workflow", "all"])
    tests.add_argument("-k", help="pytest keyword expression for backend tests")
    args = parser.parse_args()
    if args.command in {None, "context"}:
        context(getattr(args, "topic", None), getattr(args, "portable", False))
    elif args.command == "check":
        check()
    elif args.command == "serve":
        execute("serve")
    else:
        if args.k and args.suite != "backend":
            parser.error("-k requires test backend")
        execute(args.suite, args.k)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        main()
    except subprocess.CalledProcessError as exc:
        raise SystemExit(exc.returncode) from exc
    except OSError as exc:
        raise SystemExit(str(exc)) from exc
    except KeyboardInterrupt:
        raise SystemExit(130)
