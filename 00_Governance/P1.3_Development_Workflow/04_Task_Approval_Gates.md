# Task Approval Gates
- Document ID: GDAF-WF-004
- Version: 0.1.1
- Status: APPROVED
- Owner: Human Project Owner
- Depends on: GDAF-GOV-001, GDAF-GOV-003, GDAF-WF-002
- Date: 2026-12-19

| Gate | When | Evidence | Decision owner |
|---|---|---|---|
| G0 Intake | Request intake | Requester, project, request | Orchestrator classify; human resolves ambiguity |
| G1 Task approval | Before preparation | Scope, criteria, risks, dependencies, permission request | Human Project Owner |
| G2 Execution authorization | Before controlled execution/handoff | Provider, data class, sandbox, tool/command scope | Human Project Owner |
| G3 Import approval | Before import to review workspace | Artifact manifest, source, diff, target | Human Project Owner |
| G4 Review decision | After validation | Review report and findings | Authorized human reviewer |
| G5 Test approval | Before test execution | Test plan, environment, commands, expected results | Human/delegated approver |
| G6 Verification decision | After test | Logs, exit codes, evidence mapped to criteria | Authorized human |
| G7 Integration approval | Before main/release | Verified record, final diff, rollback plan, target | Human Project Owner |
| G8 Closure | After integration/cancellation | Final state, refs, decision log | Human/delegate |

## Ánh xạ Gate ↔ Task State
| Gate | Task transition liên quan |
|---|---|
| G0 | Tạo Task ở trạng thái PROPOSED |
| G1 | `PROPOSED → APPROVED` |
| G2 | `PREPARED → HANDED_OFF` |
| G3 | Điều kiện để vào `IMPORTED` |
| G4 | Quyết định review tại `REVIEW_REQUIRED` (APPROVED / REVISION_REQUIRED / REJECTED / BLOCKED) |
| G5 | Cùng với G4 đạt, điều kiện để vào `APPROVED_FOR_TEST` |
| G6 | `APPROVED_FOR_TEST → VERIFIED` (hoặc `FAILED_VERIFICATION`) |
| G7 | `VERIFIED → INTEGRATED` |
| G8 | Sau `INTEGRATED` hoặc `CANCELLED`: ghi audit event `TASK_CLOSED` |

## Gate invariants
Approval gắn Task ID, scope, artifact/target và thời điểm; không áp dụng lan sang Task khác. Thay scope, Provider, data class, permission hoặc target có thể cần re-approval. Không có approval record = gate chưa đạt. G1 không thay G2/G3; G4 không thay G5; G6 không tự cấp G7. AI không merge/release hoặc tự xác nhận VERIFIED.

## Version history

| Version | Date | Change | Status |
|---|---|---|---|
| 0.1.0 | 2026-12-18 | Bản dự thảo đầu tiên | DRAFT |
| 0.1.1 | 2026-12-19 | Chuẩn hóa metadata (Owner, Date, Depends on, Version history); thêm bảng ánh xạ Gate ↔ Task State | REVIEW_REQUIRED |
| 0.1.1 | 2026-12-19 | Phê duyệt theo GDAF-REV-P1.3-001 (Human Project Owner) | APPROVED |
