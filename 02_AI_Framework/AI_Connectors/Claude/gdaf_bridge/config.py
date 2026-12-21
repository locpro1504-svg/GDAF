"""Limits and allowlists. Changing these is a policy change: needs Owner approval."""
import re

SCHEMA_VERSION = "1"
RESULT_HEADER = "GDAF-RESULT v1"
FILE_START_RE = re.compile(r"^-----FILE: (.+?)-----$")
FILE_END = "-----END FILE-----"
CTX_START = "-----CONTEXT FILE: {path}-----"
CTX_END = "-----END CONTEXT FILE-----"

TASK_ID_RE = re.compile(r"^GDAF-\d{8}-\d{4}$")
IMPORT_ID_RE = re.compile(r"^imp-\d{8}T\d{6}Z-[0-9a-f]{8}(-\d+)?$")

# G3 approvers must be people. Same list as P4 (policy.py) and P2 (Assert-GdafHumanName in GDAF.Core.ps1).
FORBIDDEN_APPROVER_RE = re.compile(
    r"\b(ai|claude|chatgpt|gpt|llm|gemini|copilot|ollama|qwen|orchestrator|agent|bot|assistant|gdaf-tool|system)\b",
    re.IGNORECASE)

# Result limits (per import)
MAX_RESULT_BYTES = 4 * 1024 * 1024
MAX_FILES = 50
MAX_FILE_BYTES = 256 * 1024
MAX_TOTAL_BYTES = 2 * 1024 * 1024

# Context limits (per export)
MAX_CONTEXT_FILE_BYTES = 128 * 1024
MAX_CONTEXT_TOTAL_BYTES = 512 * 1024

# Text-only extensions AI may return / be given as context.
ALLOWED_EXT = {
    ".gd", ".gdshader", ".tscn", ".tres", ".cfg",
    ".json", ".md", ".txt", ".csv", ".py",
}

# Never accepted, even if someone adds them to ALLOWED_EXT by mistake.
DENY_SUFFIX = {
    ".pem", ".key", ".pfx", ".p12", ".kdbx", ".exe", ".dll", ".bat", ".cmd",
    ".ps1", ".sh", ".msi", ".com", ".scr", ".vbs", ".js", ".sqlite", ".sqlite3", ".db",
}
DENY_NAME_PARTS = ("secret", "credential", "token", "password", "id_rsa", "id_ed25519")

DATA_CLASSES_SENDABLE = {"PUBLIC", "PROJECT"}   # GDAF-GOV-004: CONFIDENTIAL/SECRET not sent by default
PERMISSION_LEVELS = {"P1", "P2", "P3"}          # GDAF-GOV-003: AI max P3

# Folder names follow the repo layout (P0), not the report's .gdaf_work names.
DIR_PREPARED = "04_Workspace/Prepared"
DIR_INCOMING = "04_Workspace/Incoming"      # = report "inbox" + quarantine
DIR_REVIEW = "04_Workspace/Review"
DIR_REJECTED = "04_Workspace/Rejected"
DIR_LOGS = "07_Logs"
