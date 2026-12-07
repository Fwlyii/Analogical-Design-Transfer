from chartmeta.preservation_gate import decide_repair
import pytest


def valid_record(**overrides):
    record = {
        "status": "edited",
        "outside_identical": True,
        "changed_share": 0.12,
        "error_after": 1.2,
        "self_check": {"pass": True},
    }
    record.update(overrides)
    return record


def test_repair_waits_for_visual_gate():
    decision = decide_repair(valid_record(), geometry_pass=True, text_pass=True)
    assert decision.accepted is False
    assert decision.mode == "candidate_pending_review"
    assert decision.reasons == ("visual_review_pending",)


def test_repair_is_accepted_only_after_all_gates_pass():
    decision = decide_repair(valid_record(), visual_pass=True, geometry_pass=True, text_pass=True)
    assert decision.accepted is True
    assert decision.mode == "accepted_repair"


def test_failed_geometry_falls_back_even_if_visual_review_passes():
    decision = decide_repair(valid_record(), visual_pass=True, geometry_pass=False, text_pass=True)
    assert decision.accepted is False
    assert "geometry_review_failed" in decision.reasons


def test_large_change_is_never_accepted():
    decision = decide_repair(valid_record(changed_share=0.26), visual_pass=True, geometry_pass=True, text_pass=True)
    assert decision.accepted is False
    assert decision.mode == "fallback_original"


@pytest.mark.parametrize('share', [float('nan'), float('inf'), -0.1, True, '0.1', None])
def test_invalid_measurements_cannot_pass(share):
    decision = decide_repair(valid_record(changed_share=share), visual_pass=True, geometry_pass=True, text_pass=True)
    assert not decision.accepted


def test_abandoned_output_cannot_be_rescued_by_relaxing_average_error():
    decision = decide_repair(valid_record(status='abandoned', error_after=0.1),
                             visual_pass=True, geometry_pass=True, text_pass=True)
    assert not decision.accepted
    assert 'original_repair_not_eligible' in decision.reasons


def test_self_check_and_visual_pass_cannot_replace_independent_geometry_or_text():
    decision = decide_repair(valid_record(), visual_pass=True)
    assert not decision.accepted
    assert decision.reasons == ('geometry_review_pending', 'text_review_pending')

