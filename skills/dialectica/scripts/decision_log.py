#!/usr/bin/env python3
"""Dialectica session state machine and validation CLI.

Zero-dependency Python 3.10+ implementation enforcing the pre-verdict
dialectical stages (FRAME, INTERROGATE, STEELMAN, RISK_SCAN).
"""

from __future__ import annotations

import argparse
import errno
import json
import os
import re
import secrets
import stat
import sys
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REQUIRED_STAGES: tuple[str, ...] = ("FRAME", "INTERROGATE", "STEELMAN", "RISK_SCAN")
RISK_DOMAINS: tuple[str, ...] = ("architecture", "security", "deployment", "cost", "lock_in")
MAX_JSON_BYTES: int = 1_048_576

_TURKISH_CHAR_MAP = str.maketrans(
    {
        "ğ": "g",
        "Ğ": "g",
        "ü": "u",
        "Ü": "u",
        "ş": "s",
        "Ş": "s",
        "ı": "i",
        "İ": "i",
        "ö": "o",
        "Ö": "o",
        "ç": "c",
        "Ç": "c",
    }
)
_ADR_FILENAME_RE = re.compile(r"^(\d+)-.*\.md$")
_COLLAPSE_BREAKS_RE = re.compile(r"[\r\n\t]+")
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f\u0080-\u009f\u2028\u2029\u202a-\u202e\u2066-\u2069]")
_PROSE_CONTROL_CHARS_RE = re.compile(
    r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u0080-\u009f\u2028\u2029\u202a-\u202e\u2066-\u2069]"
)
_DOMAIN_LABELS: dict[str, str] = {
    "architecture": "Architecture",
    "security": "Security",
    "deployment": "Deployment",
    "cost": "Cost",
    "lock_in": "Lock-in",
}


MAX_SLUG_LENGTH = 80


def slugify(text: str) -> str:
    """Normalize text (including Turkish characters) into a safe, length-bounded ASCII slug."""
    if not isinstance(text, str):
        raise ValueError("Topic must be a string")
    normalized = text.translate(_TURKISH_CHAR_MAP)
    normalized = unicodedata.normalize("NFKD", normalized)
    ascii_only = "".join(ch for ch in normalized if unicodedata.category(ch) != "Mn")
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_only.lower()).strip("-")
    slug = slug[:MAX_SLUG_LENGTH].rstrip("-")
    return slug or "decision"


def next_adr_number(out_dir: Path) -> int:
    """Return the next sequential ADR number by scanning NNN-*.md in out_dir."""
    if not out_dir.exists() or not out_dir.is_dir():
        return 1
    highest = 0
    for entry in out_dir.iterdir():
        if entry.is_symlink() or not entry.is_file():
            continue
        match = _ADR_FILENAME_RE.match(entry.name)
        if match:
            highest = max(highest, int(match.group(1)))
    return highest + 1


def _is_non_empty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(_CONTROL_CHARS_RE.sub("", value).strip())


def _is_strict_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _validate_str_list(value: Any, field: str, errors: list[str], *, allow_empty: bool = False) -> None:
    if not isinstance(value, list):
        errors.append(f"{field} must be a list of non-empty strings")
        return
    if not allow_empty and not value:
        errors.append(f"{field} must be a non-empty list")
        return
    for idx, item in enumerate(value):
        if not _is_non_empty_str(item):
            errors.append(f"{field}[{idx}] must be a non-empty string")


def _is_macos_root_symlink(path: Path) -> bool:
    return path.parent == Path("/") and path.resolve() == Path(f"/private{path}")


def _matches_lexical_modulo_macos_root(abs_path: Path, resolved_path: Path) -> bool:
    if resolved_path == abs_path:
        return True
    parts = abs_path.parts
    if len(parts) >= 2 and parts[0] == "/":
        root_entry = Path("/") / parts[1]
        if _is_macos_root_symlink(root_entry):
            return resolved_path == Path(f"/private{abs_path}")
    return False


