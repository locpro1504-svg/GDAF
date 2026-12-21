"""Append-only JSONL audit log with a SHA-256 hash chain (tamper-evident, not tamper-proof)."""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from . import config

GENESIS = "0" * 64
TASK_DIR = "03_Task_Manager"
BRIDGE_AUDIT_NAME = "bridge_audit.jsonl"


def _canon(d: dict) -> bytes:
    return json.dumps(d, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


class AuditLog:
    """Hash-chained log. Standalone: 07_Logs/audit.jsonl. When a P2 Task record exists for the Task ID:
    03_Task_Manager/<ID>/bridge_audit.jsonl, a SEPARATE chain. P3 never appends to the P2 audit.jsonl,
    because that chain is bound to task.json audit_head and a foreign line would break P2's verification."""

    def __init__(self, root: Path, path: Path | None = None, p2_task_json: Path | None = None):
        self.path = Path(path) if path else Path(root) / config.DIR_LOGS / "audit.jsonl"
        self._p2_task_json = Path(p2_task_json) if p2_task_json else None

    @classmethod
    def for_task(cls, root: Path, task_id: str) -> "AuditLog":
        tj = Path(root) / TASK_DIR / str(task_id) / "task.json"
        if config.TASK_ID_RE.fullmatch(str(task_id)) and tj.is_file():
            return cls(root, tj.parent / BRIDGE_AUDIT_NAME, tj)
        return cls(root)

    def _p2_snapshot(self) -> dict:
        """Read-only pointer to the P2 audit head at the time of the event (links the two chains)."""
        try:
            t = json.loads(self._p2_task_json.read_text(encoding="utf-8-sig"))
            head = t.get("audit_head") or {}
            return {"p2_state": str(t.get("state")), "p2_audit_seq": head.get("seq"),
                    "p2_audit_hash12": str(head.get("hash", ""))[:12]}
        except (OSError, ValueError, AttributeError):
            return {"p2_snapshot": "unreadable"}

    def _last(self):
        if not self.path.exists():
            return 0, GENESIS
        last = None
        with open(self.path, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    last = line
        if last is None:
            return 0, GENESIS
        e = json.loads(last)
        return e["seq"], e["hash"]

    def append(self, event: str, task_id: str, actor: str, details: dict | None = None) -> dict:
        """details must be metadata only (ids, counts, hashes). Never put file content or secrets here."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        seq, prev = self._last()
        details = dict(details or {})
        if self._p2_task_json is not None:
            details.update(self._p2_snapshot())
        entry = {
            "seq": seq + 1,
            "ts": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "event": event,
            "task_id": task_id,
            "actor": actor,
            "details": details,
            "prev_hash": prev,
        }
        entry["hash"] = hashlib.sha256(_canon(entry)).hexdigest()
        with open(self.path, "a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(entry, sort_keys=True, ensure_ascii=False) + "\n")
        return entry

    def verify(self) -> tuple[bool, str]:
        if not self.path.exists():
            return True, "no audit log yet"
        prev, n = GENESIS, 0
        with open(self.path, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                n += 1
                e = json.loads(line)
                h = e.pop("hash", None)
                if e.get("prev_hash") != prev:
                    return False, f"chain broken at seq {e.get('seq')}"
                if hashlib.sha256(_canon(e)).hexdigest() != h:
                    return False, f"entry modified at seq {e.get('seq')}"
                if e.get("seq") != n:
                    return False, f"sequence gap at line {n}"
                prev = h
        return True, f"{n} entries, chain intact"
