"""Deterministic OpenAPI / JSON Schema breaking-change comparator."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

_HTTP_METHODS = frozenset({"get", "post", "put", "patch", "delete", "head", "options"})


def _resolve_schema(schema: Any, root: dict[str, Any], seen: set[str] | None = None) -> dict[str, Any]:
    if not isinstance(schema, dict):
        return {}
    visited = set(seen or ())
    current = schema
    while "$ref" in current and isinstance(current["$ref"], str):
        ref = current["$ref"]
        if ref in visited or not ref.startswith("#/"):
            break
        visited.add(ref)
        target: Any = root
        for part in ref[2:].split("/"):
            if isinstance(target, dict) and part in target:
                target = target[part]
            else:
                target = None
                break
        if isinstance(target, dict):
            current = target
        else:
            break
    return current


def _extract_json_schema(obj: dict[str, Any], root: dict[str, Any]) -> dict[str, Any]:
    content = obj.get("content") or {}
    if isinstance(content, dict):
        for mime in ("application/json", "application/problem+json"):
            if mime in content and isinstance(content[mime], dict):
                return _resolve_schema(content[mime].get("schema") or {}, root)
        for media in content.values():
            if isinstance(media, dict) and "schema" in media:
                return _resolve_schema(media["schema"], root)
    if "schema" in obj:
        return _resolve_schema(obj["schema"], root)
    return {}


def _param_map(path_item: dict[str, Any], op: dict[str, Any], root: dict[str, Any]) -> dict[tuple[str, str], dict[str, Any]]:
    merged: dict[tuple[str, str], dict[str, Any]] = {}
    for container in (path_item.get("parameters") or [], op.get("parameters") or []):
        if not isinstance(container, list):
            continue
        for raw_p in container:
            p = _resolve_schema(raw_p, root)
            name = p.get("name")
            loc = p.get("in")
            if isinstance(name, str) and isinstance(loc, str):
                merged[(loc, name)] = p
    return merged


def _compare_schema_trees(
    base_raw: dict[str, Any],
    pr_raw: dict[str, Any],
    base_root: dict[str, Any],
    pr_root: dict[str, Any],
    location: str,
    direction: str,
    breaking: list[dict[str, Any]],
    non_breaking: list[dict[str, Any]],
    depth: int = 0,
) -> None:
    if depth > 8:
        return
    base = _resolve_schema(base_raw, base_root)
    pr = _resolve_schema(pr_raw, pr_root)
    if not base or not pr:
        return

    base_type = base.get("type")
    pr_type = pr.get("type")
    if base_type and pr_type and base_type != pr_type:
        breaking.append(
            {
                "rule": "TYPE_CHANGED",
                "location": location,
                "message": f"Type changed from '{base_type}' to '{pr_type}'.",
            }
        )
        return

    base_enum = base.get("enum")
    pr_enum = pr.get("enum")
    if isinstance(base_enum, list) and isinstance(pr_enum, list):
        removed_vals = [v for v in base_enum if v not in pr_enum]
        if removed_vals:
            breaking.append(
                {
                    "rule": "ENUM_VALUE_REMOVED",
                    "location": location,
                    "message": f"Removed enum value(s): {removed_vals}.",
                }
            )

    base_props = base.get("properties") if isinstance(base.get("properties"), dict) else {}
    pr_props = pr.get("properties") if isinstance(pr.get("properties"), dict) else {}
    base_req = set(base.get("required") or []) if isinstance(base.get("required"), list) else set()
    pr_req = set(pr.get("required") or []) if isinstance(pr.get("required"), list) else set()

    if direction == "request":
        # New required fields break existing callers
        for field in sorted(pr_req - base_req):
            breaking.append(
                {
                    "rule": "REQUIRED_REQUEST_FIELD_ADDED",
                    "location": f"{location}.{field}",
                    "message": f"Request field '{field}' is newly required.",
                }
            )
        for field in sorted(set(pr_props) - set(base_props)):
            if field not in pr_req:
                non_breaking.append(
                    {
                        "rule": "OPTIONAL_REQUEST_FIELD_ADDED",
                        "location": f"{location}.{field}",
                        "message": f"Added optional request field '{field}'.",
                    }
                )
    else:
        # Removed response fields break existing consumers
        for field in sorted(set(base_props) - set(pr_props)):
            breaking.append(
                {
                    "rule": "RESPONSE_FIELD_REMOVED",
                    "location": f"{location}.{field}",
                    "message": f"Response field '{field}' was removed.",
                }
            )
        for field in sorted(set(pr_props) - set(base_props)):
            non_breaking.append(
                {
                    "rule": "RESPONSE_FIELD_ADDED",
                    "location": f"{location}.{field}",
                    "message": f"Added response field '{field}'.",
                }
            )

    for shared in sorted(set(base_props) & set(pr_props)):
        _compare_schema_trees(
            base_props[shared],
            pr_props[shared],
            base_root,
            pr_root,
            f"{location}.{shared}",
            direction,
            breaking,
            non_breaking,
            depth + 1,
        )

    if isinstance(base.get("items"), dict) and isinstance(pr.get("items"), dict):
        _compare_schema_trees(
            base["items"],
            pr["items"],
            base_root,
            pr_root,
            f"{location}[]",
            direction,
            breaking,
            non_breaking,
            depth + 1,
        )


def compare_openapi_specs(base_spec: dict[str, Any], pr_spec: dict[str, Any]) -> dict[str, Any]:
    """Compare two OpenAPI/Swagger specs and report breaking vs non-breaking contract changes."""
    base_paths = base_spec.get("paths") if isinstance(base_spec.get("paths"), dict) else {}
    pr_paths = pr_spec.get("paths") if isinstance(pr_spec.get("paths"), dict) else {}

    breaking: list[dict[str, Any]] = []
    non_breaking: list[dict[str, Any]] = []

    for path_key in sorted(set(base_paths) - set(pr_paths)):
        breaking.append(
            {
                "rule": "PATH_REMOVED",
                "location": path_key,
                "message": f"Endpoint path '{path_key}' was removed.",
            }
        )

    for path_key in sorted(set(pr_paths) - set(base_paths)):
        non_breaking.append(
            {
                "rule": "PATH_ADDED",
                "location": path_key,
                "message": f"Added endpoint path '{path_key}'.",
            }
        )

    for path_key in sorted(set(base_paths) & set(pr_paths)):
        base_item = base_paths[path_key] if isinstance(base_paths[path_key], dict) else {}
        pr_item = pr_paths[path_key] if isinstance(pr_paths[path_key], dict) else {}

        base_methods = {m.lower() for m in base_item if m.lower() in _HTTP_METHODS}
        pr_methods = {m.lower() for m in pr_item if m.lower() in _HTTP_METHODS}

        for method in sorted(base_methods - pr_methods):
            breaking.append(
                {
                    "rule": "METHOD_REMOVED",
                    "location": f"{method.upper()} {path_key}",
                    "message": f"Method '{method.upper()} {path_key}' was removed.",
                }
            )
        for method in sorted(pr_methods - base_methods):
            non_breaking.append(
                {
                    "rule": "METHOD_ADDED",
                    "location": f"{method.upper()} {path_key}",
                    "message": f"Added method '{method.upper()} {path_key}'.",
                }
            )

        for method in sorted(base_methods & pr_methods):
            endpoint = f"{method.upper()} {path_key}"
            base_op = base_item[method] if isinstance(base_item[method], dict) else {}
            pr_op = pr_item[method] if isinstance(pr_item[method], dict) else {}

            # Compare parameters
            b_params = _param_map(base_item, base_op, base_spec)
            p_params = _param_map(pr_item, pr_op, pr_spec)
            for key in sorted(set(p_params) - set(b_params)):
                p_info = p_params[key]
                is_req = bool(p_info.get("required")) or key[0] == "path"
                if is_req:
                    breaking.append(
                        {
                            "rule": "REQUIRED_PARAM_ADDED",
                            "location": f"{endpoint} [{key[0]}:{key[1]}]",
                            "message": f"Added required {key[0]} parameter '{key[1]}'.",
                        }
                    )
            for key in sorted(set(b_params) & set(p_params)):
                if not b_params[key].get("required") and p_params[key].get("required"):
                    breaking.append(
                        {
                            "rule": "PARAM_BECAME_REQUIRED",
                            "location": f"{endpoint} [{key[0]}:{key[1]}]",
                            "message": f"Parameter '{key[1]}' changed from optional to required.",
                        }
                    )

            # Compare requestBody
            b_body = _resolve_schema(base_op.get("requestBody") or {}, base_spec)
            p_body = _resolve_schema(pr_op.get("requestBody") or {}, pr_spec)
            if not b_body.get("required") and p_body.get("required"):
                breaking.append(
                    {
                        "rule": "REQUIRED_BODY_ADDED",
                        "location": f"{endpoint} requestBody",
                        "message": "Request body changed from optional to required.",
                    }
                )
            b_req_schema = _extract_json_schema(b_body, base_spec)
            p_req_schema = _extract_json_schema(p_body, pr_spec)
            _compare_schema_trees(
                b_req_schema,
                p_req_schema,
                base_spec,
                pr_spec,
                f"{endpoint} request",
                "request",
                breaking,
                non_breaking,
            )

            # Compare success responses (2xx)
            b_resps = base_op.get("responses") if isinstance(base_op.get("responses"), dict) else {}
            p_resps = pr_op.get("responses") if isinstance(pr_op.get("responses"), dict) else {}
            b_2xx = {k for k in b_resps if str(k).startswith("2")}
            p_2xx = {k for k in p_resps if str(k).startswith("2")}
            for status in sorted(b_2xx - p_2xx):
                breaking.append(
                    {
                        "rule": "RESPONSE_STATUS_REMOVED",
                        "location": f"{endpoint} [{status}]",
                        "message": f"Success response status '{status}' was removed.",
                    }
                )
            for status in sorted(b_2xx & p_2xx):
                b_resp_schema = _extract_json_schema(_resolve_schema(b_resps[status], base_spec), base_spec)
                p_resp_schema = _extract_json_schema(_resolve_schema(p_resps[status], pr_spec), pr_spec)
                _compare_schema_trees(
                    b_resp_schema,
                    p_resp_schema,
                    base_spec,
                    pr_spec,
                    f"{endpoint} [{status}] response",
                    "response",
                    breaking,
                    non_breaking,
                )

    return {
        "breaking": bool(breaking),
        "breaking_count": len(breaking),
        "non_breaking_count": len(non_breaking),
        "breaking_changes": breaking,
        "non_breaking_changes": non_breaking,
        "summary": (
            f"Detected {len(breaking)} breaking and {len(non_breaking)} non-breaking contract change(s)."
        ),
    }


def compare_openapi_files(base_path: str | Path, pr_path: str | Path) -> dict[str, Any]:
    """Load two JSON OpenAPI files and compute breaking contract differences."""
    base_data = json.loads(Path(base_path).read_text(encoding="utf-8"))
    pr_data = json.loads(Path(pr_path).read_text(encoding="utf-8"))
    if not isinstance(base_data, dict) or not isinstance(pr_data, dict):
        raise ValueError("Both OpenAPI specification files must contain a top-level JSON object.")
    return compare_openapi_specs(base_data, pr_data)


def check_contract_diff(base: dict[str, Any] | str | Path, pr: dict[str, Any] | str | Path) -> dict[str, Any]:
    """Unified public Python API accepting either OpenAPI dicts or file paths."""
    base_spec = base if isinstance(base, dict) else json.loads(Path(base).read_text(encoding="utf-8"))
    pr_spec = pr if isinstance(pr, dict) else json.loads(Path(pr).read_text(encoding="utf-8"))
    return compare_openapi_specs(base_spec, pr_spec)

