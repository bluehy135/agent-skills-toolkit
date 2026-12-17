---
name: csv-profile
description: Profile a CSV file - infer column types, count nulls and duplicates, report min/max/mean and top values, and produce a Markdown or JSON data quality report. Use when the user asks to inspect, understand, audit or summarize a CSV file before analysis.
---

# CSV Profile

Produce a quick, dependency-free data quality report for any CSV file:
column types, null rates, unique counts, numeric/date ranges, top values and duplicate rows.

## When to use

- The user uploads or points to a `.csv` file and asks "what's in this data?" / "检查一下数据质量".
- Before writing analysis code: confirm column names, types and null handling.
- Auditing data exports for missing values, duplicates or inconsistent formatting.

## Requirements

- Python 3.9+ (standard library only). Handles UTF-8 (with or without BOM) and GB18030/GBK files.

## Usage

```bash
python scripts/profile_csv.py data.csv
python scripts/profile_csv.py data.csv --top 10
python scripts/profile_csv.py data.csv --delimiter ";" --json
```

### Options

| Option | Description |
| --- | --- |
| `--top N` | Number of most frequent values per column (default: 5) |
| `--delimiter CHAR` | Field delimiter (default: `,`) |
| `--json` | Output structured JSON instead of Markdown |

## Type inference rules

1. **empty** – no non-null values.
2. **integer** – all non-null values match `^[+-]?\d+$`.
3. **number** – all parse as float.
4. **date** – all parse as common date/datetime formats (`YYYY-MM-DD`, `YYYY/MM/DD`, ISO 8601, `YYYYMMDD`, ...).
5. **string** – everything else.

Null tokens (case-insensitive): empty string, `na`, `n/a`, `null`, `none`, `nan`, `nil`, `-`.

## Output

- Markdown: a summary line, a per-column table (`# | Column | Type | Non-null | Null % | Unique | Min | Max | Mean`) and the top values per column.
- JSON: `{file, rows, columns_count, duplicate_rows, columns: [{name, type, count, non_null, nulls, null_percent, unique, sample, min?, max?, mean?, top_values: [{value, count}]}]}`.

## Workflow tips for the agent

1. Run the script on the file; base your description of the data on its output rather than guessing.
2. Highlight columns with high null percentages, surprising types (e.g. an `integer`
   column with `unique == 1`, or a numeric column inferred as `string` because of stray units/symbols)
   and duplicate rows.
3. For very wide files, read the JSON output and summarize only the most relevant columns.
4. The script only reads the file; it never modifies the input.
