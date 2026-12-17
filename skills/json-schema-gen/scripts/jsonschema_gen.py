#!/usr/bin/env python3
"""Infer a JSON Schema from a sample JSON document (stdlib only).

Usage:
    python jsonschema_gen.py sample.json [--output schema.json] [--title TITLE]
                                         [--draft 2020-12|draft-07] [--strict]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date, datetime

DRAFT_URLS = {
    "2020-12": "https://json-schema.org/draft/2020-12/schema",
    "draft-07": "http://json-schema.org/draft-07/schema#",
}

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
UUID_RE = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
DATETIME_RE = re.compile(
    r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}:?\d{2})?$"
)
URI_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*://\S+$")
IPV4_RE = re.compile(r"^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})$")

TYPE_ORDER = ("null", "boolean", "integer", "number", "string", "array", "object")


def json_type(value):
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "array"
    if isinstance(value, dict):
        return "object"
    return "string"


def _is_ipv4(text):
    match = IPV4_RE.match(text)
    return bool(match) and all(0 <= int(group) <= 255 for group in match.groups())


def string_format(values):
    if not values:
        return None
    if all(DATETIME_RE.match(v) for v in values):
        try:
            for v in values:
                datetime.fromisoformat(v.replace("Z", "+00:00"))
            return "date-time"
        except ValueError:
            pass
    if all(DATE_RE.match(v) for v in values):
        try:
            for v in values:
                date.fromisoformat(v)
            return "date"
        except ValueError:
            pass
    if all(EMAIL_RE.match(v) for v in values):
        return "email"
    if all(UUID_RE.match(v) for v in values):
        return "uuid"
    if all(URI_RE.match(v) for v in values):
        return "uri"
    if all(_is_ipv4(v) for v in values):
        return "ipv4"
    return None


def schema_from_samples(samples, strict=False):
    """Infer a JSON Schema fragment describing all sample values."""
    if not samples:
        return {}
    types = {json_type(sample) for sample in samples}
    if "integer" in types and "number" in types:
        types.discard("integer")
    ordered = [t for t in TYPE_ORDER if t in types]
    if len(ordered) > 1:
        return {"type": ordered}
    kind = ordered[0]

    schema = {"type": kind}
    if kind in ("integer", "number", "boolean", "null"):
        return schema
    if kind == "string":
        fmt = string_format(samples)
        if fmt:
            schema["format"] = fmt
        return schema
    if kind == "array":
        elements = []
        for sample in samples:
            elements.extend(sample)
        if elements:
            items = schema_from_samples(elements, strict=strict)
            if items:
                schema["items"] = items
        return schema
    # object
    objects = [sample for sample in samples if isinstance(sample, dict)]
    keys = []
    for obj in objects:
        for key in obj:
            if key not in keys:
                keys.append(key)
    properties = {}
    for key in keys:
        values = [obj[key] for obj in objects if key in obj]
        properties[key] = schema_from_samples(values, strict=strict)
    schema["properties"] = properties
    required = [key for key in keys if all(key in obj for obj in objects)]
    if required:
        schema["required"] = required
    if strict:
        schema["additionalProperties"] = False
    return schema


def generate_schema(document, title=None, draft="2020-12", strict=False):
    body = schema_from_samples([document], strict=strict)
    schema = {"$schema": DRAFT_URLS[draft]}
    if title:
        schema["title"] = title
    schema.update(body)
    return schema


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="jsonschema_gen.py",
        description="Infer a JSON Schema from a sample JSON document.",
    )
    parser.add_argument("path", help="path to a sample JSON file")
    parser.add_argument("-o", "--output", help="write the schema to this file (default: stdout)")
    parser.add_argument("--title", help="schema title (default: input file name)")
    parser.add_argument(
        "--draft", choices=("2020-12", "draft-07"), default="2020-12",
        help="target JSON Schema draft (default: 2020-12)",
    )
    parser.add_argument(
        "--strict", action="store_true",
        help='set "additionalProperties": false on every object schema',
    )
    args = parser.parse_args(argv)

    try:
        with open(args.path, "r", encoding="utf-8-sig") as handle:
            document = json.load(handle)
    except OSError as exc:
        print(f"error: cannot read {args.path}: {exc}", file=sys.stderr)
        return 1
    except json.JSONDecodeError as exc:
        print(f"error: invalid JSON in {args.path}: {exc}", file=sys.stderr)
        return 1

    title = args.title
    if not title:
        name = args.path.replace("\\", "/").rsplit("/", 1)[-1]
        stem = name.rsplit(".", 1)[0] if "." in name else name
        title = f"{stem} schema"
    schema = generate_schema(document, title=title, draft=args.draft, strict=args.strict)
    text = json.dumps(schema, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        with open(args.output, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
        print(f"json-schema-gen: wrote {args.output}", file=sys.stderr)
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
