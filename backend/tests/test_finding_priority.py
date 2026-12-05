from app.metrics.finding_priority import prioritize
from app.schemas.architecture import InternalDependencyEdge
from test_recommendation_context import finding


def test_order_is_deterministic_and_deduplicated():
    a = finding("a.py")
    b = finding("b.py")
    high = finding("c.py", severity="high")
    edge = InternalDependencyEdge(source_path="app.py", target_path="b.py")
    assert prioritize([a, b, high, a], edges=[edge, edge]) == [high, b, a]
    assert prioritize([b, a, high], efforts={b.fingerprint: "small"}) == [high, b, a]


def test_highest_confidence_then_security_then_evidence():
    a = finding("a.py", category="security")
    b = finding("b.py", confidence="low")
    c = finding("c.py")
    d = finding("d.py", evidence=[{"description": "Observed"}])
    assert prioritize([c, b, d, a]) == [a, d, c, b]
