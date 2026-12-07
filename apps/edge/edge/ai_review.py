"""Structured LLM review of event timelines; the model cannot access the database.

Providers (Admin -> Settings): a local Ollama model, or any opencode model (`opencode run`). opencode's ollama/* models
stay on this laptop; its other models are cloud services (the admin chooses that explicitly).

Standalone worker that keeps reviewing after class:  python -m edge.ai_review   (scripts/run-ai-review.ps1)
"""

from __future__ import annotations

import json
import logging
import os
import re
import shutil
import subprocess
import tempfile
from collections.abc import Callable
from pathlib import Path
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
                    "reason": {"type": "string", "maxLength": 400},
                    "evidence_event_ids": {"type": "array", "items": {"type": "string"}, "maxItems": 8},
                },
                "required": ["student_id", "proposed_status", "confidence", "reason", "evidence_event_ids"],
            },
            # Caps keep a small model from repeating one sentence until num_predict runs out (2026-12-07).
            "maxItems": 40,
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


def presence_summary(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """First/last room sighting per student from ALL room sightings (face and body). compact_events thins these out,
    and without them the model cannot tell that a student stopped being seen after an anonymous exit (2026-12-07)."""
    seen: dict[str, dict[str, Any]] = {}
    for e in events:
        payload = e.get("payload") or {}
        if e.get("type") != "ROOM_SEEN" or not isinstance(payload, dict) or not payload.get("student_id"):
            continue
        row = seen.setdefault(str(payload["student_id"]), {"first_seen": e.get("at"), "sightings": 0})
        row["last_seen"] = e.get("at")
        row["sightings"] += 1
    return [{"student_id": k, **v} for k, v in seen.items()]


def review_input(events: list[dict[str, Any]], attendance: list[dict[str, Any]]) -> str:
    data = {"attendance": attendance, "room_presence": presence_summary(events), "events": compact_events(events)}
    return json.dumps(data, separators=(",", ":"))


SYSTEM_PROMPT = (
    "Audit this attendance session's structured event timeline. Do not infer facts absent from the data. "
    "Suggest only a status that conflicts with strong event evidence. Do not suggest changes for manual, "
    "appeal, excused, or left_early rows. Cite one or more exact event_id values. Return only the required JSON. "
    "Rules of this system: GATE_PERSON_OUT with via=body has no name (the camera saw a body leave). "
    "room_presence gives each student's first and last room sighting (face or body). The flag left_no_return means "
    "the rules saw an exit and the student was never seen in the room again: that is absent, not a conflict, unless "
    "an event or room_presence.last_seen shows the student in the room after the exit."
)
OPENCODE_MODEL_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*/[A-Za-z0-9][A-Za-z0-9._:/-]{0,120}$")
OPENCODE_TIMEOUT_S = 600


def _parse_findings(text: str) -> dict[str, Any]:
    """The findings object from model text: plain JSON, fenced JSON, or JSON with prose around it."""
    text = text.strip()
    fenced = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if fenced:
        text = fenced.group(1).strip()
    try:
        result = json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start < 0 or end <= start:
            raise ValueError("model reply has no JSON object") from None
        result = json.loads(text[start:end + 1])
    if not isinstance(result, dict) or not isinstance(result.get("findings"), list):
        raise ValueError("model returned an invalid findings object")
    return result


def find_opencode(configured: str = "") -> str | None:
    if configured:
        return configured if Path(configured).exists() or shutil.which(configured) else None
    found = shutil.which("opencode")
    if found:
        return found
    local = os.environ.get("LOCALAPPDATA")
    if local:
        app = Path(local) / "Programs" / "@opencode-aidesktop" / "resources" / "opencode-cli.exe"
        if app.exists():
            return str(app)
    return None


def opencode_text(stdout: str) -> str:
    """Join the text parts of `opencode run --format json` (one JSON object per line)."""
    parts: list[str] = []
    for line in stdout.splitlines():
        try:
            item = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(item, dict):
            continue
        if item.get("type") == "error":
            raise ValueError(f"opencode error: {str(item.get('error') or item)[:300]}")
        part = item.get("part")
        if item.get("type") == "text" and isinstance(part, dict) and isinstance(part.get("text"), str):
            parts.append(part["text"])
    return "".join(parts)


def _request_opencode(binary: str, model: str, events: list[dict[str, Any]],
                      attendance: list[dict[str, Any]]) -> dict[str, Any]:
    """One `opencode run` in an empty temp folder; the data goes in as an attached file (no command-line limit)."""
    if not OPENCODE_MODEL_RE.match(model):
        raise ValueError(f"invalid opencode model id: {model}")
    data = review_input(events, attendance)
    message = (
        SYSTEM_PROMPT + " The attached review_input.json holds the attendance rows, room_presence and the ordered events. "
        "Do not use any tools. Reply with only one JSON object matching this JSON schema, no prose: "
        + json.dumps(OUTPUT_SCHEMA, separators=(",", ":"))
    )
    with tempfile.TemporaryDirectory(prefix="attendiq-review-") as tmp:
        data_file = Path(tmp) / "review_input.json"  # absolute: opencode's background service has its own cwd
        data_file.write_text(data, encoding="utf-8")
        proc = subprocess.run(
            [binary, "run", "-m", model, "--format", "json", "--archived", "--title", "AttendIQ attendance review",
             "-f", str(data_file), message],
            cwd=tmp, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=OPENCODE_TIMEOUT_S, check=False,
        )
    text = opencode_text(proc.stdout)
    if not text:
        raise ValueError(f"opencode returned no text (exit {proc.returncode}): {proc.stderr.strip()[-300:]}")
    return _parse_findings(text)


def context_tokens(content: str) -> int:
    """Ollama's default context (a few thousand tokens) silently cuts a long class timeline and the reply comes back
    empty (2026-12-07). Size it to the prompt (UUID-heavy JSON is ~1 token per 2.5 chars) + room for the answer."""
    need = len(content) // 2 + len(SYSTEM_PROMPT) // 3 + 4096 + 512
    return min(32_768, max(8192, 1 << (need - 1).bit_length()))


def _request_model(base_url: str, model: str, events: list[dict[str, Any]], attendance: list[dict[str, Any]]) -> dict[str, Any]:
    content = review_input(events, attendance)
    body = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": content},
        ],
        "stream": False,
        "think": False,  # qwen3.5 is a thinking model: hidden reasoning is slow and not needed for a JSON audit
        "keep_alive": 0,  # unload right after: a 9B model left in memory starved the cameras (2026-12-05)
        "format": OUTPUT_SCHEMA,
        "options": {"temperature": 0, "seed": 17, "num_predict": 4096, "num_ctx": context_tokens(content)},
    }
    with httpx.Client(timeout=600) as client:
        response = client.post(base_url.rstrip("/") + "/api/chat", json=body)
        response.raise_for_status()
    return _parse_findings(response.json()["message"]["content"])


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
            or not isinstance(confidence, (int, float)) or not 0 <= confidence <= 1  # "100" is not a probability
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