def _assert_safe_path(raw_path: Path, *, expect_dir: bool) -> None:
    raw_path = Path(raw_path)
    if ".." in raw_path.parts:
        raise ValueError(f"Refusing path containing parent traversal '..': {raw_path}")

    cur = Path(raw_path.anchor) if raw_path.is_absolute() else Path.cwd()
    for ancestor in (cur, *cur.parents):
        if ancestor == Path("/"):
            continue
        if ancestor.is_symlink() and not _is_macos_root_symlink(ancestor):
            raise ValueError(f"Refusing to access symlink ancestor directory: {ancestor}")

    start_idx = 1 if raw_path.is_absolute() else 0
    for part in raw_path.parts[start_idx:]:
        if part in ("", "."):
            continue
        cur = cur / part
        if cur.is_symlink() and not _is_macos_root_symlink(cur):
            raise ValueError(f"Refusing to access symlink path: {cur}")

    abs_path = Path(os.path.abspath(raw_path))
    resolved_path = abs_path.resolve()
    if not _matches_lexical_modulo_macos_root(abs_path, resolved_path):
        raise ValueError(f"Refusing path whose resolved target differs from lexical path: {raw_path}")

    if abs_path.exists():
        if expect_dir and not abs_path.is_dir():
            raise ValueError(f"Output directory path is not a directory: {raw_path}")
        if not expect_dir and abs_path.is_dir():
            raise ValueError(f"Target path is a directory, expected a file: {raw_path}")


def _assert_safe_dir(dir_path: Path) -> None:
    _assert_safe_path(dir_path, expect_dir=True)


def _assert_safe_target(target_path: Path) -> None:
    _assert_safe_path(target_path, expect_dir=False)


def _write_text_no_symlink(
    target_path: Path,
    content: str,
    *,
    mode: int = 0o644,
    base_dir: Path | None = None,
) -> None:
    """Atomically write text to target_path while rejecting symlinks and path escapes."""
    if base_dir is not None:
        _assert_safe_dir(base_dir)
    _assert_safe_target(target_path)
    target_path.parent.mkdir(parents=True, exist_ok=True)
    _assert_safe_target(target_path)

    if base_dir is not None:
        _assert_safe_dir(base_dir)
        resolved_dir = base_dir.resolve()
        resolved_target = target_path.resolve()
        if resolved_target == resolved_dir or not resolved_target.is_relative_to(resolved_dir):
            raise ValueError(f"Output path escapes output directory: {target_path}")

    tmp_path = target_path.parent / f".{target_path.name}.{os.getpid()}.{secrets.token_hex(6)}.tmp"
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(tmp_path, flags, mode)
    except OSError as exc:
        if exc.errno == errno.ELOOP:
            raise ValueError(f"Refusing to write through symlink: {tmp_path}") from exc
        raise

    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(content)
            handle.flush()
        _assert_safe_target(target_path)
        if base_dir is not None:
            _assert_safe_dir(base_dir)
        os.replace(tmp_path, target_path)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise


def _write_json_no_symlink(session_path: Path, payload: dict[str, Any]) -> None:
    serialized = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    _write_text_no_symlink(session_path, serialized, mode=0o600)


def _read_json_no_symlink(json_path: Path) -> dict[str, Any]:
    _assert_safe_target(json_path)
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        fd = os.open(json_path, flags)
    except OSError as exc:
        if exc.errno == errno.ELOOP:
            raise ValueError(f"Refusing to read from symlink target: {json_path}") from exc
        raise
    with os.fdopen(fd, "r", encoding="utf-8") as handle:
        st = os.fstat(handle.fileno())
        if not stat.S_ISREG(st.st_mode):
            raise ValueError(f"Refusing to read non-regular file: {json_path}")
        if st.st_size > MAX_JSON_BYTES:
            raise ValueError(f"JSON file exceeds {MAX_JSON_BYTES} byte limit: {json_path}")
        data = json.load(handle)
    if not isinstance(data, dict):
        raise ValueError("JSON root must be an object")
    return data


