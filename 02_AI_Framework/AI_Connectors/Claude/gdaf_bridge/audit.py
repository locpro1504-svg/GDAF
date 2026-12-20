"""Append-only JSONL audit log with a SHA-256 hash chain (tamper-evident, not tamper-proof)."""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from . import config

GENESIS = "0" * 64


def _canon(d: dict) -> bytes:
    return json.dumps(d, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


class AuditLog:
    def __init__(self, root: Path):
        self.path = Path(root) / config.DIR_LOGS / "audit.jsonl"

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
        entry = {
            "seq": seq + 1,
            "ts": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "event": event,
            "task_id": task_id,
            "actor": actor,
            "details": details or {},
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
