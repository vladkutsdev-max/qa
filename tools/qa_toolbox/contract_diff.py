"""Deterministic OpenAPI (YAML & JSON) breaking-change comparator and negative contract vector generator."""

from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

try:
    import yaml as _pyyaml  # type: ignore[import-untyped]
except ImportError:
    _pyyaml = None

_HTTP_METHODS = frozenset({"get", "post", "put", "patch", "delete", "head", "options"})


def _strip_yaml_comment(line: str) -> str:
    in_single = False
    in_double = False
    for idx, ch in enumerate(line):
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single and (idx == 0 or line[idx - 1] != "\\"):
            in_double = not in_double
        elif ch == "#" and not in_single and not in_double and (idx == 0 or line[idx - 1].isspace()):
            return line[:idx].rstrip()
    return line.rstrip()


def _parse_yaml_scalar(token: str, anchors: dict[str, Any]) -> Any:
    val = token.strip()
    if not val:
        return ""
    if val.startswith("*"):
        return anchors.get(val[1:].strip())
    if val.startswith("&"):
        parts = val.split(None, 1)
        anchor_name = parts[0][1:]
        rest = parts[1] if len(parts) > 1 else ""
        parsed_val = _parse_yaml_scalar(rest, anchors) if rest else {}
        anchors[anchor_name] = parsed_val
        return parsed_val
    if (val.startswith('"') and val.endswith('"')) or (val.startswith("'") and val.endswith("'")):
        if val.startswith('"'):
            try:
                return json.loads(val)
            except json.JSONDecodeError:
                return val[1:-1]
        return val[1:-1].replace("''", "'")
    if (val.startswith("{") and val.endswith("}")) or (val.startswith("[") and val.endswith("]")):
        try:
            return json.loads(val)
        except json.JSONDecodeError:
            if val.startswith("[") and val.endswith("]"):
                inner = val[1:-1].strip()
                if not inner:
                    return []
                return [_parse_yaml_scalar(p, anchors) for p in inner.split(",")]
    low = val.lower()
    if low in {"null", "~"}:
        return None
    if low == "true":
        return True
    if low == "false":
        return False
    if re.fullmatch(r"-?\d+", val):
        return int(val)
    if re.fullmatch(r"-?\d+\.\d+", val):
        return float(val)
    return val


def _split_yaml_key_val(text: str) -> tuple[str, str] | None:
    in_single = False
    in_double = False
    for idx, ch in enumerate(text):
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single and (idx == 0 or text[idx - 1] != "\\"):
            in_double = not in_double
        elif ch == ":" and not in_single and not in_double and (idx + 1 == len(text) or text[idx + 1].isspace()):
            raw_k = text[:idx].strip()
            if (raw_k.startswith('"') and raw_k.endswith('"')) or (raw_k.startswith("'") and raw_k.endswith("'")):
                raw_k = raw_k[1:-1]
            return raw_k, text[idx + 1 :].strip()
    return None


_BLOCK_SCALAR_RE = re.compile(r"^([|>])([+-]?)([1-9]?)$")


