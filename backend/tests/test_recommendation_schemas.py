import pytest
from pydantic import ValidationError

from app.schemas.recommendation import FixRecommendation, SuggestedChange


def example():
    return dict(finding_fingerprint="a"*64, explanation="Review the finding", root_cause="Unknown",
                technical_impact="Potential delay", business_impact="Unknown", uncertainty="Static evidence",
                confidence="low", solution="Use asynchronous I/O", implementation_steps=["Review the call"],
                fix_priority="normal", estimated_effort="small", changes=[], alternatives=[],
                side_effects=[], verification_steps=["Run the service tests"])


def test_interpretation_is_separate_and_limited():
    model = FixRecommendation(**example())
    assert model.changes == []
    for change in [{"severity": "critical"}, {"implementation_steps": []},
                   {"finding_fingerprint": "bad"}, {"estimated_effort": "guaranteed"}]:
        with pytest.raises(ValidationError):
            FixRecommendation(**(example() | change))


@pytest.mark.parametrize("path", ["../x", "/tmp/x", "C:/x", "folder/../x", "x\\y", "a:b", "x\n"])
def test_only_repository_relative_paths(path):
    with pytest.raises(ValidationError):
        SuggestedChange(path=path, replacement_example="pass")


def test_example_is_unverified():
    assert SuggestedChange(path="app/job.py", replacement_example="pass").verification_status == "unverified"
