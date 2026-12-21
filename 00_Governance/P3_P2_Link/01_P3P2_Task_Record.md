# Task Record — Nối P3 (Claude Manual Bridge) với P2 (Task Pipeline)

| Field | Value |
|---|---|
| Task ID | GDAF-20261220-0004 |
| Change ID | GDAF-CHG-20261220-0004 |
| Title | Nối P3 với P2: P3 đọc Task/manifest/state của P2 (chỉ đọc), audit riêng theo Task |
| Project | GDAF (framework) |
| Task type / Change class | CODE (Python stdlib, script kiểm thử) và DOC |
| Requester / Owner | Human Project Owner |
| Agent / Provider | Technical Architect / Claude (qua hội thoại, bàn giao dạng file) |
| Permission level | P2 (đề xuất); Owner tự áp dụng bản vá, commit, push |
| Data class | PROJECT (không chứa SECRET) |
| Risk | MEDIUM (đổi code xử lý dữ liệu không tin cậy; đọc hồ sơ Task) |
| Status | INTEGRATED — đóng bởi Human Project Owner (G8, 2026-12-21); merge commit `46c6ae7` trên `main` |
| Date | 2026-12-20 |

## Objective
Giải quyết 3 điểm lệch đã ghi trong `README.md` của connector: dữ liệu Task, audit, mẫu prompt/định dạng kết quả. Sau thay đổi, P3 dùng hồ sơ P2 làm nguồn sự thật, giữ nguyên các kiểm soát an toàn của P3 và hợp đồng đầu ra mà P4 đang đọc (`manifest.json`, `package_sha256`, `approval_G3.json`).