def _consume_block_scalar(
    raw_lines: list[str],
    header_line_idx: int,
    parent_indent: int,
    style: str,
) -> tuple[str, int]:
    match = _BLOCK_SCALAR_RE.match(style.strip())
    assert match is not None
    kind, chomp, indent_digit = match.groups()

    idx = header_line_idx + 1
    first_nonempty_indent: int | None = None
    scan = idx
    while scan < len(raw_lines):
        raw = raw_lines[scan]
        if raw.strip():
            first_nonempty_indent = len(raw) - len(raw.lstrip(" "))
            break
        scan += 1

    if first_nonempty_indent is None or first_nonempty_indent <= parent_indent:
        return "", scan

    block_indent = (parent_indent + int(indent_digit)) if indent_digit else first_nonempty_indent
    captured: list[str] = []
    trailing_blanks = 0
    while idx < len(raw_lines):
        raw = raw_lines[idx]
        if not raw.strip():
            captured.append("")
            trailing_blanks += 1
            idx += 1
            continue
        ind = len(raw) - len(raw.lstrip(" "))
        if ind < block_indent:
            break
        trailing_blanks = 0
        captured.append(raw[block_indent:] if len(raw) >= block_indent else "")
        idx += 1

    content_lines = captured[: len(captured) - trailing_blanks] if trailing_blanks else captured
    if not content_lines and not captured:
        return "", idx

    if kind == ">":
        paragraphs: list[str] = []
        current_para: list[str] = []
        for line in content_lines:
            if line == "":
                if current_para:
                    paragraphs.append(" ".join(current_para))
                    current_para = []
                paragraphs.append("")
            else:
                current_para.append(line.strip())
        if current_para:
            paragraphs.append(" ".join(current_para))
        rendered = "\n".join(paragraphs)
    else:
        rendered = "\n".join(content_lines)

    if chomp == "-":
        return rendered, idx
    if chomp == "+":
        extra_nl = "\n" * (trailing_blanks + 1)
        return rendered + extra_nl, idx
    return (rendered + "\n") if rendered else "", idx


def _parse_yaml_stdlib(text: str) -> Any:
    """Zero-dependency YAML subset parser covering OpenAPI YAML mappings, sequences, block scalars, and anchors."""
    raw_lines = text.splitlines()
    tokens: list[tuple[int, str, int]] = []
    for line_idx, raw_line in enumerate(raw_lines):
        cleaned = _strip_yaml_comment(raw_line)
        if not cleaned.strip() or cleaned.strip() in {"---", "..."}:
            continue
        indent = len(cleaned) - len(cleaned.lstrip(" "))
        tokens.append((indent, cleaned.strip(), line_idx))

    if not tokens:
        return {}

    anchors: dict[str, Any] = {}

    def _skip_past(index: int, end_raw_idx: int) -> int:
        while index < len(tokens) and tokens[index][2] < end_raw_idx:
            index += 1
        return index

    def _parse_block(index: int, min_indent: int) -> tuple[Any, int]:
        if index >= len(tokens):
            return {}, index
        cur_indent, cur_text, _ = tokens[index]
        if cur_text.startswith("- ") or cur_text == "-":
            items: list[Any] = []
            while index < len(tokens):
                ind, txt, raw_idx = tokens[index]
                if ind < min_indent or ind != cur_indent or not (txt.startswith("- ") or txt == "-"):
                    break
                after_dash = txt[1:].strip()
                index += 1
                if not after_dash:
                    val, index = _parse_block(index, ind + 1)
                    items.append(val)
                    continue
                if _BLOCK_SCALAR_RE.match(after_dash):
                    val, end_raw = _consume_block_scalar(raw_lines, raw_idx, ind, after_dash)
                    items.append(val)
                    index = _skip_past(index, end_raw)
                    continue
                kv = _split_yaml_key_val(after_dash)
                if kv is not None:
                    k, v_str = kv
                    obj: dict[str, Any] = {}
                    if v_str and _BLOCK_SCALAR_RE.match(v_str):
                        obj[k], end_raw = _consume_block_scalar(raw_lines, raw_idx, ind + 2, v_str)
                        index = _skip_past(index, end_raw)
                    elif v_str:
                        obj[k] = _parse_yaml_scalar(v_str, anchors)
                    else:
                        obj[k], index = _parse_block(index, ind + 2)
                    while index < len(tokens) and tokens[index][0] >= ind + 2:
                        sub_ind, sub_txt, sub_raw_idx = tokens[index]
                        if sub_txt.startswith("- "):
                            break
                        sub_kv = _split_yaml_key_val(sub_txt)
                        if sub_kv is None:
                            index += 1
                            continue
                        sk, sv = sub_kv
                        index += 1
                        if sv and _BLOCK_SCALAR_RE.match(sv):
                            obj[sk], end_raw = _consume_block_scalar(raw_lines, sub_raw_idx, sub_ind, sv)
                            index = _skip_past(index, end_raw)
                        elif sv:
                            obj[sk] = _parse_yaml_scalar(sv, anchors)
                        else:
                            obj[sk], index = _parse_block(index, sub_ind + 1)
                    items.append(obj)
                else:
                    items.append(_parse_yaml_scalar(after_dash, anchors))
            return items, index

        mapping: dict[str, Any] = {}
        while index < len(tokens):
            ind, txt, raw_idx = tokens[index]
            if ind < min_indent or txt.startswith("- "):
                break
            kv = _split_yaml_key_val(txt)
            if kv is None:
                index += 1
                continue
            k, v_str = kv
            index += 1
            if v_str:
                if _BLOCK_SCALAR_RE.match(v_str):
                    val, end_raw = _consume_block_scalar(raw_lines, raw_idx, ind, v_str)
                    mapping[k] = val
                    index = _skip_past(index, end_raw)
                    continue
                if v_str.startswith("&"):
                    anchor_parts = v_str.split(None, 1)
                    anchor_id = anchor_parts[0][1:]
                    if len(anchor_parts) == 1 and index < len(tokens) and tokens[index][0] > ind:
                        val, index = _parse_block(index, ind + 1)
                        anchors[anchor_id] = val
                        mapping[k] = val
                        continue
                mapping[k] = _parse_yaml_scalar(v_str, anchors)
            else:
                if index < len(tokens) and tokens[index][0] > ind:
                    val, index = _parse_block(index, ind + 1)
                elif index < len(tokens) and tokens[index][0] == ind and tokens[index][1].startswith("- "):
                    val, index = _parse_block(index, ind)
                else:
                    val = {}
                mapping[k] = val
        return mapping, index

    parsed, _ = _parse_block(0, tokens[0][0])
    return parsed


