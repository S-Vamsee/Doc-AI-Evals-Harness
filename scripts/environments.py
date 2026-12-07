"""One-command entry points for the five harness test environments."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
GUARD = ROOT / "scripts" / "offline_guard"
RESULTS = ROOT / "results" / "environments"


def child_environment(mode: str, source: dict[str, str] | None = None) -> dict[str, str]:
    if mode not in {"offline", "clean", "live-dev", "live-heldback", "ci"}:
        raise ValueError(f"Unknown environment: {mode}")
    env = dict(os.environ if source is None else source)
    env["HARNESS_ENV"] = mode
    if mode in {"offline", "clean", "ci"}:
        for name in list(env):
            if name.upper().endswith(("_API_KEY", "_TOKEN")) or name in {
                "DEEPSEEK_API_KEY", "AZURE_API_KEY", "QWEN_API_KEY"}:
                env.pop(name, None)
        env["PYTHON_DOTENV_DISABLED"] = "1"
        env["PYTHONPATH"] = str(GUARD) + os.pathsep + env.get("PYTHONPATH", "")
    else:
        current = [part for part in env.get("PYTHONPATH", "").split(os.pathsep)
                   if part and Path(part) != GUARD]
        env["PYTHONPATH"] = os.pathsep.join(current)
        env.pop("PYTHON_DOTENV_DISABLED", None)
        env["HARNESS_RESULTS_DIR"] = str(RESULTS / mode)
    return env


def frozen_heldback(root: Path = ROOT) -> dict:
    """Validate the real Day 8 freeze (data/held_back/FREEZE_MANIFEST.json).

    Every PDF and ground-truth fingerprint is recomputed from the file on disk and
    checked against the manifest's recorded hash -- a stale or edited file fails this
    even if the manifest itself looks fine. Nothing here regenerates the dataset,
    edits an answer key, or creates a substitute freeze file.
    """
    path = root / "data" / "held_back" / "FREEZE_MANIFEST.json"
    if not path.is_file():
        raise RuntimeError("The held-back set is not frozen; live-heldback is disabled")
    manifest = json.loads(path.read_text(encoding="utf-8"))
    documents = manifest.get("documents")
    if not isinstance(documents, list) or not documents:
        raise RuntimeError("The held-back set has no valid frozen fingerprint")
    held_back_root = path.parent
    fingerprints = set()
    for entry in documents:
        if not all(key in entry for key in ("pdf", "pdf_sha256", "ground_truth",
                                            "ground_truth_sha256")):
            raise RuntimeError("The held-back set has no valid frozen fingerprint")
        pdf_path = held_back_root / entry["pdf"]
        gt_path = held_back_root / entry["ground_truth"].lstrip("./")
        if not pdf_path.is_file() or not gt_path.is_file():
            raise RuntimeError(f"Frozen file missing on disk: {entry['pdf']}")
        if (hashlib.sha256(pdf_path.read_bytes()).hexdigest() != entry["pdf_sha256"]
                or hashlib.sha256(gt_path.read_bytes()).hexdigest()
                != entry["ground_truth_sha256"]):
            raise RuntimeError(
                f"Frozen fingerprint mismatch for {entry['pdf']}; the held-back set "
                "may have changed since it was frozen")
        fingerprints.add(entry["pdf_sha256"])
        fingerprints.add(entry["ground_truth_sha256"])
    registry = root / "data" / "tryout_registry.json"
    if registry.is_file():
        tried = set(json.loads(registry.read_text(encoding="utf-8")).get("documents", {}))
        if tried & fingerprints:
            raise RuntimeError("The held-back set contains a document that was already tried")
    return manifest


def _run(command: list[str], env: dict[str, str]) -> int:
    return subprocess.run(command, cwd=ROOT, env=env, check=False).returncode


def _clean() -> int:
    external = Path("C:/venvs") if os.name == "nt" else Path(tempfile.gettempdir()) / "harness-venvs"
    external.mkdir(parents=True, exist_ok=True)
    wheelhouse = Path(os.getenv("HARNESS_WHEELHOUSE", str(external / "harness-wheels")))
    if not wheelhouse.is_dir():
        raise RuntimeError(f"Offline wheelhouse missing: {wheelhouse}. Prepare it first.")
    fresh = Path(tempfile.mkdtemp(prefix="harness-clean-", dir=external))
    if ROOT in fresh.parents or fresh == ROOT:
        raise RuntimeError("A clean virtual environment cannot be inside the repository")
    subprocess.run([sys.executable, "-m", "venv", str(fresh)], check=True)
    python = fresh / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    env = child_environment("clean")
    env["PIP_NO_INDEX"] = "1"
    for requirements in ("requirements.txt", "requirements-dev.txt"):
        code = _run([str(python), "-m", "pip", "install", "--no-index",
                     "--find-links", str(wheelhouse), "-r", requirements], env)
        if code:
            return code
    print(f"Clean environment: {fresh}", flush=True)
    for command in ([str(python), "run_eval.py", "--help"],
                    [str(python), "-m", "pytest", "-q"]):
        code = _run(command, env)
        if code:
            return code
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("offline", "clean", "live-dev",
                                         "live-heldback", "ci"))
    parser.add_argument("args", nargs=argparse.REMAINDER)
    selected = parser.parse_args()
    if selected.mode == "clean":
        if selected.args:
            parser.error("clean runs its fixed smoke test and full offline suite")
        return _clean()
    if selected.mode in {"offline", "ci"}:
        return _run([sys.executable, "-m", "pytest", "-q", *selected.args],
                    child_environment(selected.mode))
    if selected.mode == "live-heldback":
        frozen_heldback()
    args = selected.args[1:] if selected.args[:1] == ["--"] else selected.args
    if not args:
        parser.error("A live environment needs explicit run_eval.py arguments")
    return _run([sys.executable, "run_eval.py", *args],
                child_environment(selected.mode))


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(2)