## Quyết định thiết kế (Owner duyệt D1–D5 ngày 2026-12-21, ghi nhận ở G1)
| # | Quyết định | Nguồn | Lý do | Quyết định của Owner |
|---|---|---|---|---|
| D1 | Audit của P3 ghi vào `03_Task_Manager\<ID>\bridge_audit.jsonl`, chuỗi hash riêng; không ghi vào `audit.jsonl` của P2 | Owner chọn phương án A trong hội thoại | Chuỗi P2 gắn với `audit_head` trong `task.json`; dòng lạ làm `Test-GdafAudit` báo lỗi. Mỗi dòng P3 ghi kèm state và `audit_head` của P2 để nối hai chuỗi | APPROVED (Owner, 2026-12-21) |
| D2 | Giữ `GDAF-RESULT v1`; điền mẫu P2 (GDAF-TPL-002) và thay mục "Định dạng kết quả bắt buộc" bằng `Result_Format.md` | Owner ủy quyền AI chọn; Owner đã xác nhận | Định dạng `## FILE:` + khối mã của P2 mơ hồ khi file chứa dấu ```; không sửa mẫu P2 (tài liệu governance) nên không cần change control cho P2 | APPROVED (Owner, 2026-12-21) |
| D3 | Xuất prompt, nhập kết quả, duyệt/từ chối G3 chỉ khi state = `HANDED_OFF` | Owner ủy quyền AI chọn; Owner đã xác nhận | P2 đã bắt buộc G2 gắn với đúng context hash ở bước PREPARED → HANDED_OFF; P3 kiểm tra lại, không tự đổi state | APPROVED (Owner, 2026-12-21) |
| D4 | `scope_in` của P2 = `allowed_paths` của P3 (file, hoặc thư mục kết thúc `/`) | Theo quy ước P4 đang dùng | Nhất quán giữa P3 và P4 | APPROVED (Owner, 2026-12-21) |
| D5 | Task đã có hồ sơ P2 thì chế độ độc lập (`--task file`) bị từ chối | AI đề xuất | Chặn đường vòng qua kiểm tra state/G2 | APPROVED (Owner, 2026-12-21) |

## Scope
- In: `02_AI_Framework/AI_Connectors/Claude/` (`gdaf_bridge/p2link.py` mới; sửa `exporter.py`, `importer.py`, `audit.py`, `cli.py`, `__init__.py`; `Result_Format.md` mới; `README.md`, `Manual_Handoff.md`, `Result_Import_Spec.md`; `tests/test_p2link.py` mới); `scripts/Test-P3-P2Link.ps1` mới; `scripts/Test-P3-ClaudeBridge.ps1` (thêm 2 file vào danh sách bắt buộc); tài liệu này.
- Out: không sửa P2 (script, thư viện, template, schema), không sửa P4, không sửa tài liệu Governance P1.x; không đổi state/gate thay người; không gọi mạng; không ghi vào dự án chính.

## Rủi ro và giới hạn đã biết
- R1: `Test-P3-P2Link.ps1` đã chạy trên Windows 11, Windows PowerShell 5.1 (Owner, 2026-12-21): 23/23 PASS; trước đó PowerShell 7.4.6 trên Linux cũng 23/23 PASS. Rủi ro đã được kiểm chứng.
- R2: Nếu P2 đổi cấu trúc `task.json`, manifest hoặc mẫu prompt, P3 từ chối chạy (fail closed) thay vì đoán; cần cập nhật P3 theo.
- R3: `bridge_audit.jsonl` chỉ phát hiện sửa/xóa lặng lẽ, giống `audit.jsonl` cũ (không chống kẻ viết lại cả chuỗi).
- R4: Tiêu chí 10 của P3 (đổi provider) vẫn "đạt một phần"; phần này không nằm trong Task.

## Acceptance criteria
| # | Tiêu chí | Kết quả (Owner điền) | Bằng chứng kỹ thuật (AI chuẩn bị; KHÔNG phải approval) |
|---|---|---|---|
| 1 | P3 đọc Task, scope, manifest từ hồ sơ P2; không cần file task riêng | Đạt (Owner, theo G6 2026-12-21) | `TestLoad`, `TestExportP2` (`test_p2link.py`) |
| 2 | P3 từ chối khi state ≠ HANDED_OFF, Task đóng/tạm dừng, thiếu G2 khớp context hash, manifest bị sửa hoặc file ngữ cảnh đã đổi | Đạt (Owner, theo G6 2026-12-21) | `test_wrong_states_refused`, `test_other_refusals`, `test_g2_missing_or_for_other_context`, `test_manifest_tampering`, `test_changed_context_file_refused` |
| 3 | P3 không sửa file nào của P2 (task.json, manifest, audit.jsonl) | Đạt (Owner, theo G6 2026-12-21) | `test_export_fills_p2_template`, `test_full_flow_leaves_p2_untouched`, `test_p2_audit_chain_never_touched`; `Test-P3-P2Link.ps1` (hash trước/sau, `Test-GdafAudit`) |
| 4 | Audit P3 theo Task, chuỗi hash riêng, kèm state và `audit_head` của P2; verify được | Đạt (Owner, theo G6 2026-12-21) | `test_export_fills_p2_template`, `verify-audit --task-id` |
| 5 | Prompt dùng mẫu P2, giữ `GDAF-RESULT v1`; mẫu đổi cấu trúc thì từ chối | Đạt (Owner, theo G6 2026-12-21) | `test_export_fills_p2_template`, `test_template_drift_refused`, `test_placeholder_like_text_in_context_is_not_expanded` |
| 6 | Không đi vòng qua kiểm tra P2 bằng chế độ độc lập | Đạt (Owner, theo G6 2026-12-21) | `test_standalone_mode_cannot_bypass_p2` |
| 7 | Chế độ độc lập cho Task không có P2 vẫn chạy như cũ | Đạt (Owner, theo G6 2026-12-21) | 29 test cũ `test_bridge.py` không đổi, OK; `test_standalone_task_still_uses_legacy_log` |
| 8 | Luồng đầu-cuối P2 → P3 → P2 → P4 chạy được với mã P2 và P4 thật | Đạt (Owner, theo G6 2026-12-21) | `Test-P3-P2Link.ps1`: 23 kiểm tra PASS (PowerShell 7.4.6, Linux); Windows 11 PS 5.1 (Owner, 2026-12-21): 23/23 PASS |
| 9 | Kiểm thử đột biến: bỏ từng lớp bảo vệ mới thì test phải bắt được | Đạt (Owner, theo G6 2026-12-21) | 10/10 đột biến bị bắt (kiểm tra state, G2, hash, guard bypass, audit...) |

## Approval decisions
| Gate | Decision | Approver | Date | Scope/artifact reference | Notes |
|---|---|---|---|---|---|
| G0 Intake | DONE | Orchestrator | 2026-12-20 | Yêu cầu của Owner trong hội thoại ("cần nối P3 lại"); Owner chọn phương án A cho audit | |
| G1 Scope approval | APPROVED | Human Project Owner | 2026-12-21 | Phạm vi mục Scope của tài liệu này; D1–D5 | Owner duyệt D1, D2, D3, D4, D5 trong hội thoại (câu trả lời tương tác) |
| G2 Provider/data approval | N/A | | | | Thay đổi này không gửi dữ liệu ra provider ngoài |
| G3 Import approval | APPROVED | Human Project Owner | 2026-12-21 | `p3-p2-link.patch` áp dụng bằng `git am` vào branch `p3-p2-link`, commit `d095b0f` | Owner tự áp dụng patch; branch đã push lên origin |
| G4 Review approval | APPROVED | Human Project Owner | 2026-12-21 | `p3-p2-link.patch` (14 file, commit tạo patch: xem `git log`) | Owner xác nhận đã xem toàn bộ patch |
| G5 Test approval | APPROVED | Human Project Owner | 2026-12-21 | `Test-P3-ClaudeBridge.ps1`, `Test-P3-P2Link.ps1`, `Test-P4-ReviewSandbox.ps1` | Windows 11, Windows PowerShell 5.1 (Owner chạy): P3 59 test OK (skipped=1 symlink); P3-P2 đầu-cuối 23/23 PASS; P4 44 test OK (skipped=2 symlink). Chạy lại P3 và P3-P2 trên `main` sau merge: đạt |
| G6 Verification approval | APPROVED | Human Project Owner | 2026-12-21 | Tiêu chí 1–9 | Owner xác nhận tiêu chí 1–9 đạt; rủi ro R1 đã kiểm chứng trên Windows PS 5.1 |
| G7 Integration approval | APPROVED | Human Project Owner | 2026-12-21 | Merge commit `46c6ae7` (`origin/p3-p2-link` vào `main` `902516f`); 14 file | Owner tự merge và push, AI không push/merge. Rollback: `git revert -m 1 46c6ae7` |
| G8 Closure | APPROVED | Human Project Owner | 2026-12-21 | Task GDAF-20261220-0004, Change GDAF-CHG-20261220-0004 | Đóng Task. State cuối: INTEGRATED |