def parse_openapi_text(text: str) -> dict[str, Any]:
    """Parse JSON or YAML OpenAPI specification text into a dictionary."""
    stripped = text.lstrip()
    if stripped.startswith("{"):
        data = json.loads(text)
    elif _pyyaml is not None:
        data = _pyyaml.safe_load(text)
    else:
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            data = _parse_yaml_stdlib(text)
    if not isinstance(data, dict):
        raise ValueError("OpenAPI specification must parse into a top-level object/mapping.")
    return data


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

    if isinstance(current.get("allOf"), list):
        merged: dict[str, Any] = {k: v for k, v in current.items() if k != "allOf"}
        props: dict[str, Any] = dict(merged.get("properties") or {})
        req: list[str] = list(merged.get("required") or [])
        for part in current["allOf"]:
            resolved_part = _resolve_schema(part, root, visited)
            if "type" in resolved_part and "type" not in merged:
                merged["type"] = resolved_part["type"]
            for pk, pv in (resolved_part.get("properties") or {}).items():
                props[pk] = pv
            for rk in resolved_part.get("required") or []:
                if rk not in req:
                    req.append(rk)
        if props:
            merged["properties"] = props
        if req:
            merged["required"] = req
        return merged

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


def _union_signatures(variants: list[Any], root: dict[str, Any]) -> list[str]:
    sigs: list[str] = []
    for var in variants:
        if isinstance(var, dict) and isinstance(var.get("$ref"), str):
            sigs.append(var["$ref"].rsplit("/", 1)[-1])
        else:
            res = _resolve_schema(var, root)
            if isinstance(res.get("type"), str):
                sigs.append(res["type"])
    return sigs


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

    for union_key in ("oneOf", "anyOf"):
        b_variants = base.get(union_key)
        p_variants = pr.get(union_key)
        if isinstance(b_variants, list) and isinstance(p_variants, list):
            b_sigs = _union_signatures(b_variants, base_root)
            p_sigs = set(_union_signatures(p_variants, pr_root))
            dropped = [s for s in b_sigs if s not in p_sigs]
            if dropped:
                breaking.append(
                    {
                        "rule": "UNION_VARIANT_REMOVED",
                        "location": f"{location}.{union_key}",
                        "message": f"Removed {union_key} variant(s): {dropped}.",
                    }
                )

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


