"""Local structured LLM review of event timelines; the model cannot access the database."""

from __future__ import annotations

import json
import logging
import subprocess
from collections.abc import Callable
from typing import Any

import httpx

from attendiq_common.api import EdgeApi, EdgeApiError

log = logging.getLogger("edge.ai_review")
ALLOWED_MODELS = {"qwen2.5:3b", "qwen2.5:3b-omb-32k", "qwen3.5:9b", "qwen3.5:9b-omb-64k"}
STATUS_VALUES = {"present", "late", "absent"}
MODEL_MIN_FREE_MB = {
    "qwen2.5:3b": 3500,
    "qwen2.5:3b-omb-32k": 4500,
    "qwen3.5:9b": 9500,
    "qwen3.5:9b-omb-64k": 10_500,
}
OUTPUT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "findings": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "student_id": {"type": "string"},
                    "proposed_status": {"type": "string", "enum": ["present", "late", "absent"]},
                    "confidence": {"type": "number", "minimum": 0, "maximum": 1},
                    "reason": {"type": "string"},
                    "evidence_event_ids": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["student_id", "proposed_status", "confidence", "reason", "evidence_event_ids"],
            },
        }
    },
    "required": ["findings"],
}


def has_gpu_headroom(utilization_pct: float, free_memory_mb: int, model: str) -> bool:
    return model in MODEL_MIN_FREE_MB and utilization_pct < 30 and free_memory_mb >= MODEL_MIN_FREE_MB[model]