LOCK = Path(__file__).resolve().parent.parent / "data" / "ai_review_worker.pid"


def standalone_worker_running() -> bool:
    import psutil

    try:

        proc = psutil.Process(int(LOCK.read_text(encoding="utf-8").strip()))
        return "edge.ai_review" in " ".join(proc.cmdline())  # Windows reuses PIDs: a stale file must not count
    except (OSError, ValueError, psutil.Error):
        return False


def run_worker(api: EdgeApi, stop: Any, base_url: str = "http://127.0.0.1:11434",
               busy: Callable[[], bool] | None = None, opencode_bin: str = "") -> None:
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
            provider = str(job.get("provider") or "ollama")
            if provider == "opencode":
                binary = find_opencode(opencode_bin)
                if not binary:
                    api.defer_ai_review_job(job_id, "opencode is not installed on the edge laptop (set OPENCODE_BIN)")
                    stop.wait(60)
                    continue
                log.info("AI review session=%s stage=%s via opencode %s", job.get("session_id"), stage, model)
                raw = _request_opencode(binary, model, job.get("events", []), job.get("attendance", []))
            else:
                if model not in ALLOWED_MODELS:
                    api.defer_ai_review_job(job_id, f"Unsupported local model: {model}")
                    stop.wait(30)
                    continue
                if stage == "live" and not live_gpu_available(model):
                    api.defer_ai_review_job(job_id, "Live review deferred because GPU/CPU headroom is low or unavailable")
                    stop.wait(30)
                    continue
                log.info("AI review session=%s stage=%s via ollama %s", job.get("session_id"), stage, model)
                raw = _request_model(base_url, model, job.get("events", []), job.get("attendance", []))
            findings = validate_findings(job, raw)
            result = api.submit_ai_review(job_id, findings)
            log.info("review completed session=%s stage=%s model=%s findings=%s applied=%s",
                     job.get("session_id"), stage, model, result.get("stored"), result.get("applied"))
        except (EdgeApiError, httpx.HTTPError, KeyError, TypeError, ValueError, OSError,
                subprocess.SubprocessError, json.JSONDecodeError) as exc:
            log.warning("AI review deferred: %s", exc)
            if job_id:
                try:
                    api.defer_ai_review_job(job_id, str(exc)[:300])
                except EdgeApiError:
                    pass
            stop.wait(30)


def main() -> None:
    """Standalone worker: keeps reviewing after the class process exits. Ctrl+C to stop."""
    import threading

    from edge.config import Env

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    env = Env()  # type: ignore[call-arg]  # values come from apps/edge/.env
    LOCK.parent.mkdir(parents=True, exist_ok=True)
    LOCK.write_text(str(os.getpid()), encoding="utf-8")
    stop = threading.Event()
    log.info("AI review worker started (opencode: %s)", find_opencode(env.opencode_bin) or "not found")
    try:
        run_worker(EdgeApi(env.api_base_url, env.edge_device_key), stop, env.ollama_base_url, None, env.opencode_bin)
    except KeyboardInterrupt:
        stop.set()
    finally:
        LOCK.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
