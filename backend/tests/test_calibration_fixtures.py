"""Safety checks for the synthetic API calibration fixture loader."""

from __future__ import annotations

import json
import sys

import pytest

from simulations import run_api_calibration as calibration
from simulations.run_api_calibration import get_case_bank, safe_assignment


def write_bank(tmp_path, value: object):
    path = tmp_path / "case-bank.json"
    path.write_text(json.dumps(value), encoding="utf-8")
    return path


def stub_health_client(monkeypatch, *, provider_mode: str, experiment_mode: str):
    class HealthResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {"provider_mode": provider_mode, "experiment_mode": experiment_mode}

    class HealthOnlyClient:
        def __init__(self, **_kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_exc_info):
            return False

        def get(self, _url):
            return HealthResponse()

    monkeypatch.setattr(calibration.httpx, "Client", HealthOnlyClient)


@pytest.mark.parametrize(
    "bank",
    [
        {"cases": [{"id": "synthetic-case"}]},
        {"synthetic_only": False, "cases": [{"id": "synthetic-case"}]},
        {"synthetic_only": True, "cases": []},
    ],
)
def test_case_bank_must_be_nonempty_and_explicitly_synthetic(tmp_path, bank):
    with pytest.raises(ValueError, match="non-empty and marked synthetic_only"):
        get_case_bank(write_bank(tmp_path, bank))


@pytest.mark.parametrize(
    "case_ids",
    [
        ["duplicate", "duplicate"],
        ["valid", ""],
        ["valid", None],
        ["valid", 7],
    ],
)
def test_case_bank_requires_unique_nonempty_string_ids(tmp_path, case_ids):
    bank = {
        "synthetic_only": True,
        "cases": [{"id": case_id} for case_id in case_ids],
    }

    with pytest.raises(ValueError, match="scenario ids|non-empty string id"):
        get_case_bank(write_bank(tmp_path, bank))


def test_assignment_manifest_projection_discards_unrecognized_fields():
    assignment = safe_assignment(
        {
            "mode": "fixture",
            "variant": "expert",
            "exposed": True,
            "case_token": "private-case-token",
            "api_key": "private-api-key",
        },
        default_mode="unconfigured",
    )

    assert assignment == {"mode": "fixture", "variant": "expert", "exposed": True}


def test_assignment_manifest_projection_falls_back_for_unknown_values():
    assignment = safe_assignment(
        {"mode": "unexpected", "variant": "unreviewed", "exposed": 1},
        default_mode="unconfigured",
    )

    assert assignment == {"mode": "unconfigured", "variant": None, "exposed": False}


def test_calibration_refuses_a_live_flagsmith_environment(tmp_path, monkeypatch):
    output_dir = tmp_path / "artifacts"
    stub_health_client(monkeypatch, provider_mode="gemini", experiment_mode="flagsmith")
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "run_api_calibration.py",
            "--phase",
            "calibration",
            "--base-url",
            "http://127.0.0.1:8000/api",
            "--output-dir",
            str(output_dir),
        ],
    )

    with pytest.raises(SystemExit, match="Calibration is blocked in a live Flagsmith environment"):
        calibration.main()

    assert list(output_dir.iterdir()) == []


def test_deterministic_calibration_requires_explicit_opt_in(tmp_path, monkeypatch):
    output_dir = tmp_path / "artifacts"
    stub_health_client(monkeypatch, provider_mode="deterministic", experiment_mode="unconfigured")
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "run_api_calibration.py",
            "--phase",
            "calibration",
            "--base-url",
            "http://127.0.0.1:8000/api",
            "--output-dir",
            str(output_dir),
        ],
    )

    with pytest.raises(SystemExit, match="Deterministic provider is allowed only with --allow-deterministic"):
        calibration.main()

    assert list(output_dir.iterdir()) == []