def _normalize_and_validate_options(options: list[str]) -> list[str]:
    if not isinstance(options, list):
        raise ValueError("Options must be provided as a list of strings")
    cleaned: list[str] = []
    seen: set[str] = set()
    for raw in options:
        if not _is_non_empty_str(raw):
            raise ValueError("Options must not be blank")
        opt = raw.strip()
        key = opt.casefold()
        if key in seen:
            raise ValueError(f"Duplicate option is not allowed: {opt}")
        seen.add(key)
        cleaned.append(opt)
    if len(cleaned) < 2:
        raise ValueError("At least 2 distinct options are required to prevent single-option rubber-stamping")
    return cleaned


def _validate_frame(data: Any, _options: list[str], errors: list[str]) -> None:
    if not isinstance(data, dict):
        errors.append("FRAME must be an object")
        return
    _validate_str_list(data.get("constraints"), "FRAME.constraints", errors)
    if not _is_non_empty_str(data.get("initial_leaning")):
        errors.append("FRAME.initial_leaning must be a non-empty string")
    if not _is_non_empty_str(data.get("success_criteria")):
        errors.append("FRAME.success_criteria must be a non-empty string")


def _validate_interrogate(data: Any, _options: list[str], errors: list[str]) -> None:
    if not isinstance(data, dict):
        errors.append("INTERROGATE must be an object")
        return
    qa = data.get("qa")
    if not isinstance(qa, list) or not qa:
        errors.append("INTERROGATE.qa must be a non-empty list")
    else:
        for idx, item in enumerate(qa):
            if not isinstance(item, dict):
                errors.append(f"INTERROGATE.qa[{idx}] must be an object")
                continue
            if not _is_non_empty_str(item.get("question")):
                errors.append(f"INTERROGATE.qa[{idx}].question must be a non-empty string")
            if not _is_non_empty_str(item.get("answer")):
                errors.append(f"INTERROGATE.qa[{idx}].answer must be a non-empty string")
    _validate_str_list(
        data.get("detected_fallacies"),
        "INTERROGATE.detected_fallacies",
        errors,
        allow_empty=True,
    )


def _validate_steelman(data: Any, _options: list[str], errors: list[str]) -> None:
    if not isinstance(data, dict):
        errors.append("STEELMAN must be an object")
        return
    if not _is_non_empty_str(data.get("counter_case")):
        errors.append("STEELMAN.counter_case must be a non-empty string")
    if not _is_non_empty_str(data.get("pre_mortem_6m")):
        errors.append("STEELMAN.pre_mortem_6m must be a non-empty string")