def live_gpu_available(model: str) -> bool:
    """Only run model inference during class when the GPU and CPU both have headroom."""
    try:
        gpu = subprocess.run(
            ["nvidia-smi", "--query-gpu=utilization.gpu,memory.free", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=2, check=True,
        )
        usage_text, free_text = gpu.stdout.strip().splitlines()[0].split(",", maxsplit=1)
        import psutil

        gpu_ready = has_gpu_headroom(float(usage_text.strip()), int(free_text.strip()), model)
        return gpu_ready and psutil.cpu_percent(interval=0.1) < 65
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        return False


# Only what an attendance review needs: door entries/exits, room sightings, verification results. Heartbeats, people
# counts and once-a-minute body presence pings made the prompt so long that qwen3.5:9b timed out (2026-12-05).
REVIEW_EVENTS = ("GATE_ENTRY_RECOGNISED", "GATE_ENTRY_UNKNOWN", "GATE_PERSON_OUT", "ROOM_SEEN", "ROOM_UNKNOWN_FACE")
KEEP_PAYLOAD = ("student_id", "score", "margin", "via", "doubted", "result", "face_score", "liveness_ok", "qr_ok")


ROOM_SEEN_EVERY_S = 30.0  # the room camera reports every 5 s; the model needs far fewer sightings


def _epoch(at: object) -> float | None:
    from datetime import datetime

    try:
        return datetime.fromisoformat(str(at).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def compact_events(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    last_seen: dict[str, float] = {}
    for e in events:
        kind = str(e.get("type", ""))
        payload = e.get("payload") or {}
        if not (kind in REVIEW_EVENTS or kind.startswith("VERIFY_ATTEMPT_")):
            continue
        if kind == "ROOM_SEEN" and isinstance(payload, dict) and payload.get("via") == "body":
            continue
        if kind == "ROOM_SEEN" and isinstance(payload, dict) and payload.get("via") is None:
            sid, t = str(payload.get("student_id", "")), _epoch(e.get("at"))
            if t is not None:
                if t - last_seen.get(sid, -1e18) < ROOM_SEEN_EVERY_S:
                    continue
                last_seen[sid] = t
        keep = {k: payload[k] for k in KEEP_PAYLOAD if isinstance(payload, dict) and k in payload}
        out.append({"event_id": e.get("event_id"), "type": kind, "at": e.get("at"), **keep})
    return out


def _request_model(base_url: str, model: str, events: list[dict[str, Any]], attendance: list[dict[str, Any]]) -> dict[str, Any]:
    events = compact_events(events)
    body = {
        "model": model,
        "messages": [
            {"role": "system", "content": (
                "Audit this attendance session's structured event timeline. Do not infer facts absent from the data. "
                "Suggest only a status that conflicts with strong event evidence. Do not suggest changes for manual, "
                "appeal, excused, or left_early rows. Cite one or more exact event_id values. Return only the required JSON."
            )},
            {"role": "user", "content": json.dumps({"attendance": attendance, "events": events}, separators=(",", ":"))},
        ],
        "stream": False,
        "think": False,  # qwen3.5 is a thinking model: hidden reasoning is slow and not needed for a JSON audit
        "keep_alive": 0,  # unload right after: a 9B model left in memory starved the cameras (2026-12-05)
        "format": OUTPUT_SCHEMA,
        "options": {"temperature": 0, "seed": 17, "num_predict": 4096},
    }
    with httpx.Client(timeout=600) as client:
        response = client.post(base_url.rstrip("/") + "/api/chat", json=body)
        response.raise_for_status()
    raw = response.json()["message"]["content"]
    result = json.loads(raw)
    if not isinstance(result, dict) or not isinstance(result.get("findings"), list):
        raise ValueError("model returned an invalid findings object")
    return result


def validate_findings(job: dict[str, Any], raw: dict[str, Any]) -> list[dict[str, Any]]:
    roster = {str(row["student_id"]): row for row in job.get("attendance", []) if isinstance(row, dict)}
    events = {
        str(event["event_id"]): event for event in job.get("events", [])
        if isinstance(event, dict) and event.get("event_id")
    }
    valid: list[dict[str, Any]] = []
    seen_students: set[str] = set()
    for finding in raw["findings"]:
        if not isinstance(finding, dict):
            continue
        student_id = str(finding.get("student_id", ""))
        current = roster.get(student_id)
        proposed = finding.get("proposed_status")
        evidence = finding.get("evidence_event_ids")
        confidence = finding.get("confidence")
        reason = finding.get("reason")
        if (
            not current or student_id in seen_students or proposed not in STATUS_VALUES
            or not isinstance(confidence, (int, float))
        ):
            continue
        if current.get("method") in {"manual", "appeal"} or current.get("status") in {"excused", "left_early"}:
            continue
        if proposed == current.get("status") or not isinstance(reason, str) or not reason.strip() or len(reason) > 800:
            continue
        if (
            not isinstance(evidence, list)
            or not evidence
            or len(evidence) > 100
            or any(str(event_id) not in events for event_id in evidence)
        ):
            continue
        if not any(_event_student(events[str(event_id)]) == student_id for event_id in evidence):
            continue
        valid.append({
            "student_id": student_id,
            "current_status": current["status"],
            "proposed_status": proposed,
            "confidence": float(confidence),
            "reason": reason.strip(),
            "evidence_event_ids": [str(event_id) for event_id in evidence],
        })
        seen_students.add(student_id)
    return valid


def _event_student(event: dict[str, Any]) -> str | None:
    student_id = event.get("student_id")
    if isinstance(student_id, str):
        return student_id
    payload = event.get("payload")
    if isinstance(payload, dict) and isinstance(payload.get("student_id"), str):
        return payload["student_id"]
    return None


def run_worker(api: EdgeApi, stop: Any, base_url: str = "http://127.0.0.1:11434",
               busy: Callable[[], bool] | None = None) -> None:
    """Claim and process review jobs on a background thread, leaving camera loops independent.
    busy(): True while this laptop is running a class - no review then (the LLM would compete with the cameras)."""
    while not stop.is_set():
        if busy is not None and busy():
            stop.wait(15)
            continue
        job_id = ""
        try:
            job = api.claim_ai_review_job()
            if not job:
                stop.wait(15)
                continue
            job_id = str(job["id"])
            stage = str(job.get("stage", "final"))
            model = str(job.get("model", ""))
            if model not in ALLOWED_MODELS:
                api.defer_ai_review_job(job_id, f"Unsupported local model: {model}")
                stop.wait(30)
                continue
            if stage == "live" and not live_gpu_available(model):
                api.defer_ai_review_job(job_id, "Live review deferred because GPU/CPU headroom is low or unavailable")
                stop.wait(30)
                continue
            if stage == "final" and not live_gpu_available(model):
                # After the class, allow a bounded CPU fallback so a machine without an NVIDIA GPU still completes the audit.
                log.info("running final AI review without live GPU headroom")
            raw = _request_model(base_url, model, job.get("events", []), job.get("attendance", []))
            findings = validate_findings(job, raw)
            result = api.submit_ai_review(job_id, findings)
            log.info("review completed session=%s stage=%s model=%s findings=%s applied=%s",
                     job.get("session_id"), stage, model, result.get("stored"), result.get("applied"))
        except (EdgeApiError, httpx.HTTPError, KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
            log.warning("AI review deferred: %s", exc)
            if job_id:
                try:
                    api.defer_ai_review_job(job_id, str(exc))
                except EdgeApiError:
                    pass
            stop.wait(30)
