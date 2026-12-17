#!/usr/bin/env python3
"""Profile a CSV file: column types, nulls, uniqueness, ranges and top values.

Usage:
    python profile_csv.py data.csv [--top N] [--json] [--delimiter ,]
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter
from datetime import datetime

NULL_TOKENS = {"", "na", "n/a", "null", "none", "nan", "nil", "-"}
INT_RE = re.compile(r"^[+-]?\d+$")
DATE_FORMATS = (
    "%Y-%m-%d",
    "%Y/%m/%d",
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%Y-%m-%dT%H:%M:%S",
    "%Y%m%d",
)


def is_null(value):
    return value is None or value.strip().lower() in NULL_TOKENS


def parse_date(value):
    text = value.strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).replace(tzinfo=None)
    except ValueError:
        return None


def is_float(value):
    try:
        float(value)
        return True
    except ValueError:
        return False


def infer_type(values):
    if not values:
        return "empty"
    if all(INT_RE.match(v.strip()) for v in values):
        return "integer"
    if all(is_float(v.strip()) for v in values):
        return "number"
    if all(parse_date(v) is not None for v in values):
        return "date"
    return "string"


def profile_column(name, raw_values, top_n):
    total = len(raw_values)
    non_null = [v.strip() for v in raw_values if not is_null(v)]
    nulls = total - len(non_null)
    col_type = infer_type(non_null)
    info = {
        "name": name,
        "type": col_type,
        "count": total,
        "non_null": len(non_null),
        "nulls": nulls,
        "null_percent": round(100.0 * nulls / total, 2) if total else 0.0,
        "unique": len(set(non_null)),
        "sample": non_null[:3],
    }
    if col_type == "integer":
        nums = [int(v) for v in non_null]
        info.update(min=min(nums), max=max(nums), mean=round(sum(nums) / len(nums), 4))
    elif col_type == "number":
        nums = [float(v) for v in non_null]
        info.update(min=min(nums), max=max(nums), mean=round(sum(nums) / len(nums), 4))
    elif col_type == "date":
        dates = [parse_date(v) for v in non_null]
        info.update(min=min(dates).isoformat(sep=" "), max=max(dates).isoformat(sep=" "))
    info["top_values"] = [
        {"value": value, "count": count}
        for value, count in Counter(non_null).most_common(top_n)
    ]
    return info


def read_csv(path, delimiter):
    last_error = None
    for encoding in ("utf-8-sig", "gb18030"):
        try:
            with open(path, "r", encoding=encoding, newline="") as handle:
                rows = list(csv.reader(handle, delimiter=delimiter))
            return rows
        except UnicodeDecodeError as exc:
            last_error = exc
    raise last_error


def profile_file(path, top_n=5, delimiter=","):
    rows = read_csv(path, delimiter)
    rows = [row for row in rows if any(cell.strip() for cell in row)]
    if not rows:
        raise ValueError("CSV file is empty")
    header = rows[0]
    width = len(header)
    names = []
    seen = {}
    for index, raw_name in enumerate(header):
        name = raw_name.strip() or f"column_{index + 1}"
        if name in seen:
            seen[name] += 1
            name = f"{name}_{seen[name]}"
        else:
            seen[name] = 1
        names.append(name)
    data_rows = []
    for row in rows[1:]:
        row = (row + [""] * width)[:width]
        data_rows.append(row)
    total_rows = len(data_rows)
    duplicate_rows = total_rows - len({tuple(row) for row in data_rows})
    columns = []
    for index, name in enumerate(names):
        columns.append(profile_column(name, [row[index] for row in data_rows], top_n))
    return {
        "file": str(path),
        "rows": total_rows,
        "columns_count": width,
        "duplicate_rows": duplicate_rows,
        "columns": columns,
    }


def _fmt_num(value):
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def render_markdown(profile, top_n):
    lines = [
        f"# CSV Profile: {profile['file']}",
        "",
        f"- Rows: {profile['rows']:,}",
        f"- Columns: {profile['columns_count']}",
        f"- Duplicate rows: {profile['duplicate_rows']:,}",
        "",
        "| # | Column | Type | Non-null | Null % | Unique | Min | Max | Mean |",
        "|---|--------|------|----------|--------|--------|-----|-----|------|",
    ]
    for index, col in enumerate(profile["columns"], 1):
        lines.append(
            "| {i} | {name} | {type} | {non_null} | {null_percent}% | {unique} | {min} | {max} | {mean} |".format(
                i=index,
                name=col["name"],
                type=col["type"],
                non_null=f"{col['non_null']:,}",
                null_percent=col["null_percent"],
                unique=f"{col['unique']:,}",
                min=_fmt_num(col.get("min", "")),
                max=_fmt_num(col.get("max", "")),
                mean=_fmt_num(col.get("mean", "")),
            )
        )
    lines += ["", f"## Top values (up to {top_n})"]
    for col in profile["columns"]:
        if not col["top_values"]:
            continue
        lines += ["", f"### {col['name']} ({col['type']})"]
        for item in col["top_values"]:
            share = 100.0 * item["count"] / col["non_null"] if col["non_null"] else 0.0
            lines.append(f"- {item['value']!r}: {item['count']:,} ({share:.1f}%)")
    lines.append("")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="profile_csv.py",
        description="Profile a CSV file: column types, nulls, uniqueness, ranges and top values.",
    )
    parser.add_argument("path", help="path to the CSV file")
    parser.add_argument("--top", type=int, default=5, help="number of top values per column (default 5)")
    parser.add_argument("--delimiter", default=",", help="field delimiter (default: ',')")
    parser.add_argument("--json", action="store_true", help="output JSON instead of Markdown")
    args = parser.parse_args(argv)

    if args.top < 1:
        parser.error("--top must be >= 1")
    try:
        profile = profile_file(args.path, top_n=args.top, delimiter=args.delimiter)
    except (OSError, ValueError, csv.Error) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(profile, ensure_ascii=False, indent=2))
    else:
        print(render_markdown(profile, args.top))
    return 0


if __name__ == "__main__":
    sys.exit(main())