def _validate_risk_scan(data: Any, options: list[str], errors: list[str]) -> None:
    if not isinstance(data, dict):
        errors.append("RISK_SCAN must be an object")
        return

    scores = data.get("scores")
    if not isinstance(scores, dict):
        errors.append("RISK_SCAN.scores must be an object")
    else:
        for opt in options:
            if opt not in scores:
                errors.append(f"RISK_SCAN.scores missing option: {opt}")
                continue
            domain_map = scores[opt]
            if not isinstance(domain_map, dict):
                errors.append(f"RISK_SCAN.scores[{opt!r}] must be an object")
                continue
            for domain in RISK_DOMAINS:
                if domain not in domain_map:
                    errors.append(f"RISK_SCAN.scores[{opt!r}] missing domain: {domain}")
                    continue
                entry = domain_map[domain]
                if not isinstance(entry, dict):
                    errors.append(f"RISK_SCAN.scores[{opt!r}][{domain!r}] must be an object")
                    continue
                score = entry.get("score")
                if not _is_strict_int(score) or not (1 <= score <= 5):
                    errors.append(
                        f"RISK_SCAN.scores[{opt!r}][{domain!r}].score must be an integer between 1 and 5"
                    )
                if not _is_non_empty_str(entry.get("note")):
                    errors.append(
                        f"RISK_SCAN.scores[{opt!r}][{domain!r}].note must be a non-empty string"
                    )
            for extra_domain in domain_map:
                if extra_domain not in RISK_DOMAINS:
                    errors.append(f"RISK_SCAN.scores[{opt!r}] has unknown domain: {extra_domain}")
        for extra_opt in scores:
            if extra_opt not in options:
                errors.append(f"RISK_SCAN.scores has unknown option: {extra_opt}")

    pros_cons = data.get("pros_cons")
    if not isinstance(pros_cons, dict):
        errors.append("RISK_SCAN.pros_cons must be an object")
    else:
        for opt in options:
            if opt not in pros_cons:
                errors.append(f"RISK_SCAN.pros_cons missing option: {opt}")
                continue
            pc = pros_cons[opt]
            if not isinstance(pc, dict):
                errors.append(f"RISK_SCAN.pros_cons[{opt!r}] must be an object")
                continue
            _validate_str_list(pc.get("pros"), f"RISK_SCAN.pros_cons[{opt!r}].pros", errors)
            _validate_str_list(pc.get("cons"), f"RISK_SCAN.pros_cons[{opt!r}].cons", errors)
        for extra_opt in pros_cons:
            if extra_opt not in options:
                errors.append(f"RISK_SCAN.pros_cons has unknown option: {extra_opt}")


_STAGE_VALIDATORS = {
    "FRAME": _validate_frame,
    "INTERROGATE": _validate_interrogate,
    "STEELMAN": _validate_steelman,
    "RISK_SCAN": _validate_risk_scan,
}


def init_session(topic: str, options: list[str], session_path: Path) -> dict[str, Any]:
    """Initialize and persist a new Dialectica decision session."""
    if not _is_non_empty_str(topic):
        raise ValueError("Topic must be a non-empty string")
    cleaned_topic = topic.strip()
    cleaned_options = _normalize_and_validate_options(options)

    session: dict[str, Any] = {
        "version": 1,
        "topic": cleaned_topic,
        "slug": slugify(cleaned_topic),
        "options": cleaned_options,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "stages": {},
    }
    _write_json_no_symlink(session_path, session)
    return session


def record_stage(session_path: Path, stage: str, data: dict[str, Any]) -> dict[str, Any]:
    """Validate and record a pre-verdict stage onto an existing session."""
    if stage not in _STAGE_VALIDATORS:
        raise ValueError(f"Unknown stage {stage!r}; expected one of {REQUIRED_STAGES}")
    if not isinstance(data, dict):
        raise ValueError(f"Stage {stage} data must be a JSON object")

    session = _read_json_no_symlink(session_path)
    try:
        options = _normalize_and_validate_options(session.get("options"))  # type: ignore[arg-type]
    except ValueError as exc:
        raise ValueError(f"Session has invalid options: {exc}") from exc

    stages = session.get("stages")
    if not isinstance(stages, dict):
        raise ValueError("Session stages field must be an object")

    stage_errors: list[str] = []
    _STAGE_VALIDATORS[stage](data, options, stage_errors)
    if stage_errors:
        raise ValueError("; ".join(stage_errors))

    stages[stage] = data
    _write_json_no_symlink(session_path, session)
    return session


def validate_session(session: dict[str, Any]) -> tuple[bool, list[str], list[str]]:
    """Validate that a session contains all required stages with valid schemas."""
    if not isinstance(session, dict):
        return False, list(REQUIRED_STAGES), ["Session must be an object"]

    errors: list[str] = []
    missing_stages: list[str] = []

    if not _is_non_empty_str(session.get("topic")):
        errors.append("Session topic must be a non-empty string")

    options: list[str] = []
    try:
        options = _normalize_and_validate_options(session.get("options"))  # type: ignore[arg-type]
    except ValueError as exc:
        errors.append(str(exc))

    stages = session.get("stages")
    if not isinstance(stages, dict):
        errors.append("Session stages must be an object")
        return False, list(REQUIRED_STAGES), errors

    for stage in REQUIRED_STAGES:
        if stage not in stages:
            missing_stages.append(stage)
        else:
            _STAGE_VALIDATORS[stage](stages[stage], options, errors)

    valid = not missing_stages and not errors
    return valid, missing_stages, errors


