"""Validate outgoing events against shared JSON schemas (dev mode only)."""
import json
from pathlib import Path
from functools import lru_cache

_SCHEMAS_DIR = Path(__file__).resolve().parents[2] / "shared" / "schemas"


@lru_cache(maxsize=8)
def _load_schema(name: str) -> dict:
    path = _SCHEMAS_DIR / name
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _parse_schema(schema: dict) -> tuple[set[str], dict[str, list[str]]]:
    """Extract valid types and per-type required fields from oneOf schema.

    Returns:
        valid_types: set of known type const values
        required_by_type: mapping of type -> list of required field names (excluding 'type')
    """
    valid_types: set[str] = set()
    required_by_type: dict[str, list[str]] = {}

    defs = schema.get("$defs", {})

    for ref_entry in schema.get("oneOf", []):
        ref = ref_entry.get("$ref", "")
        # e.g. "#/$defs/TextEvent"
        def_name = ref.split("/")[-1] if ref else ""
        variant = defs.get(def_name, ref_entry)

        props = variant.get("properties", {})
        type_prop = props.get("type", {})
        event_type: str | None = type_prop.get("const")
        if not event_type:
            continue

        valid_types.add(event_type)

        required = [f for f in variant.get("required", []) if f != "type"]
        required_by_type[event_type] = required

    return valid_types, required_by_type


def validate_sse_event(event: dict) -> list[str]:
    """Quick structural check of SSE event against agent_event.schema.json.

    Returns list of error strings. Empty list = valid.
    Designed for dev mode only — fast but not exhaustive.
    """
    errors: list[str] = []

    event_type = event.get("type")
    if not event_type:
        errors.append("Missing 'type' field in SSE event")
        return errors

    schema = _load_schema("agent_event.schema.json")
    if not schema:
        return errors

    valid_types, required_by_type = _parse_schema(schema)

    if valid_types and event_type not in valid_types:
        errors.append(
            f"Unknown event type '{event_type}'; valid types: {sorted(valid_types)}"
        )
        return errors

    for field in required_by_type.get(event_type, []):
        if field not in event:
            errors.append(
                f"Event type '{event_type}' missing required field '{field}'"
            )

    return errors
