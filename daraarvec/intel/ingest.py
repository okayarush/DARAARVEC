"""Grievance CSV ingest for the read-only portal sidecar (PRD §7.1 schema).

Contract: every input row comes out with exactly one status, and no row is ever dropped silently.
  ok           valid as exported
  repaired     usable after a deterministic, logged repair (e.g. missing offset → +05:30 IST)
  duplicate    exact repeat of an earlier row (same token_id + same text); kept, not scored twice
  quarantined  cannot be scored (empty text, unparseable timestamp, token_id conflict); kept and exportable
"""
from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

COLUMNS = ("token_id", "timestamp", "asset_id", "ward_or_location", "raw_text", "declared_department")
REQUIRED = ("raw_text",)                    # without text there is nothing to embed
TOKEN_RE = re.compile(r"^[A-Z]{2}-\d{4}-\d{5}$")
IST = timezone(timedelta(hours=5, minutes=30))
MAX_TEXT_CHARS = 2000
_TS_FORMATS = ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%d %H:%M:%S%z", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S",
               "%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M", "%d/%m/%Y %H:%M", "%d-%m-%Y %H:%M", "%Y-%m-%d", "%d/%m/%Y")


class IngestError(ValueError):
    """The file as a whole cannot be read (not CSV, or the raw_text column is missing)."""


@dataclass
class Row:
    row_no: int                     # 1-based data row number in the uploaded file
    status: str
    record: dict                    # normalized GrievanceRecord (all 6 columns as str)
    issues: list[str] = field(default_factory=list)
    original: dict = field(default_factory=dict)

    @property
    def scorable(self) -> bool:
        return self.status in ("ok", "repaired")


@dataclass
class IngestResult:
    rows: list[Row]
    columns_found: list[str]
    columns_missing: list[str]
    extra_columns: list[str]
    encoding: str

    def counts(self) -> dict[str, int]:
        c = {"total": len(self.rows), "ok": 0, "repaired": 0, "duplicate": 0, "quarantined": 0}
        for r in self.rows:
            c[r.status] += 1
        return c

    def scorable(self) -> list[Row]:
        return [r for r in self.rows if r.scorable]


def _decode(data: bytes) -> tuple[str, str]:
    for enc in ("utf-8-sig", "utf-16"):
        try:
            text = data.decode(enc)
            if enc == "utf-16" and not data[:2] in (b"\xff\xfe", b"\xfe\xff"):
                continue
            return text, enc.replace("-sig", "")
        except UnicodeDecodeError:
            continue
    # Last resort: never fail the batch on a few bad bytes; replacement chars are reported per row.
    return data.decode("utf-8", errors="replace"), "utf-8 (with replacements)"


def parse_timestamp(raw: str) -> tuple[str | None, str | None]:
    """→ (ISO-8601 with offset, repair note) or (None, reason). Naive times are taken as IST."""
    s = (raw or "").strip()
    if not s:
        return None, "missing timestamp"
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            return dt.replace(tzinfo=IST).isoformat(), "timestamp had no UTC offset; assumed IST (+05:30)"
        return dt.isoformat(), None
    except ValueError:
        pass
    for fmt in _TS_FORMATS:
        try:
            dt = datetime.strptime(s, fmt)
        except ValueError:
            continue
        if dt.tzinfo is None:
            return dt.replace(tzinfo=IST).isoformat(), f"timestamp '{s}' parsed as {fmt}; assumed IST"
        return dt.isoformat(), f"timestamp '{s}' parsed as {fmt}"
    return None, f"unparseable timestamp '{s}'"


def ingest_csv(data: bytes) -> IngestResult:
    text, enc = _decode(data)
    if not text.strip():
        raise IngestError("file is empty")
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    reader = csv.DictReader(io.StringIO(text), dialect=dialect)
    if not reader.fieldnames:
        raise IngestError("no header row")
    header = {h: (h or "").strip().lower().replace(" ", "_") for h in reader.fieldnames}
    found = [c for c in COLUMNS if c in header.values()]
    missing = [c for c in COLUMNS if c not in found]
    extra = [h for h, n in header.items() if n not in COLUMNS and h]
    if any(c in missing for c in REQUIRED):
        raise IngestError(f"required column missing: raw_text (found: {', '.join(reader.fieldnames)})")

    rows: list[Row] = []
    seen: dict[str, tuple[int, str]] = {}          # token_id -> (row index, text)
    for n, raw in enumerate(reader, start=1):
        rec_in = {header[k]: (v if isinstance(v, str) else "" if v is None else ",".join(v))
                  for k, v in raw.items() if k is not None}
        if None in raw:                               # more cells than headers
            rec_in["_overflow"] = ",".join(raw[None])
        issues: list[str] = []
        status = "ok"
        rec = {c: (rec_in.get(c) or "").strip() for c in COLUMNS}
        if "_overflow" in rec_in:
            issues.append("row has more cells than the header; extra cells ignored")
            status = "repaired"

        # ---- text
        if not rec["raw_text"]:
            rows.append(Row(n, "quarantined", rec, ["empty raw_text — nothing to analyse"], rec_in))
            continue
        if "�" in rec["raw_text"]:
            issues.append("text contains undecodable bytes (shown as �)")
            status = "repaired"
        if len(rec["raw_text"]) > MAX_TEXT_CHARS:
            rec["raw_text"] = rec["raw_text"][:MAX_TEXT_CHARS]
            issues.append(f"text truncated to {MAX_TEXT_CHARS} characters for embedding")
            status = "repaired"

        # ---- timestamp
        ts, note = parse_timestamp(rec["timestamp"])
        if ts is None:
            rows.append(Row(n, "quarantined", rec, issues + [note], rec_in))
            continue
        if note:
            issues.append(note)
            status = "repaired"
        rec["timestamp"] = ts

        # ---- identifiers
        if not rec["token_id"]:
            rec["token_id"] = f"ROW-{n:05d}"
            issues.append(f"missing token_id; assigned {rec['token_id']}")
            status = "repaired"
        elif not TOKEN_RE.match(rec["token_id"]):
            issues.append("token_id does not match the portal pattern AA-YYYY-NNNNN (kept as given)")
        if not rec["asset_id"]:
            rec["asset_id"] = "UNASSIGNED"
            issues.append("missing asset_id; grouped under UNASSIGNED (no cross-asset clustering)")
            status = "repaired"
        for c in ("ward_or_location", "declared_department"):
            if not rec[c]:
                rec[c] = "—"

        # ---- duplicates
        prev = seen.get(rec["token_id"])
        if prev is not None:
            if prev[1] == rec["raw_text"]:
                rows.append(Row(n, "duplicate", rec, issues + [f"exact duplicate of row {prev[0]}"], rec_in))
            else:
                rows.append(Row(n, "quarantined", rec,
                                issues + [f"token_id conflict: row {prev[0]} has the same id with different text"],
                                rec_in))
            continue
        seen[rec["token_id"]] = (n, rec["raw_text"])
        rows.append(Row(n, status, rec, issues, rec_in))
    if not rows:
        raise IngestError("header found but no data rows")
    return IngestResult(rows, found, missing, extra, enc)
