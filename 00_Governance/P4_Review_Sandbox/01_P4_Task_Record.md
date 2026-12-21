# P4 Task Record - Review & Sandbox

| Field | Value |
|---|---|
| Task ID | GDAF-20261220-0003 |
| Change ID | GDAF-CHG-20261220-0003 |
| Title | P4 - Review & Sandbox (ráp vào P2 và P3) |
| Project | GDAF (framework) |
| Task type / Change class | CODE (Python stdlib + script PowerShell) và DOC |
| Requester / Owner | Human Project Owner |
| Agent / Provider | Technical Architect + Gameplay Programmer logic / Claude qua claude.ai (handoff thủ công) |
| Permission level | P2 (đề xuất); gói giao dạng patch để Owner áp và commit |
| Data class | PROJECT (không chứa SECRET) |
| Risk | MEDIUM (lớp chặn ghi nhầm vào dự án, xử lý dữ liệu không tin cậy) |
| Status | INTEGRATED — đóng bởi Human Project Owner (G8, 2026-12-21); merge commit `902516f` trên `main` |
| Date | 2026-12-20 |

## Objective
Hoàn thiện P4 theo báo cáo Claude Bridge (mục 10): sandbox, kiểm tra đường dẫn/hash/allowlist/secret, diff theo baseline, quarantine,
bằng chứng cho approval gate. Revision 2 ráp P4 vào hợp đồng dữ liệu thật của **P2** (`task.json`, state IMPORTED/VALIDATED) và
**P3** (`Review\<Task>\<import_id>\`, `manifest.json` schema 1, `approval_G3.json`).

## Scope
- In: `02_AI_Framework\Review_Sandbox\` (gdaf_p4, tests, README, p4_config.json); `scripts\Test-P4-ReviewSandbox.ps1`, `scripts\Smoke-P4.ps1`; tài liệu này.
- Out: không sửa P2, P3, Governance P1; không đổi state Task (P2 làm); không ghi vào `03_Task_Manager`; không áp patch vào dự án; không gọi mạng; không tự duyệt gate; không Administrator.

## Revision 2: vì sao đổi (so với revision 1)
| Điểm | Revision 1 (commit 2eb1d1b) | Revision 2 |
|---|---|---|
| ID | GDAF-20261220-0001 (P2 đã dùng) | **GDAF-20261220-0003** (P3 giữ 0002) |
| Định dạng gói | Tự định nghĩa (manifest, approval) | Dùng định dạng P3 (`manifest.json` schema 1, `approval_G3.json`, công thức `package_sha256`) |
| Import | Có lệnh `import` riêng | Bỏ: P3 `promote` đã là G3 và cách ly |
| State machine | Bản sao WF-002 bằng Python | Bỏ: P2 là nguồn sự thật; P4 chỉ in lệnh P2 cần chạy |
| Task record | Không đọc | Đọc `task.json` (state phải IMPORTED, `scope_in`, `context.project_root` kể cả `<gdaf-root>`) |
| BOM | JSON có BOM bị lỗi | Chấp nhận BOM UTF-8 (Windows PowerShell 5.1) |

## Acceptance criteria
| # | Tiêu chí | Kết quả (Owner điền) | Bằng chứng kỹ thuật (AI chuẩn bị; KHÔNG phải approval) |
|---|---|---|---|
| 1 | `Test-P4-ReviewSandbox.ps1` PASS trên Windows PowerShell 5.1 | Đạt (Human Project Owner, theo G6 2026-12-21) | Linux: 41 test OK (3 tích hợp P3 bị skip khi chưa có P3); với P3 trong cây: 44 OK; Windows 11 PS 5.1 (Owner, 2026-12-21): 44 test OK (skipped=2 symlink) |
| 2 | P4 nhận đúng gói do `promote` của P3 sinh ra | Đạt (Human Project Owner, theo G6 2026-12-21) | `test_p3_integration.py` chạy P3 thật: intake, promote, rồi P4 PASS |
| 3 | P4 bắt việc sửa file sau G3 và chuyển sang Rejected | Đạt (Human Project Owner, theo G6 2026-12-21) | `test_p4_catches_tampering_after_promote`, `test_hash_mismatch` |
| 4 | Đọc P2 task.json: state IMPORTED, scope_in, project_root (`<gdaf-root>`) | Đạt (Human Project Owner, theo G6 2026-12-21) | `test_task_state_not_imported`, `test_p2_gdaf_root_label_and_string_scope`; đã chạy với task.json do P2 thật tạo: `Test-P3-P2Link.ps1` trên Windows 11 PS 5.1 (Owner, 2026-12-21), 23/23 PASS gồm P4 validate PASS |
| 5 | Từ chối traversal, đường dẫn tuyệt đối, ổ đĩa, ADS, tên thiết bị; chỉ ghi trong vùng cho phép | Đạt (Human Project Owner, theo G6 2026-12-21) | `TestPaths`, `TestWriteGuard` |
| 6 | Thiếu hoặc sai G3, sai hash, sai Task thì FAILED | Đạt (Human Project Owner, theo G6 2026-12-21) | `test_g3_missing`, `test_g3_variants`, `test_package_hash_tampered` |
| 7 | Thiếu baseline hoặc scope thì BLOCKED; có thì sinh diff | Đạt (Human Project Owner, theo G6 2026-12-21) | `TestBlocked`, `test_pass_reports_and_diff` |
| 8 | Secret không xuất hiện trong report/log/màn hình | Đạt (Human Project Owner, theo G6 2026-12-21) | `test_secret_not_leaked`, smoke case 4 |
| 9 | Baseline không bị sửa; vùng P2/P3 (03, Incoming, Prepared) được bảo vệ | Đạt (Human Project Owner, theo G6 2026-12-21) | `test_guard`, `tree_hash` trong test happy path |
| 10 | `Smoke-P4.ps1` PASS trên Windows | Đạt (Human Project Owner, theo G6 2026-12-21) | Linux (PowerShell 7.4.6): 12 check OK; Windows 11 PS 5.1 (Owner, 2026-12-21): 12/12 PASS |
| 11 | P4 in đúng lệnh P2 tiếp theo và không tự đổi state | Đạt (Human Project Owner, theo G6 2026-12-21) | `next` trong kết quả; không có mã ghi `03_Task_Manager` |

## Approval decisions - revision 1 (lịch sử, KHÔNG áp dụng cho revision 2)
Owner đã duyệt trong hội thoại, 2026-12-20, cho Task mang ID `…-0001` và gói `GDAF_P4_Review_Sandbox.zip`
(SHA-256 `7334352c3aae023af978cddc52e470b126a5acaa69c49654c9d1bcbe6408588d`, commit 2eb1d1b): G1, G2, G3, G4, G5 = APPROVED.
G6 chưa được ghi. Revision 2 thay đổi nội dung mã và ID, nên các phê duyệt đó **không** chuyển sang revision 2.

## Approval decisions - revision 2
| Gate | Decision | Approver | Date | Scope/artifact reference | Notes |
|---|---|---|---|---|---|
| G0 Intake | DONE | Orchestrator | 2026-12-20 | Yêu cầu "hoàn thiện P4" trong hội thoại | |
| G1 Task approval | APPROVED | Human Project Owner | 2026-12-21 | Phạm vi như trên; đánh số lại 0001 thành 0003; ráp vào P2/P3 | Owner xác nhận số Task mới `GDAF-20261220-0003` |
| G2 Execution authorization | APPROVED | Human Project Owner | 2026-12-21 | Provider Claude (claude.ai), data class PROJECT; lệnh trong sandbox của Claude: git clone repo, chạy unittest và PowerShell 7 | Owner cho phép |
| G3 Import approval | APPROVED | Human Project Owner | 2026-12-21 | Patch revision 2: branch `p4-review-sandbox`, commit `7c17173` | Owner tự nhận patch và đẩy lên origin |
| G4 Review decision | APPROVED | Human Project Owner | 2026-12-21 | Mã và diff của P4 revision 2 | Owner (người) xác nhận đã review; Claude là tác giả, không làm reviewer |
| G5 Test approval | APPROVED | Human Project Owner | 2026-12-21 | `Test-P4-ReviewSandbox.ps1`, `Smoke-P4.ps1`, `Test-P3-P2Link.ps1` | Windows 11, Windows PowerShell 5.1 (Owner chạy): Test-P4 44 test OK (skipped=2 symlink); Smoke-P4 12/12 PASS; Test-P3-P2Link 23/23 PASS (gồm P4 validate PASS với task.json do P2 thật tạo) |
| G6 Verification decision | APPROVED | Human Project Owner | 2026-12-21 | Tiêu chí 1–11 | Owner xác nhận tiêu chí 1–11 đạt |
| G7 Integration approval | APPROVED | Human Project Owner | 2026-12-21 | Merge commit `902516f` (`p4-review-sandbox` vào `main`); 15 file | Owner tự merge và push, AI không push/merge. Rollback: `git revert -m 1 902516f` |
| G8 Closure | APPROVED | Human Project Owner | 2026-12-21 | Task GDAF-20261220-0003, Change GDAF-CHG-20261220-0003 | Đóng Task. State cuối: INTEGRATED |

PENDING không phải approval.

## Đánh số lại Task ID
`GDAF-20261220-0001` thuộc Task P2 (đã INTEGRATED), `-0002` thuộc P3. Công cụ P2 cấp ID bằng cách quét các phiếu `*Task_Record*.md`;
phiếu này mang `-0003` để ID là duy nhất. Cần Owner xác nhận (G1).

## Hạn chế đã biết
Xem README của `Review_Sandbox` (mục "Giới hạn đã biết"): P3 đã được ráp với P2 ở Task GDAF-20261220-0004 (P3 chỉ đọc hồ sơ P2), các bước IMPORTED/VALIDATED vẫn do người chạy lệnh P2; chính sách file là bản sao của P3; baseline phải là snapshot đã duyệt; công cụ là kiểm soát quy trình, không phải rào chắn bảo mật.

## Version history
| Version | Date | Change |
|---|---|---|
| 0.1.0 | 2026-12-20 | Tạo phiếu Task (revision 1) |
| 0.2.0 | 2026-12-20 | Ghi G1-G3 APPROVED (revision 1) |
| 0.3.0 | 2026-12-20 | Ghi G4, G5 APPROVED (revision 1) |
| 0.4.0 | 2026-12-20 | Revision 2: ráp vào P2/P3, đánh số lại ID 0001 thành 0003, các gate revision 2 PENDING |
| 0.5.0 | 2026-12-21 | Owner ghi G1–G8 revision 2 APPROVED và đóng Task (INTEGRATED) |
