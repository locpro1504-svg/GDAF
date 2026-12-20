"""Task state transitions exactly as GDAF-WF-002 v0.1.1 (structural check only)."""
from __future__ import annotations

TERMINAL = {"INTEGRATED", "CANCELLED"}
TRANSITIONS = {
    "PROPOSED": {"APPROVED", "REJECTED"},
    "APPROVED": {"PREPARED"},
    "PREPARED": {"HANDED_OFF"},
    "HANDED_OFF": {"IMPORTED"},
    "IMPORTED": {"VALIDATED"},
    "VALIDATED": {"REVIEW_REQUIRED", "FAILED_VALIDATION"},
    "FAILED_VALIDATION": {"IMPORT_REJECTED"},
    "IMPORT_REJECTED": {"REVISION_REQUIRED", "CANCELLED"},
    "REVIEW_REQUIRED": {"APPROVED_FOR_TEST", "REVISION_REQUIRED", "REJECTED"},
    "REJECTED": {"REVISION_REQUIRED", "CANCELLED"},
    "REVISION_REQUIRED": {"PREPARED"},
    "APPROVED_FOR_TEST": {"VERIFIED", "FAILED_VERIFICATION"},
    "FAILED_VERIFICATION": {"FIX_REQUIRED"},
    "FIX_REQUIRED": {"PREPARED"},
    "VERIFIED": {"INTEGRATED"},
    "BLOCKED": {"CANCELLED"},
    "INTEGRATED": set(),
    "CANCELLED": set(),
}
HUMAN_ONLY = {"APPROVED", "APPROVED_FOR_TEST", "VERIFIED", "INTEGRATED", "REJECTED", "BLOCKED", "CANCELLED"}
ACTORS = {"human", "tool", "ai"}


class TransitionError(ValueError):
    pass


def check_transition(frm: str, to: str, actor: str, prev: str | None = None) -> bool:
    if actor not in ACTORS:
        raise TransitionError(f"unknown actor {actor!r}")
    if frm not in TRANSITIONS or to not in TRANSITIONS:
        raise TransitionError("unknown state")
    if frm in TERMINAL:
        raise TransitionError(f"{frm} is terminal")
    if actor == "ai" and to != "PROPOSED":
        raise TransitionError("AI actor may not change task state (propose only)")
    if to in HUMAN_ONLY and actor != "human":
        raise TransitionError(f"{to} requires a human actor")
    if to in ("BLOCKED", "CANCELLED"):
        return True  # human may block/cancel any non-terminal task
    if frm == "BLOCKED":
        if prev and prev == to and prev not in TERMINAL and prev != "BLOCKED":
            return True
        raise TransitionError("BLOCKED may only return to the recorded previous state or CANCELLED")
    if to not in TRANSITIONS[frm]:
        raise TransitionError(f"{frm} -> {to} is not allowed by WF-002")
    return True
