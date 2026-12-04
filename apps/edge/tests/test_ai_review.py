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
