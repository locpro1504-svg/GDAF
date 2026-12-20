# P4 Task Record - Review & Sandbox (minimal)

| Field | Value |
|---|---|
| Task ID | GDAF-20261220-0001 (đề xuất; Owner xác nhận hoặc đổi) |
| Change ID | GDAF-CHG-20261220-0001 (đề xuất) |
| Title | P4 - Review & Sandbox tối thiểu |
| Project | GDAF (framework) |
| Task type / Change class | CODE |
| Requester / Owner | Human Project Owner |
| Agent / Provider | Technical Architect + Gameplay Programmer logic / Claude qua claude.ai (handoff thủ công) |
| Permission level | P2 (đề xuất); gói giao dạng file để Owner import (P4) |
| Data class | PROJECT (không chứa SECRET) |
| Risk | MEDIUM (là lớp chặn ghi nhầm vào main) |
| Status | G1-G5 APPROVED; chờ kết quả chạy và G6 |
| Date | 2026-12-20 |

## Objective
Sandbox, kiểm tra path/manifest/hash/allowlist/deny list/secret, sinh diff theo baseline, quarantine, kiểm tra state transition và approval G3, bằng Python stdlib.

## Scope
- In: `02_AI_Framework\Review_Sandbox\` (gdaf_p4, tests, templates, README, p4_config.json); `scripts\Test-P4-ReviewSandbox.ps1`.
- Out: không áp patch vào nhánh làm việc/main; không Task store hay audit store của P2; không importer của P3; không tự duyệt; không Administrator.

## Acceptance criteria
| # | Tiêu chí | Kết quả (Owner điền) | Bằng chứng |
|---|---|---|---|
| 1 | `Test-P4-ReviewSandbox.ps1` PASS trên Windows PowerShell 5.1 | | |
| 2 | Path traversal, đường dẫn tuyệt đối, ổ đĩa, ADS, tên thiết bị bị từ chối và không ghi file ngoài vùng cho phép | | |
| 3 | Không có G3 hợp lệ (thiếu, PENDING, approver không phải người, hash lệch) thì không copy vào Review | | |
| 4 | Gói lỗi không được copy vào Review; gói đã import mà lỗi được chuyển vào Rejected | | |
| 5 | Không có baseline thì BLOCKED; có baseline thì sinh diff | | |
| 6 | Quét secret không in giá trị trong report/log | | |
| 7 | Baseline, Incoming không bị sửa sau khi chạy | | |
| 8 | Chuyển state sai (ví dụ IMPORTED→INTEGRATED, AI tự VERIFIED) bị từ chối | | |
| 9 | Chạy thử một gói thật nhỏ end-to-end và gửi kết quả | | |

## Approval decisions
| Gate | Decision | Approver | Date | Scope/artifact reference | Notes |
|---|---|---|---|---|---|
| G0 Intake | DONE | Orchestrator | 2026-12-20 | Yêu cầu hoàn thiện tối thiểu P4 trong hội thoại | |
| G1 Task approval | APPROVED | Human Project Owner | 2026-12-20 | Task GDAF-20261220-0001, phạm vi như trên | Owner xác nhận "Duyệt G1" trong hội thoại |
| G2 Execution authorization | APPROVED | Human Project Owner | 2026-12-20 | Provider: Claude (claude.ai, handoff thủ công); data class PROJECT; không SECRET | Owner xác nhận "Duyệt G2" trong hội thoại |
| G3 Import approval | APPROVED | Human Project Owner | 2026-12-20 | GDAF_P4_Review_Sandbox.zip (15 file), SHA-256 7334352c3aae023af978cddc52e470b126a5acaa69c49654c9d1bcbe6408588d | Owner xác nhận "Duyệt G3" trong hội thoại. Phiếu này là bản cập nhật sau duyệt, không nằm trong zip đã duyệt |
| G4 Review decision | APPROVED | Human Project Owner | 2026-12-20 | gdaf_p4 (pathsafe, policy, manifest, approval, states, pipeline), tests, README, Test-P4-ReviewSandbox.ps1 trong zip đã duyệt ở G3 | Owner xác nhận "duyệt G4" trong hội thoại. Không ghi finding |
| G5 Test approval | APPROVED | Human Project Owner | 2026-12-20 | Chạy Test-P4-ReviewSandbox.ps1 trên Windows PowerShell 5.1 (Windows 11) và một lần chạy thử gói nhỏ thật (import rồi validate) | Owner xác nhận "duyệt G5" trong hội thoại. Không bao gồm tích hợp vào nhánh chính |
| G6 Verification decision | PENDING | | | | |
| G7 Integration approval | PENDING | | | | |
| G8 Closure | PENDING | | | | |

Mỗi approval chỉ áp dụng cho Task, scope và artifact nêu trên. PENDING không phải approval.

## Version history
| Version | Date | Change |
|---|---|---|
| 0.1.0 | 2026-12-20 | Tạo phiếu Task (chưa có approval nào) |
| 0.2.0 | 2026-12-20 | Owner duyệt G1, G2, G3; G4-G8 vẫn PENDING |
| 0.3.0 | 2026-12-20 | Owner duyệt G4, G5; G6-G8 vẫn PENDING |
