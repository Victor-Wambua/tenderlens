"""Structural validation of OCDS releases.

This is a deliberately compact JSON Schema covering the fields the pipeline relies on (OCDS 1.1 shapes).
It is NOT a replacement for the official OCDS release schema; see docs/DATA-SOURCES.md.
"""
from __future__ import annotations

from typing import Any

from jsonschema import Draft202012Validator

_AMOUNT = {"type": "object", "properties": {"amount": {"type": ["number", "string", "null"]}, "currency": {"type": ["string", "null"]}}}
_PERIOD = {"type": "object", "properties": {"startDate": {"type": ["string", "null"]}, "endDate": {"type": ["string", "null"]}}}

RELEASE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["ocid", "id", "date", "tag"],
    "properties": {
        "ocid": {"type": "string", "minLength": 1},
        "id": {"type": "string", "minLength": 1},
        "date": {"type": "string"},
        "tag": {"type": "array", "items": {"type": "string"}},
        "buyer": {"type": "object"},
        "parties": {"type": "array", "items": {"type": "object"}},
        "tender": {"type": "object", "properties": {"value": _AMOUNT, "tenderPeriod": _PERIOD,
                                                      "numberOfTenderers": {"type": ["integer", "null"]}}},
        "awards": {"type": "array", "items": {"type": "object", "properties": {"value": _AMOUNT}}},
        "contracts": {"type": "array", "items": {"type": "object", "properties": {"value": _AMOUNT, "period": _PERIOD}}},
    },
}
_validator = Draft202012Validator(RELEASE_SCHEMA)


def validate_release(rel: Any) -> list[str]:
    if not isinstance(rel, dict):
        return ["release is not a JSON object"]
    return [f"{'/'.join(str(p) for p in e.absolute_path) or '<root>'}: {e.message}" for e in _validator.iter_errors(rel)]
