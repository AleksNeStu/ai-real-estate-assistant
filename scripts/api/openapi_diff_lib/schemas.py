"""Reading an OpenAPI schema and describing the shape of a value in it."""

from __future__ import annotations

import json
from typing import Any


def load_schema(path: str) -> dict[str, Any]:
    """Load an OpenAPI schema from a JSON file."""
    with open(path) as f:
        return json.load(f)


def resolve_ref(spec: dict[str, Any], node: Any) -> Any:
    """Follow a local `$ref` until it reaches a schema that is written out.

    A reference that cannot be followed (or that loops) is returned as it is:
    the comparison then sees the reference itself, which is still a stable
    thing to compare.
    """
    seen: set[str] = set()
    while isinstance(node, dict) and "$ref" in node:
        ref = node["$ref"]
        if not isinstance(ref, str) or not ref.startswith("#/") or ref in seen:
            return node
        seen.add(ref)
        target: Any = spec
        for part in ref[2:].split("/"):
            part = part.replace("~1", "/").replace("~0", "~")
            if not isinstance(target, dict) or part not in target:
                return node
            target = target[part]
        node = target
    return node


def _split_null(node: Any) -> tuple[Any, bool]:
    """The schema without its null member, and whether it accepts null.

    A field that stops accepting null is a change of its own; the type of
    the field underneath it did not move.
    """
    if not isinstance(node, dict):
        return node, False
    for key in ("anyOf", "oneOf"):
        members = node.get(key)
        if not isinstance(members, list):
            continue
        without_null = [
            member
            for member in members
            if not (isinstance(member, dict) and member.get("type") == "null")
        ]
        has_null = len(without_null) != len(members)
        if len(without_null) == 1:
            return without_null[0], has_null
        if without_null:
            return {key: without_null}, has_null
    return node, False


def type_signature(node: Any) -> str:
    """The shape of a value, in a form two schemas can be compared by.

    Two schemas describe the same type when this string is equal. Nullability
    and enum values are not part of it - they are compared separately,
    because a value that leaves an enum is a different kind of change from a
    type that changes.
    """
    node, _ = _split_null(node)
    if not isinstance(node, dict):
        return "?"
    if "$ref" in node:
        return str(node["$ref"])
    if "anyOf" in node:
        members = sorted(type_signature(member) for member in node["anyOf"])
        return "anyOf[" + ", ".join(members) + "]"
    if "oneOf" in node:
        members = sorted(type_signature(member) for member in node["oneOf"])
        return "oneOf[" + ", ".join(members) + "]"
    if "allOf" in node:
        members = sorted(type_signature(member) for member in node["allOf"])
        return "allOf[" + ", ".join(members) + "]"
    if "type" not in node:
        if "properties" in node:
            return "object"
        if "enum" in node:
            return "enum"
        return "any"
    kind = str(node["type"])
    if kind == "array":
        return "array<" + type_signature(node.get("items", {})) + ">"
    if node.get("format"):
        return f"{kind}/{node['format']}"
    return kind


def accepts_null(node: Any) -> bool:
    """Whether a schema accepts null."""
    _, nullable = _split_null(node)
    return nullable


def enum_values(node: Any) -> list[Any] | None:
    """The values an enum allows, when the schema is an enum."""
    if not isinstance(node, dict):
        return None
    values = node.get("enum")
    if isinstance(values, list):
        return list(values)
    return None


def _is_object_schema(node: Any) -> bool:
    """Whether a schema describes an object with properties."""
    return isinstance(node, dict) and "properties" in node
