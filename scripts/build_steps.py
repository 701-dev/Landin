"""Steps for build_host.py --python scripts. Keep full step logs beside command.log."""
import os
from pathlib import Path
import subprocess
import tempfile


_last = None


def tail(size=2000):
    """Return up to size bytes from the most recent step as text."""
    if _last is None:
        return ""
    with _last.open("rb") as stream:
        stream.seek(max(0, _last.stat().st_size - size))
        return stream.read().decode(errors="replace")


def run(*args):
    """Return the exit status, leaving output in a separate retained file."""
    global _last
    directory = Path(os.environ["LANDIN_STEP_DIR"])
    directory.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=directory, prefix="step-",
                                     suffix=".log", delete=False) as log:
        _last = Path(log.name)
        return subprocess.run(args, stdout=log, stderr=subprocess.STDOUT).returncode


def build():
    return run(Path(os.environ["LANDIN_STEP_ROOT"]) / "scripts/dev-build.sh")


def test(*selectors):
    if not selectors or not all(s.startswith(("--suite=", "--case=", "--fixture=")) and
                                s.split("=", 1)[1] for s in selectors):
        raise ValueError("supply exact --suite=, --case= or --fixture= selectors")
    return run(Path(os.environ["LANDIN_STEP_ROOT"]) / "scripts/dev-test.sh", *selectors)


def refine(path=None, *options, snippet=None):
    """Run the built compiler with options before the file or temporary snippet."""
    if (path is None) == (snippet is None):
        raise ValueError("supply one file or snippet")
    binary = (Path(os.environ["LANDIN_STEP_ROOT"]) / "compiler/ada/build" / os.environ["LANDIN_BUILD_TAG"]
              / os.environ.get("LANDIN_BUILD_MODE", "debug") / "bin/refine")
    if path is not None:
        return run(binary, *options, path)
    with tempfile.TemporaryDirectory() as directory:
        source = Path(directory) / "main.ldn"
        source.write_text(snippet)
        return run(binary, *options, source)