def generate_contract_test_vectors(spec: dict[str, Any]) -> list[dict[str, Any]]:
    """Synthesize deterministic negative, auth, enum, and boundary API test vectors from an OpenAPI spec."""
    vectors: list[dict[str, Any]] = []
    paths = spec.get("paths") if isinstance(spec.get("paths"), dict) else {}
    global_security = bool(spec.get("security"))

    for path_key, path_item in sorted(paths.items()):
        if not isinstance(path_item, dict):
            continue
        for method, raw_op in sorted(path_item.items()):
            if method.lower() not in _HTTP_METHODS or not isinstance(raw_op, dict):
                continue
            endpoint = f"{method.upper()} {path_key}"
            has_security = bool(raw_op.get("security")) or (global_security and raw_op.get("security") != [])
            if has_security:
                vectors.append(
                    {
                        "endpoint": endpoint,
                        "category": "MISSING_AUTH_401",
                        "expected_status": [401, 403],
                        "payload": None,
                        "description": f"Verify unauthenticated request to {endpoint} is rejected (401/403).",
                    }
                )

            if "{" in path_key:
                vectors.append(
                    {
                        "endpoint": endpoint,
                        "category": "INVALID_PATH_PARAM_404_400",
                        "expected_status": [400, 404, 422],
                        "payload": {"path_param": "__nonexistent__"},
                        "description": f"Verify nonexistent/malformed path ID on {endpoint} returns 400/404 cleanly.",
                    }
                )

            body_obj = _resolve_schema(raw_op.get("requestBody") or {}, spec)
            req_schema = _extract_json_schema(body_obj, spec)
            props = req_schema.get("properties") if isinstance(req_schema.get("properties"), dict) else {}
            req_fields = list(req_schema.get("required") or []) if isinstance(req_schema.get("required"), list) else []

            base_payload: dict[str, Any] = {}
            for fname, raw_fschema in props.items():
                fschema = _resolve_schema(raw_fschema, spec)
                if isinstance(fschema.get("enum"), list) and fschema["enum"]:
                    base_payload[fname] = fschema["enum"][0]
                elif fschema.get("type") == "integer":
                    base_payload[fname] = int(fschema.get("minimum", 1))
                elif fschema.get("type") == "number":
                    base_payload[fname] = float(fschema.get("minimum", 1.0))
                elif fschema.get("type") == "boolean":
                    base_payload[fname] = True
                elif fschema.get("type") == "array":
                    base_payload[fname] = []
                else:
                    base_payload[fname] = "sample"

            for rfield in sorted(req_fields):
                mutated = dict(base_payload)
                mutated.pop(rfield, None)
                vectors.append(
                    {
                        "endpoint": endpoint,
                        "category": "MISSING_REQUIRED_FIELD_400",
                        "expected_status": [400, 422],
                        "payload": mutated,
                        "description": f"Omit required field '{rfield}' on {endpoint}; expect 400/422 validation error.",
                    }
                )

            for fname, raw_fschema in sorted(props.items()):
                fschema = _resolve_schema(raw_fschema, spec)
                if isinstance(fschema.get("enum"), list):
                    bad_enum = dict(base_payload)
                    bad_enum[fname] = "__INVALID_ENUM_VALUE__"
                    vectors.append(
                        {
                            "endpoint": endpoint,
                            "category": "INVALID_ENUM_400",
                            "expected_status": [400, 422],
                            "payload": bad_enum,
                            "description": f"Send unsupported enum value for '{fname}' on {endpoint}.",
                        }
                    )
                if fschema.get("type") in {"integer", "number"}:
                    below_min = (fschema["minimum"] - 1) if isinstance(fschema.get("minimum"), int | float) else -1
                    bad_num = dict(base_payload)
                    bad_num[fname] = below_min
                    vectors.append(
                        {
                            "endpoint": endpoint,
                            "category": "NUMERIC_BOUNDARY_400",
                            "expected_status": [400, 422],
                            "payload": bad_num,
                            "description": f"Test lower numeric boundary {fname}={below_min} on {endpoint}.",
                        }
                    )

    return vectors


_PATH_PARAM_RE = re.compile(r"\{([^}]+)\}")


