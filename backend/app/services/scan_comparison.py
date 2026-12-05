from collections import defaultdict

from app.analyzers.performance.performance_analyzer import PerformanceAnalyzer


def _identity(f):
    loc = f["location"]
    return (f["rule_id"], f.get("rule_version"), loc["file_path"], loc.get("symbol"),
            f.get("finding_type"), tuple(sorted((r["file_path"], r.get("symbol") or "")
                                                for r in f.get("related_locations", []))))


def compare_findings(previous, current, *, analyzed_paths, complete_categories):
    before = {f["fingerprint"]: f for f in previous}
    after = {f["fingerprint"]: f for f in current}
    pairs = [(before.pop(key), after.pop(key)) for key in sorted(before.keys() & after.keys())]
    groups_before, groups_after = defaultdict(list), defaultdict(list)
    for f in before.values():
        groups_before[_identity(f)].append(f)
    for f in after.values():
        groups_after[_identity(f)].append(f)
    ambiguous = set()
    for key in groups_before.keys() & groups_after.keys():
        old, new = groups_before[key], groups_after[key]
        if len(old) == len(new) == 1:
            pairs.append((before.pop(old[0]["fingerprint"]), after.pop(new[0]["fingerprint"])))
        else:
            ambiguous.update(f["fingerprint"] for f in old)
    resolved, unverified = [], []
    for key, f in sorted(before.items()):
        path, category = f["location"]["file_path"], f["category"]
        assessed = path in analyzed_paths and category in complete_categories and key not in ambiguous
        if category == "performance" and PerformanceAnalyzer.is_excluded(path):
            assessed = False
        (resolved if assessed else unverified).append(key)
    return {
        "new": sorted(after), "resolved": resolved, "unverified": unverified,
        "persistent": [{"previous": p["fingerprint"], "current": c["fingerprint"],
                        "line_changed": p["location"]["start_line"] != c["location"]["start_line"],
                        "previous_severity": p["severity"], "current_severity": c["severity"]}
                       for p, c in sorted(pairs, key=lambda pair: pair[1]["fingerprint"])],
    }
