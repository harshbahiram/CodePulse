"""Build bounded, redacted evidence for an individual scanner finding."""
import io
import json
import re
import token
import tokenize
from pathlib import PurePosixPath

from app.core.file_policy import SENSITIVE_EXTENSIONS, SENSITIVE_FILENAMES, MAX_FILE_SIZE
from app.scanners.security.secret_patterns import SECRET_PATTERNS
from app.schemas.finding import Finding, FindingType
from app.schemas.recommendation import validate_repo_path


MAX_CONTEXT_BYTES = 12000  # Conservative upper bound of one token per UTF-8 byte.
REDACTED = "[redacted]"
CREDENTIAL = re.compile(
    r"(?i)\b(?:bearer\s+\S+|(?:token|secret|api[_-]?key|password)\s*[:=]\s*[^\s,]+"
    r"|AIza[\w-]{35}|sk-[\w-]{16,})"
)


def clean(value, limit=350):
    value = str(value)
    if "PRIVATE KEY-----" in value:
        return REDACTED
    for pattern in SECRET_PATTERNS:
        value = pattern.pattern.sub(REDACTED, value)
    value = CREDENTIAL.sub(REDACTED, value)
    return " ".join(value.split())[:limit]


def permitted_path(value):
    try:
        validate_repo_path(value)
    except ValueError:
        return False
    path = PurePosixPath(value.lower())
    return (not any(p.startswith(".") or p in {"secrets", "credentials"} for p in path.parts)
            and path.name not in SENSITIVE_FILENAMES and path.suffix not in SENSITIVE_EXTENSIONS
            and not re.search(r"(?:^|[._-])(?:secrets?|credentials?|private[_-]?key)(?:[._-]|$)", path.name))


def snippets(source, lines):
    windows = {line: range(max(1, line - 2), line + 3) for line in lines}
    if not windows or not source or len(source.encode("utf8")) > MAX_FILE_SIZE:
        return {}
    wanted = {n for window in windows.values() for n in window}
    last = max(wanted)
    rows = {}
    invalid = set()
    try:
        for t in tokenize.generate_tokens(io.StringIO(source).readline):
            if t.start[0] > last:
                break
            if t.start[0] not in wanted:
                continue
            kind = token.tok_name[t.type]
            if kind in {"NAME", "OP"}:
                display = clean(t.string, 64)
            elif kind in {"STRING", "NUMBER", "FSTRING_MIDDLE"}:
                display = REDACTED
            elif kind == "ERRORTOKEN" and t.string.strip():
                invalid.add(t.start[0])
                continue
            else:
                continue
            row = rows.setdefault(t.start[0], [])
            if len(row) < 32:
                row.append(display)
    except (tokenize.TokenError, SyntaxError, UnicodeError):
        return {}
    text = {n: " ".join(tokens)[:240] for n, tokens in rows.items()}
    return {line: [{"line": n, "tokens": text[n]} for n in window if n in text]
            for line, window in windows.items() if invalid.isdisjoint(window)}


def snippet(source, line):
    return snippets(source, [line]).get(line, [])


def prepare_context(finding: Finding, *, source=None, frameworks=(), dependencies=()):
    path = finding.location.file_path
    allowed = permitted_path(path)
    secret = finding.finding_type == FindingType.HARDCODED_SECRET
    evidence = [{"description": clean(e.description), "metric": clean(e.metric_name or ""),
                 "observed": e.observed_value, "threshold": e.threshold_value}
                for e in finding.evidence[:5]] if not secret else []
    context = {
        "fingerprint": finding.fingerprint, "rule": finding.rule_id, "category": finding.category.value,
        "finding_type": finding.finding_type.value, "severity": finding.severity.value,
        "confidence": finding.confidence.value, "title": clean(finding.title),
        "description": clean(finding.description) if not secret else "Possible exposed credential",
        "file": clean(path, 512) if allowed else "[excluded]", "line": finding.location.start_line,
        "scanner_recommendation": clean(finding.recommendation), "evidence": evidence,
        "source_tokens": snippet(source, finding.location.start_line)
            if allowed and not secret and path.endswith((".py", ".pyi")) else [],
        "frameworks": [clean(item, 64) for item in frameworks[:5]],
        "dependencies": [clean(item, 80) for item in dependencies[:8]],
    }
    architecture = getattr(finding, "architecture", None)
    if architecture is not None:
        context["layers"] = [layer.value for layer in (architecture.source_layer, architecture.target_layer)
                             if layer is not None]
    # Prefer dropping optional evidence over clipping serialized JSON.
    for key in ("source_tokens", "dependencies", "frameworks", "evidence"):
        if len(json.dumps(context, ensure_ascii=False).encode()) <= MAX_CONTEXT_BYTES:
            break
        context[key] = []
    if len(json.dumps(context, ensure_ascii=False).encode()) > MAX_CONTEXT_BYTES:
        raise ValueError("Finding exceeds AI context budget")
    return context
