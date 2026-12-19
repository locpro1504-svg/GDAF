# GDAF Task Lifecycle & State Machine
- Document ID: GDAF-WF-002
- Version: 0.1.1
- Status: APPROVED
- Owner: Human Project Owner
- Depends on: GDAF-GOV-001, GDAF-GOV-002, GDAF-GOV-003, GDAF-WF-001
- Date: 2026-12-19

## Task record
ID mẫu `GDAF-YYYYMMDD-XXXX`. Required: title, objective, project_id, task_type, requester, owner, scope_in/out, dependencies, inputs/context refs, agent, provider, permission_level, acceptance_criteria, risk, approvals, status, artifacts, validation_results, test_evidence, decisions, timestamps, audit_events.

## Primary lifecycle
`PROPOSED → APPROVED → PREPARED → HANDED_OFF → IMPORTED → VALIDATED → REVIEW_REQUIRED → APPROVED_FOR_TEST → VERIFIED → INTEGRATED`

| State | Meaning / exit condition |
|---|---|
| PROPOSED | Task đề xuất; đủ scope/owner/criteria để review |
| APPROVED | Human duyệt Task, scope, quyền; đủ điều kiện chuẩn bị |
| PREPARED | Context, prompt, sandbox, checklist sẵn sàng |
| HANDED_OFF | Đã gửi Provider/người thực hiện; chờ kết quả |
| IMPORTED | Artifact cụ thể được người dùng cho phép đưa vào vùng review |
| VALIDATED | Qua kiểm tra manifest, path, format, policy, diff |
| REVIEW_REQUIRED | Chờ reviewer đánh giá |
| APPROVED_FOR_TEST | Reviewer chấp thuận test; test plan/environment sẵn |
| VERIFIED | Acceptance criteria đạt, có evidence và human confirmation |
| INTEGRATED | Human đã tích hợp; có commit/PR/change reference |

## Failure and revision branches
- `PROPOSED → REJECTED`; nếu người yêu cầu muốn sửa: `REJECTED → REVISION_REQUIRED`.
- `REVIEW_REQUIRED → REVISION_REQUIRED`; ghi findings, không xóa lịch sử.
- `REVISION_REQUIRED → PREPARED` chỉ sau khi revision được duyệt lại; đổi scope/quyền thì quay lại approval.
- `VALIDATED → FAILED_VALIDATION → IMPORT_REJECTED`; quarantine artifact, không chạy/tích hợp.
- `APPROVED_FOR_TEST → FAILED_VERIFICATION → FIX_REQUIRED`; ghi evidence, tạo fix Task.
- `FIX_REQUIRED → PREPARED` sau khi fix Task được duyệt.
- Trước INTEGRATED, human có thể đặt `BLOCKED` hoặc `CANCELLED` kèm lý do.
- `REVIEW_REQUIRED → REJECTED` khi kết quả review là REJECTED (không an toàn, ngoài scope hoặc không chấp nhận được); quarantine artifact; sau đó `REJECTED → REVISION_REQUIRED` (nếu requester muốn làm lại) hoặc `CANCELLED`.
- `IMPORT_REJECTED → REVISION_REQUIRED` hoặc `CANCELLED`; artifact đã quarantine không được dùng lại.
- `BLOCKED → <state trước khi bị chặn>` sau khi human gỡ chặn và ghi lý do; hoặc `BLOCKED → CANCELLED`.
- `INTEGRATED` và `CANCELLED` là trạng thái cuối. Việc đóng Task (G8) ghi bằng audit event `TASK_CLOSED`, không đổi state.

### Ánh xạ Review outcome (GDAF-CC-003 §4) sang Task State
| Review outcome | Task transition |
|---|---|
| APPROVED | `REVIEW_REQUIRED → APPROVED_FOR_TEST` khi G4 đạt và G5 đạt |
| REVISION_REQUIRED | `REVIEW_REQUIRED → REVISION_REQUIRED` |
| REJECTED | `REVIEW_REQUIRED → REJECTED`; quarantine |
| BLOCKED | Human đặt Task `BLOCKED` kèm lý do |

Tên state Task (ví dụ REVIEW_REQUIRED, APPROVED) độc lập với Document Status và Review outcome; xem GDAF-GOV-001 §6.

## Invariants
Không nhảy state; HANDED_OFF không có nghĩa đã có output; IMPORTED không có nghĩa an toàn; VALIDATED không có nghĩa review pass; REVIEW_REQUIRED không phải approval; APPROVED_FOR_TEST không phải VERIFIED. VERIFIED phải tham chiếu evidence; AI chỉ đề xuất. INTEGRATED chỉ ghi sau human integration. Mỗi transition lưu Task ID, from/to, actor, timestamp, reason, approval/evidence refs. Transition sai phải bị từ chối.

## Version history

| Version | Date | Change | Status |
|---|---|---|---|
| 0.1.0 | 2026-12-18 | Bản dự thảo đầu tiên | DRAFT |
| 0.1.1 | 2026-12-19 | Chuẩn hóa metadata (Owner, Date, Depends on, Version history); bổ sung nhánh REVIEW_REQUIRED → REJECTED, đường ra cho IMPORT_REJECTED/BLOCKED/REJECTED, trạng thái cuối, ánh xạ Review outcome → Task State | REVIEW_REQUIRED |
| 0.1.1 | 2026-12-19 | Phê duyệt theo GDAF-REV-P1.3-001 (Human Project Owner) | APPROVED |
