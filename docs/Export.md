# Export

The only export feature in this repository is the `export_results` MCP tool. It
formats a result object the caller passes in and returns the text — it does not
write, compress or encrypt files.

Two formats are supported: `json` and `csv`.

## JSON

`format: "json"` (the default) pretty-prints the object with two-space indentation.
Both servers render values the way `JSON.stringify` renders them: numbers use their
shortest round-tripping digits with no `.0` tail (`1.0` becomes `1`, `1e16` becomes
`10000000000000000`), a number outside the double range (such as `1e400` or an integer
with more than 308 digits) becomes `null`, a boolean value is `true` or `false`, `null`
stays `null`, and strings use JSON escaping. Object keys follow JavaScript property
order: integer-like keys (`"0"` to `"4294967294"`) come first in numeric order, and the
other keys keep insertion order. For the same `results` value the two servers therefore
produce the same document.

```json
{"jsonrpc":"2.0","id":2,"method":"tools/call",
 "params":{"name":"export_results","arguments":{"format":"json","results":{"ok":true}}}}
```

```json
{"tool":"export_results","format":"json","status":"ok",
 "content":"{\n  \"ok\": true\n}","timestamp":"…"}
```

## CSV

`format: "csv"` writes a `name,value` table, one row per top-level key. Objects and
arrays are JSON-encoded inside the cell.

```json
{"name":"export_results","arguments":{"format":"csv","results":{"dns":"ok","trace":2}}}
```

```csv
name,value
dns,ok
trace,2
```

Both servers build the CSV by hand, not with a CSV library: a cell containing a comma,
a double quote, LF or CR is wrapped in quotes and its `"` doubled. A string is written as
its own text — `ok`, not `"ok"` — and a value that is not a string is rendered the way
`JSON.stringify` renders it: a number with its shortest round-tripping digits and no `.0`
tail, a boolean as `true` or `false`, a nested object or array as compact JSON. The two
servers therefore produce the same document, cell for cell. Keys follow the same
JavaScript property order at the top level and inside a nested JSON cell. Both flatten
only the top level, so a nested structure arrives as JSON text in one cell.

A string cell that starts with `=`, `+`, `-`, `@`, a tab or a carriage return is prefixed
with an apostrophe, so a spreadsheet reads it as text instead of evaluating it as a
formula (CWE-1236). Keys are guarded the same way, because a caller's key becomes a cell
too. The payload is caller-supplied, so an export of
`{"note": "=HYPERLINK(…)"}` must not run when it is opened. Numbers are not prefixed — a
negative number stays a number — and a nested value arrives as JSON text, which cannot
start with a formula trigger.

## Constraints

- `results` must be a JSON object (arrays are rejected).
- `format` must be `json` or `csv`; any other value returns a `-32602` error.
- Nothing is written to disk. The formatted output is capped at 1 MiB (1,048,576
  UTF-8 bytes) in both servers; a larger export returns `-32602` with
  `export output exceeded 1 MiB limit`. Pretty JSON stops once its output passes the
  cap, before the full document is built; CSV builds the full document first and then
  checks its size.

## Planned (not implemented)

Earlier documentation described PDF reports, compression, encryption, scheduled
exports and a SwiftUI `ExportService`/`ExportOptions` API. None of that exists in
this repository — there is no PDF code path and no export service outside the
`export_results` tool.
