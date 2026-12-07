from edge.ai_review import has_gpu_headroom, validate_findings


def test_live_model_requires_gpu_utilization_and_model_memory_headroom() -> None:
    assert has_gpu_headroom(10, 4000, "qwen2.5:3b")
    assert not has_gpu_headroom(30, 9000, "qwen2.5:3b")
    assert not has_gpu_headroom(10, 7000, "qwen3.5:9b")
    assert not has_gpu_headroom(10, 12_000, "unknown:8b")


def _job() -> dict[str, object]:
    return {
        "attendance": [
            {"student_id": "student-1", "status": "absent", "method": None},
            {"student_id": "student-2", "status": "present", "method": "manual"},
            {"student_id": "student-3", "status": "excused", "method": "appeal"},
        ],
        "events": [
            {"event_id": "event-1", "student_id": "student-1"},
            {"event_id": "event-2", "student_id": "student-1"},
        ],
    }


def test_accepts_only_roster_and_cited_event_findings() -> None:
    raw = {"findings": [
        {"student_id": "student-1", "proposed_status": "present", "confidence": 0.99,
         "reason": "A later room event confirms presence.", "evidence_event_ids": ["event-1"]},
        {"student_id": "unknown", "proposed_status": "present", "confidence": 1,
         "reason": "Unknown student.", "evidence_event_ids": ["event-1"]},
        {"student_id": "student-1", "proposed_status": "present", "confidence": 1,
         "reason": "Uncited event.", "evidence_event_ids": ["missing"]},
    ]}
    valid = validate_findings(_job(), raw)  # type: ignore[arg-type]
    assert len(valid) == 1
    assert valid[0]["evidence_event_ids"] == ["event-1"]


def test_never_suggests_manual_appealed_excused_or_left_early_rows() -> None:
    job = _job()
    job["attendance"].append({"student_id": "student-4", "status": "left_early", "method": "recheck"})  # type: ignore[union-attr]
    raw = {"findings": [
        {"student_id": student, "proposed_status": "present", "confidence": 1,
         "reason": "A valid cited event.", "evidence_event_ids": ["event-1"]}
        for student in ("student-2", "student-3", "student-4")
    ]}
    assert validate_findings(job, raw) == []  # type: ignore[arg-type]


def test_rejects_invalid_status_and_missing_evidence() -> None:
    raw = {"findings": [
        {"student_id": "student-1", "proposed_status": "left_early", "confidence": 1,
         "reason": "Invalid status.", "evidence_event_ids": ["event-1"]},
        {"student_id": "student-1", "proposed_status": "present", "confidence": 1,
         "reason": "No supporting event.", "evidence_event_ids": []},
    ]}
    assert validate_findings(_job(), raw) == []  # type: ignore[arg-type]


def test_compact_events_keeps_only_review_evidence() -> None:
    from edge.ai_review import compact_events

    events = [
        {"event_id": "a", "type": "EDGE_HEARTBEAT", "at": "t", "payload": {"cpu": 1}},
        {"event_id": "b", "type": "OCCUPANCY_UPDATED", "at": "t", "payload": {"raw": 3}},
        {"event_id": "c", "type": "ROOM_SEEN", "at": "t", "payload": {"student_id": "s", "via": "body"}},
        {"event_id": "d", "type": "ROOM_SEEN", "at": "t", "payload": {"student_id": "s"}},
        {"event_id": "e", "type": "GATE_PERSON_OUT", "at": "t", "payload": {"face_votes": {"x": 9}, "doubted": "x"}},
        {"event_id": "f", "type": "VERIFY_ATTEMPT_PASS", "at": "t", "payload": {"result": "pass", "gps_ok": True}},
    ]
    out = compact_events(events)
    assert [e["event_id"] for e in out] == ["d", "e", "f"]
    assert out[1] == {"event_id": "e", "type": "GATE_PERSON_OUT", "at": "t", "doubted": "x"}


def test_room_sightings_every_5_s_are_thinned_for_the_model() -> None:
    from edge.ai_review import compact_events

    evs = [{"event_id": str(k), "type": "ROOM_SEEN", "at": f"2026-12-05T01:00:{k * 5:02d}Z",
            "payload": {"student_id": "s1"}} for k in range(12)]  # one minute, every 5 s
    assert [e["event_id"] for e in compact_events(evs)] == ["0", "6"]


def test_parse_findings_accepts_fenced_and_wrapped_json() -> None:
    import pytest

    from edge.ai_review import _parse_findings

    assert _parse_findings('{"findings": []}') == {"findings": []}
    assert _parse_findings('```json\n{"findings": [{"a": 1}]}\n```')["findings"] == [{"a": 1}]
    assert _parse_findings('Here it is: {"findings": []} done')["findings"] == []
    with pytest.raises(ValueError):
        _parse_findings("no json here")
    with pytest.raises(ValueError):
        _parse_findings('{"other": 1}')


def test_opencode_text_joins_text_parts_and_raises_on_error() -> None:
    import json

    import pytest

    from edge.ai_review import opencode_text

    lines = [
        {"type": "step_start", "part": {"type": "step-start"}},
        {"type": "text", "part": {"type": "text", "text": '{"findings":'}},
        {"type": "text", "part": {"type": "text", "text": "[]}"}},
        {"type": "step_finish", "part": {"type": "step-finish"}},
    ]
    assert opencode_text("\n".join(json.dumps(x) for x in lines) + "\nnot json") == '{"findings":[]}'
    with pytest.raises(ValueError):
        opencode_text(json.dumps({"type": "error", "error": {"message": "rate limited"}}))


def test_context_tokens_grows_with_the_prompt_and_is_capped() -> None:
    from edge.ai_review import context_tokens

    assert context_tokens("x" * 100) == 8192
    assert context_tokens("x" * 20_000) == 16_384
    assert context_tokens("x" * 500_000) == 32_768


def test_drops_confidence_outside_zero_to_one() -> None:
    raw = {"findings": [{"student_id": "student-1", "proposed_status": "present", "confidence": 100,
                         "reason": "Percent, not a probability.", "evidence_event_ids": ["event-1"]}]}
    assert validate_findings(_job(), raw) == []  # type: ignore[arg-type]


def test_presence_summary_uses_face_and_body_sightings() -> None:
    from edge.ai_review import presence_summary

    events = [
        {"type": "ROOM_SEEN", "at": "2026-12-05T14:50:00Z", "payload": {"student_id": "s1"}},
        {"type": "ROOM_SEEN", "at": "2026-12-05T14:55:00Z", "payload": {"student_id": "s1", "via": "body"}},
        {"type": "GATE_PERSON_OUT", "at": "2026-12-05T14:58:00Z", "payload": {"via": "body"}},
    ]
    assert presence_summary(events) == [
        {"student_id": "s1", "first_seen": "2026-12-05T14:50:00Z", "last_seen": "2026-12-05T14:55:00Z", "sightings": 2},
    ]


def test_stale_worker_pid_file_does_not_count(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    import os

    from edge import ai_review

    lock = tmp_path / "ai_review_worker.pid"
    monkeypatch.setattr(ai_review, "LOCK", lock)
    assert not ai_review.standalone_worker_running()
    lock.write_text(str(os.getpid()), encoding="utf-8")  # a live process that is not the worker (pytest)
    assert not ai_review.standalone_worker_running()
