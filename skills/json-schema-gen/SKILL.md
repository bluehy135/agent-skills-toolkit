---
name: json-schema-gen
description: Infer a JSON Schema (draft 2020-12 or draft-07) from a sample JSON document or API response. Use when the user wants a schema, validator, type definition, or contract for an example JSON payload.
---

# JSON Schema Generator

Generate a clean, standards-compliant JSON Schema from one or more sample JSON values.
Useful for documenting APIs, validating payloads, and generating typed models.

## When to use

- The user provides a JSON sample and asks for a schema / JSON Schema / validator.
- Documenting an API response or config file structure.
- Bootstrapping typed models (TypeScript, Python, Go, ...) from real data.

## Requirements

- Python 3.9+ (standard library only).

## Usage

```bash
python scripts/jsonschema_gen.py sample.json
python scripts/jsonschema_gen.py sample.json -o schema.json --title "User"
python scripts/jsonschema_gen.py sample.json --draft draft-07 --strict
```

### Options

| Option | Description |
| --- | --- |
| `-o, --output FILE` | Write the schema to a file (default: stdout) |
| `--title TEXT` | Schema title (default: derived from the file name) |
| `--draft` | `2020-12` (default) or `draft-07` |
| `--strict` | Add `"additionalProperties": false` to every object schema |

## Inference rules

- `null` / boolean / integer / number / string / array / object are detected directly;
  `integer` + `number` together collapse to `number`.
- Arrays merge the schemas of **all** elements (e.g. `[{"a":1},{"a":2,"b":"x"}]` →
  object with `properties.a`, `properties.b` and `required: ["a"]`).
- Objects mark a key as `required` only when every sample object contains it.
- Strings get `format` when all values match: `date-time`, `date`, `email`, `uuid`, `uri`, `ipv4`.
- Conflicting types become an array, e.g. `{"type": ["null", "string"]}`.

## Example

Input `user.json`:

```json
{
  "id": 1,
  "email": "alice@example.com",
  "active": true,
  "tags": ["admin", "beta"],
  "created_at": "2026-01-01T08:00:00Z"
}
```

Output:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "user schema",
  "type": "object",
  "properties": {
    "id": {"type": "integer"},
    "email": {"type": "string", "format": "email"},
    "active": {"type": "boolean"},
    "tags": {"type": "array", "items": {"type": "string"}},
    "created_at": {"type": "string", "format": "date-time"}
  },
  "required": ["id", "email", "active", "tags", "created_at"]
}
```

## Workflow tips for the agent

1. Save the user's sample JSON to a file and run the script; do not hand-write the schema when a sample exists.
2. For arrays of records, wrap several representative records in the sample so optional fields are inferred correctly.
3. After generating, validate with any draft 2020-12 validator if the user needs proof, and tell
   the user that `required` reflects only the fields present in the sample.
4. Prefer `--strict` only when the user explicitly wants to reject unknown properties.