def _sanitize_inline(text: str) -> str:
    if not isinstance(text, str):
        raise ValueError("Text value must be a string")
    collapsed = _COLLAPSE_BREAKS_RE.sub(" ", text)
    return _CONTROL_CHARS_RE.sub("", collapsed).strip()


def _sanitize_prose(text: str) -> str:
    if not isinstance(text, str):
        raise ValueError("Text value must be a string")
    normalized = text.replace("\r\n", "\n").replace("\r", "\n").replace("\t", " ")
    return _PROSE_CONTROL_CHARS_RE.sub("", normalized).strip()


def sanitize_md_cell(text: str) -> str:
    """Strip control and BiDi chars, collapse newlines/tabs to spaces, and escape backslashes and pipes."""
    return _sanitize_inline(text).replace("\\", "\\\\").replace("|", "\\|")


def _validate_verdict(verdict: Any, options: list[str]) -> dict[str, str]:
    if not isinstance(verdict, dict):
        raise ValueError("Verdict must be an object")

    raw_chosen = verdict.get("chosen")
    if not _is_non_empty_str(raw_chosen):
        raise ValueError("Verdict chosen option must be a non-empty string")
    chosen = raw_chosen.strip()
    if chosen not in options and chosen != "Defer":
        allowed = ", ".join([*options, "Defer"])
        raise ValueError(f"Chosen option {chosen!r} must match one of: {allowed}")

    raw_rationale = verdict.get("rationale")
    if not _is_non_empty_str(raw_rationale):
        raise ValueError("Verdict rationale must be a non-empty string")

    raw_revisit = verdict.get("revisit")
    if not _is_non_empty_str(raw_revisit):
        raise ValueError("Verdict revisit trigger must be a non-empty string")

    return {
        "chosen": chosen,
        "rationale": _sanitize_prose(raw_rationale),
        "revisit": _sanitize_prose(raw_revisit),
    }


def _assert_valid_session(session: dict[str, Any]) -> None:
    valid, missing, errors = validate_session(session)
    if not valid:
        details: list[str] = []
        if missing:
            details.append(f"missing stages: {', '.join(missing)}")
        if errors:
            details.extend(errors)
        raise ValueError(f"Session is incomplete or invalid ({'; '.join(details)})")


