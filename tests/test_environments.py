"""The offline and live entry points keep keys, network, and results separated."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from scripts.environments import child_environment, frozen_heldback


ROOT = Path(__file__).resolve().parents[1]
GUARD = ROOT / "scripts" / "offline_guard"


def test_offline_environment_removes_keys_and_sets_network_guard():
    env = child_environment("offline", {"DEEPSEEK_API_KEY": "fake-key",
                                        "QWEN_API_KEY": "fake-qwen-key"})
    assert "DEEPSEEK_API_KEY" not in env
    assert "QWEN_API_KEY" not in env
    assert env["PYTHON_DOTENV_DISABLED"] == "1"
    assert env["HARNESS_ENV"] == "offline"
    assert str(GUARD) in env["PYTHONPATH"].split(os.pathsep)


def test_guard_blocks_socket_even_if_key_is_present():
    env = os.environ.copy()
    env["PYTHONPATH"] = str(GUARD) + os.pathsep + env.get("PYTHONPATH", "")
    env["DEEPSEEK_API_KEY"] = "fake-present-key"
    probe = subprocess.run(
        [sys.executable, "-c", "import socket; socket.socket().connect(('127.0.0.1', 1))"],
        cwd=ROOT, env=env, capture_output=True, text=True, timeout=10,
    )
    assert probe.returncode != 0
    assert "offline network disabled" in probe.stderr


def test_live_results_and_caches_have_distinct_roots():
    dev = child_environment("live-dev", {})
    heldback = child_environment("live-heldback", {})
    assert dev["HARNESS_RESULTS_DIR"] != heldback["HARNESS_RESULTS_DIR"]
    assert "offline_guard" not in dev.get("PYTHONPATH", "")
    assert "offline_guard" not in heldback.get("PYTHONPATH", "")


def test_heldback_refuses_unfrozen_set(tmp_path):
    with pytest.raises(RuntimeError, match="frozen"):
        frozen_heldback(tmp_path)


def _write_frozen_set(tmp_path):
    import hashlib
    import json

    held_back = tmp_path / "data" / "held_back"
    (held_back / "ground_truth").mkdir(parents=True)
    pdf_bytes = b"%PDF-1.4 fixture bytes"
    gt_bytes = json.dumps({"doc_id": "fixture", "fields": []}).encode("utf-8")
    (held_back / "doc.pdf").write_bytes(pdf_bytes)
    (held_back / "ground_truth" / "doc.json").write_bytes(gt_bytes)
    manifest = {"documents": [{
        "pdf": "doc.pdf", "pdf_sha256": hashlib.sha256(pdf_bytes).hexdigest(),
        "ground_truth": "./ground_truth/doc.json",
        "ground_truth_sha256": hashlib.sha256(gt_bytes).hexdigest(),
    }]}
    (held_back / "FREEZE_MANIFEST.json").write_text(json.dumps(manifest), encoding="utf-8")
    return held_back, pdf_bytes


def test_heldback_accepts_the_real_freeze_manifest_schema_against_the_real_dataset():
    """The authoritative source is data/held_back/FREEZE_MANIFEST.json itself -- no
    substitute freeze file, no regenerated fingerprints."""
    manifest = frozen_heldback()
    assert manifest["totals"]["documents"] == 7
    assert len(manifest["documents"]) == 7


def test_heldback_document_types_registry_covers_exactly_the_frozen_set():
    """document_types.json is a sidecar, reporting-only registry (never the frozen
    manifest, ground truth, or model prompt) -- it must still name exactly the 7
    frozen doc_ids, no more and no fewer, or a held-back report would silently show
    some documents as "unknown" again."""
    import json

    manifest = frozen_heldback()
    doc_ids = {Path(entry["pdf"]).stem for entry in manifest["documents"]}
    types_path = ROOT / "data" / "held_back" / "document_types.json"
    registry = json.loads(types_path.read_text(encoding="utf-8"))
    registered_ids = {entry["doc_id"] for entry in registry}
    assert registered_ids == doc_ids
    assert all(entry["type"] and isinstance(entry["type"], str) for entry in registry)


def test_heldback_accepts_a_valid_frozen_set(tmp_path):
    _write_frozen_set(tmp_path)
    manifest = frozen_heldback(tmp_path)
    assert manifest["documents"][0]["pdf"] == "doc.pdf"


def test_heldback_refuses_a_modified_pdf(tmp_path):
    held_back, _ = _write_frozen_set(tmp_path)
    (held_back / "doc.pdf").write_bytes(b"%PDF-1.4 a single byte changed here")
    with pytest.raises(RuntimeError, match="mismatch"):
        frozen_heldback(tmp_path)


def test_heldback_refuses_a_modified_ground_truth(tmp_path):
    import json

    held_back, _ = _write_frozen_set(tmp_path)
    (held_back / "ground_truth" / "doc.json").write_text(
        json.dumps({"doc_id": "fixture", "fields": [{"field": "added", "value": 1}]}),
        encoding="utf-8")
    with pytest.raises(RuntimeError, match="mismatch"):
        frozen_heldback(tmp_path)


def test_heldback_refuses_a_missing_frozen_file(tmp_path):
    held_back, _ = _write_frozen_set(tmp_path)
    (held_back / "doc.pdf").unlink()
    with pytest.raises(RuntimeError, match="missing"):
        frozen_heldback(tmp_path)


def test_heldback_refuses_an_inconsistent_manifest_entry(tmp_path):
    import json

    held_back, _ = _write_frozen_set(tmp_path)
    manifest = json.loads((held_back / "FREEZE_MANIFEST.json").read_text(encoding="utf-8"))
    del manifest["documents"][0]["ground_truth_sha256"]
    (held_back / "FREEZE_MANIFEST.json").write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(RuntimeError, match="no valid frozen fingerprint"):
        frozen_heldback(tmp_path)


def test_core_run_uses_environment_result_root_and_records_it(tmp_path, monkeypatch):
    import json
    import pymupdf
    from src.core_pipeline import run_text_page

    pdf_path = tmp_path / "sample.pdf"
    pdf = pymupdf.open()
    pdf.new_page().insert_text((72, 72),
                               "Invoice number INV-4102; amount $128.40; vendor Northvale")
    pdf.save(pdf_path)
    pdf.close()
    result_root = tmp_path / "live-dev"
    monkeypatch.setenv("HARNESS_RESULTS_DIR", str(result_root))
    monkeypatch.setenv("HARNESS_ENV", "live-dev")

    def recorded(_messages):
        return {"content": '{"facts": []}', "usage": {},
                "api_created_at": None, "latency_seconds": 0.0}

    run = run_text_page("sample", pdf_path, 1, "https://example.org/sample.pdf",
                        model_request=recorded)
    manifest = json.loads((run / "manifest.json").read_text(encoding="utf-8"))
    assert result_root in run.parents
    assert manifest["environment"] == "live-dev"