def _substitute_path_params(path_template: str, *, category: str) -> str:
    replacement = "__nonexistent__" if category == "INVALID_PATH_PARAM_404_400" else "sample-1"
    return _PATH_PARAM_RE.sub(urllib.parse.quote(replacement, safe=""), path_template)


def execute_contract_vectors(
    base_url: str,
    vectors: list[dict[str, Any]],
    *,
    headers: dict[str, str] | None = None,
    timeout_s: float = 5.0,
) -> dict[str, Any]:
    """Execute generated negative/auth/boundary OpenAPI test vectors against a live HTTP(S) target."""
    parsed = urllib.parse.urlparse(base_url)
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
        raise ValueError(f"base_url must be a valid http:// or https:// URL, got: {base_url!r}")

    clean_base = base_url.rstrip("/")
    supplied_headers = dict(headers or {})
    auth_header_keys = {"authorization", "x-api-key", "cookie", "proxy-authorization"}

    results: list[dict[str, Any]] = []
    passed_count = 0

    for vec in vectors:
        endpoint = str(vec.get("endpoint", ""))
        if " " not in endpoint:
            continue
        method, raw_path = endpoint.split(" ", 1)
        method_up = method.upper()
        category = str(vec.get("category", "UNKNOWN"))
        expected_status = [int(code) for code in (vec.get("expected_status") or [])]

        concrete_path = _substitute_path_params(raw_path.strip(), category=category)
        if not concrete_path.startswith("/"):
            concrete_path = "/" + concrete_path
        url = f"{clean_base}{concrete_path}"

        req_headers: dict[str, str] = {}
        for hk, hv in supplied_headers.items():
            if category == "MISSING_AUTH_401" and hk.lower() in auth_header_keys:
                continue
            req_headers[hk] = hv

        payload = vec.get("payload")
        body_bytes: bytes | None = None
        if payload is not None and method_up not in {"GET", "HEAD", "DELETE"}:
            body_bytes = json.dumps(payload).encode("utf-8")
            req_headers.setdefault("Content-Type", "application/json")

        req = urllib.request.Request(url=url, data=body_bytes, headers=req_headers, method=method_up)
        t0 = time.monotonic()
        actual_status: int | None = None
        error_msg: str | None = None
        try:
            with urllib.request.urlopen(req, timeout=timeout_s) as resp:
                actual_status = int(resp.status)
        except urllib.error.HTTPError as http_err:
            actual_status = int(http_err.code)
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            error_msg = str(exc)
        latency_ms = round((time.monotonic() - t0) * 1000.0, 2)

        passed = actual_status is not None and (not expected_status or actual_status in expected_status)
        if passed:
            passed_count += 1

        results.append(
            {
                "endpoint": endpoint,
                "url": url,
                "category": category,
                "expected_status": expected_status,
                "actual_status": actual_status,
                "passed": passed,
                "latency_ms": latency_ms,
                "error": error_msg,
            }
        )

    total = len(results)
    return {
        "base_url": clean_base,
        "total": total,
        "passed": passed_count,
        "failed": total - passed_count,
        "all_passed": total == 0 or passed_count == total,
        "results": results,
    }


def compare_openapi_files(base_path: str | Path, pr_path: str | Path) -> dict[str, Any]:
    """Load two JSON or YAML OpenAPI files and compute breaking contract differences."""
    base_data = parse_openapi_text(Path(base_path).read_text(encoding="utf-8"))
    pr_data = parse_openapi_text(Path(pr_path).read_text(encoding="utf-8"))
    return compare_openapi_specs(base_data, pr_data)


def check_contract_diff(base: dict[str, Any] | str | Path, pr: dict[str, Any] | str | Path) -> dict[str, Any]:
    """Unified public Python API accepting either OpenAPI dicts or JSON/YAML file paths."""
    base_spec = base if isinstance(base, dict) else parse_openapi_text(Path(base).read_text(encoding="utf-8"))
    pr_spec = pr if isinstance(pr, dict) else parse_openapi_text(Path(pr).read_text(encoding="utf-8"))
    return compare_openapi_specs(base_spec, pr_spec)