def render_markdown(session: dict[str, Any], adr_number: int, verdict: dict[str, Any]) -> str:
    """Render a validated Dialectica session and verdict into pure ADR Markdown."""
    if not _is_strict_int(adr_number) or adr_number < 1:
        raise ValueError("ADR number must be a positive integer")

    _assert_valid_session(session)

    options = _normalize_and_validate_options(session.get("options"))  # type: ignore[arg-type]
    clean_verdict = _validate_verdict(verdict, options)
    stages = session["stages"]
    frame = stages["FRAME"]
    interrogate = stages["INTERROGATE"]
    steelman = stages["STEELMAN"]
    risk_scan = stages["RISK_SCAN"]

    date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    status = "Deferred" if clean_verdict["chosen"] == "Defer" else "Accepted"
    topic = _sanitize_inline(session["topic"])

    lines: list[str] = [
        f"# ADR-{adr_number:03d}: {topic}",
        "",
        f"- **Date:** {date_str}",
        f"- **Status:** {status}",
        f"- **Chosen Option:** {_sanitize_inline(clean_verdict['chosen'])}",
        f"- **Options Considered:** {', '.join(_sanitize_inline(opt) for opt in options)}",
        f"- **Initial Leaning:** {_sanitize_inline(frame['initial_leaning'])}",
        "",
        "## Decision Summary",
        "",
        clean_verdict["rationale"],
        "",
        f"**Success Criteria:** {_sanitize_inline(frame['success_criteria'])}",
        "",
        "## Constraints",
        "",
    ]
    for constraint in frame["constraints"]:
        lines.append(f"- {_sanitize_inline(constraint)}")

    lines.extend(
        [
            "",
            "## Pros & Cons",
            "",
            "| Option | Pros | Cons |",
            "| --- | --- | --- |",
        ]
    )
    for opt in options:
        pc = risk_scan["pros_cons"][opt]
        pros_text = "; ".join(sanitize_md_cell(item) for item in pc["pros"])
        cons_text = "; ".join(sanitize_md_cell(item) for item in pc["cons"])
        lines.append(f"| {sanitize_md_cell(opt)} | {pros_text} | {cons_text} |")

    lines.extend(
        [
            "",
            "## Steelman & 6-Month Pre-Mortem",
            "",
            "### Counter-Case (Steelman)",
            "",
            _sanitize_prose(steelman["counter_case"]),
            "",
            "### 6-Month Pre-Mortem",
            "",
            _sanitize_prose(steelman["pre_mortem_6m"]),
            "",
            "## 5-Dimension Risk Matrix",
            "",
            "| Dimension | " + " | ".join(f"{sanitize_md_cell(opt)} (Score & Note)" for opt in options) + " |",
            "| --- | " + " | ".join("---" for _ in options) + " |",
        ]
    )
    for domain in RISK_DOMAINS:
        label = _DOMAIN_LABELS.get(domain, domain)
        cells: list[str] = []
        for opt in options:
            entry = risk_scan["scores"][opt][domain]
            cells.append(f"**{entry['score']}/5** — {sanitize_md_cell(entry['note'])}")
        lines.append(f"| {sanitize_md_cell(label)} | " + " | ".join(cells) + " |")

    lines.extend(["", "## Detected Fallacies", ""])
    fallacies = interrogate["detected_fallacies"]
    if fallacies:
        for fallacy in fallacies:
            lines.append(f"- {_sanitize_inline(fallacy)}")
    else:
        lines.append("- None detected.")

    lines.extend(["", "## Interrogation Log", ""])
    for idx, item in enumerate(interrogate["qa"], start=1):
        lines.append(f"{idx}. **Q:** {_sanitize_inline(item['question'])}")
        lines.append(f"   **A:** {_sanitize_inline(item['answer'])}")

    lines.extend(
        [
            "",
            "## Reversal Triggers",
            "",
            clean_verdict["revisit"],
            "",
        ]
    )
    return "\n".join(lines)


def render_session(session_path: Path, out_dir: Path, verdict: dict[str, Any]) -> tuple[Path, int]:
    """Validate a session, render ADR Markdown, and atomically write NNN-<slug>.md."""
    session = _read_json_no_symlink(session_path)
    _assert_valid_session(session)
    options = _normalize_and_validate_options(session.get("options"))  # type: ignore[arg-type]
    _validate_verdict(verdict, options)
    _assert_safe_dir(out_dir)

    adr_number = next_adr_number(out_dir)
    slug = slugify(session["topic"])
    output_path = out_dir / f"{adr_number:03d}-{slug}.md"
    markdown = render_markdown(session, adr_number, verdict)
    _write_text_no_symlink(output_path, markdown, mode=0o644, base_dir=out_dir)
    return output_path, adr_number


def _parse_non_blank_path(raw: str) -> Path:
    if not raw or not raw.strip():
        raise argparse.ArgumentTypeError("Path argument must not be blank")
    return Path(raw)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="decision_log.py",
        description="Dialectica anti-sycophancy architectural decision state machine.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    init_parser = subparsers.add_parser("init", help="Initialize a new decision session.")
    init_parser.add_argument("--topic", required=True, help="Decision topic.")
    init_parser.add_argument(
        "--options",
        required=True,
        nargs="+",
        help="At least two distinct candidate options.",
    )
    init_parser.add_argument(
        "--out-dir",
        type=_parse_non_blank_path,
        default=Path("."),
        help="Output directory for default session file (default: current directory).",
    )
    init_parser.add_argument(
        "--session",
        type=_parse_non_blank_path,
        default=None,
        help="Session JSON file path (default: <out-dir>/.dialectica-<slug>.json).",
    )

    record_parser = subparsers.add_parser("record", help="Record a dialectical stage.")
    record_parser.add_argument("--session", required=True, type=_parse_non_blank_path, help="Session JSON file path.")
    record_parser.add_argument(
        "--stage",
        required=True,
        choices=REQUIRED_STAGES,
        help="Stage name to record.",
    )
    data_group = record_parser.add_mutually_exclusive_group(required=True)
    data_group.add_argument(
        "--json",
        "--data",
        dest="json_data",
        help="JSON object payload for the stage.",
    )
    data_group.add_argument(
        "--json-file",
        "--data-file",
        dest="json_file",
        type=_parse_non_blank_path,
        help="Path to JSON file containing stage payload.",
    )

    validate_parser = subparsers.add_parser("validate", help="Validate session completeness and schemas.")
    validate_parser.add_argument("--session", required=True, type=_parse_non_blank_path, help="Session JSON file path.")

    render_parser = subparsers.add_parser(
        "render",
        help="Validate session and render numbered ADR Markdown.",
    )
    render_parser.add_argument("--session", required=True, type=_parse_non_blank_path, help="Session JSON file path.")
    render_parser.add_argument(
        "--out-dir",
        type=_parse_non_blank_path,
        default=Path("docs/decisions"),
        help="Output directory for numbered ADR Markdown (default: docs/decisions).",
    )
    render_parser.add_argument(
        "--chosen",
        required=True,
        help="Chosen option (must match a session option or 'Defer').",
    )
    render_parser.add_argument("--rationale", required=True, help="Decision rationale summary.")
    render_parser.add_argument(
        "--revisit",
        required=True,
        help="Reversal triggers / when to revisit this decision.",
    )

    return parser


def _load_stage_payload(args: argparse.Namespace) -> dict[str, Any]:
    if args.json_data is not None:
        if len(args.json_data.encode("utf-8")) > MAX_JSON_BYTES:
            raise ValueError(f"JSON payload exceeds {MAX_JSON_BYTES} byte limit")
        payload = json.loads(args.json_data)
        if not isinstance(payload, dict):
            raise ValueError("Stage payload must be a JSON object")
        return payload
    return _read_json_no_symlink(args.json_file)


def main(argv: list[str] | None = None) -> int:
    """CLI entry point returning 0 on success or 2 on validation/usage error."""
    parser = _build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        if isinstance(exc.code, int):
            return exc.code
        return 2

    try:
        if args.command == "init":
            session_path = (
                args.session
                if args.session is not None
                else args.out_dir / f".dialectica-{slugify(args.topic)}.json"
            )
            session = init_session(args.topic, args.options, session_path)
            print(json.dumps({"status": "initialized", "slug": session["slug"], "session": str(session_path)}))
            return 0

        if args.command == "record":
            payload = _load_stage_payload(args)
            record_stage(args.session, args.stage, payload)
            print(json.dumps({"status": "recorded", "stage": args.stage, "session": str(args.session)}))
            return 0

        if args.command == "validate":
            session = _read_json_no_symlink(args.session)
            valid, missing, errors = validate_session(session)
            result = {"valid": valid, "missing_stages": missing, "errors": errors}
            print(json.dumps(result))
            return 0 if valid else 2

        if args.command == "render":
            verdict = {
                "chosen": args.chosen,
                "rationale": args.rationale,
                "revisit": args.revisit,
            }
            output_path, adr_number = render_session(args.session, args.out_dir, verdict)
            print(json.dumps({"status": "rendered", "adr_number": adr_number, "path": str(output_path)}))
            return 0
    except (ValueError, OSError, json.JSONDecodeError, RecursionError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
