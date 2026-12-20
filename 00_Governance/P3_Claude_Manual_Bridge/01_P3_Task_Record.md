# P3 Task Record — Claude Manual Bridge (bản tối thiểu)

| Field | Value |
|---|---|
| Task ID | GDAF-20261220-0002 |
| Change ID | GDAF-CHG-20261220-0002 |
| Title | P3 — Claude Manual Bridge (minimal, không phụ thuộc P2) |
| Project | GDAF (framework) |
| Task type / Change class | CODE (Python stdlib + script kiểm thử) và DOC (hướng dẫn, spec) |
| Requester / Owner | Human Project Owner |
| Agent / Provider | Technical Architect + Gameplay Programmer logic / Claude qua claude.ai (handoff thủ công) |
| Permission level | P2 (đề xuất); gói giao dạng file để Owner import (P4) |
| Data class | PROJECT (không chứa SECRET) |
| Risk | MEDIUM (code xử lý dữ liệu không tin cậy và ghi file) |
| Status | INTEGRATED — đóng bởi Human Project Owner (G8, 2026-12-20); merge commit `6791c70` trên `main` |
| Date | 2026-12-20 |

## Objective
Triển khai phần tối thiểu của P3 theo báo cáo Claude Bridge (mục 10): prompt exporter, hướng dẫn handoff, inbox importer, result schema; chạy độc lập vì P2 do người khác thực hiện.

## Scope
- In: `02_AI_Framework/AI_Connectors/Claude/` (package `gdaf_bridge`, `Prompt_Template.md`, `Manual_Handoff.md`, `Result_Import_Spec.md`, `README.md`, `examples/`, `tests/`); `scripts/Test-P3-ClaudeBridge.ps1`; tài liệu này.
- Out: không sửa tài liệu Governance P1.1–P1.4 hay script cũ; không Task Manager/Task State machine; không gọi mạng; không tự động hóa claude.ai; không ghi vào dự án chính; không commit/push; không cài dependency ngoài standard library.

## Phụ thuộc và giả định (P2 chưa có)
`task.json` tối thiểu và audit log riêng do P3 mang theo; điểm nối với P2 được liệt kê trong `README.md` của connector. Cấu trúc thư mục dùng tên thật của repo (Incoming/Prepared/Review/Rejected), xem bảng ánh xạ trong `Result_Import_Spec.md`.

## Acceptance criteria
| # | Tiêu chí | Kết quả (Owner điền) | Bằng chứng kỹ thuật (AI chuẩn bị; KHÔNG phải approval) |
|---|---|---|---|
| 1 | Tạo prompt package từ Task, có Task ID, manifest và hash | Đạt (Owner, theo G6 2026-12-20) | `export` chạy thật; test `test_export_ok_and_versioning` |
| 2 | Claude Free chỉ qua thao tác chủ động của người dùng; không có bot/mạng | Đạt (Owner, theo G6 2026-12-20) | Không import thư viện mạng/browser trong `gdaf_bridge`; `Manual_Handoff.md` |
| 3 | Kết quả nhập lại gắn đúng Task ID và kiểm tra cấu trúc | Đạt (Owner, theo G6 2026-12-20) | Test `TestParse`, `test_rejects_go_to_rejected` (task sai bị từ chối) |
| 4 | Không ghi được ra ngoài vùng cho phép (traversal, tuyệt đối, ngoài allowlist) | Đạt (Owner, theo G6 2026-12-20) | Test `TestPaths`, `test_rejects_go_to_rejected`; kiểm thử đột biến |
| 5 | Secret bị chặn và không lọt vào log/báo cáo | Đạt (Owner, theo G6 2026-12-20) | Test `test_secret_value_never_logged`, `test_refusals` |
| 6 | Có thể reject và làm lại mà không hỏng workspace | Đạt (Owner, theo G6 2026-12-20) | Test `test_human_reject`; thư mục Rejected giữ bản gốc |
| 7 | Import vào Review cần quyết định của người gắn với đúng gói (G3) | Đạt (Owner, theo G6 2026-12-20) | Test `TestPromote` (sai hash, thiếu người duyệt, bị sửa file) |
| 8 | Có audit log chống sửa/xóa lặng lẽ | Đạt (Owner, theo G6 2026-12-20) | Test `TestAudit` |
| 9 | Test chạy được trên Windows PowerShell 5.1 qua script | Đạt (Owner, theo G6 2026-12-20); test symlink bị bỏ qua trên Windows (F6) | Windows 11, Windows PowerShell 5.1, Python 3.15.2 (Owner chạy, 2026-12-20): lần đầu 4/29 test lỗi do F5 (lỗi ở test, không ở bridge); sau khi sửa F5 (revision 4): 29 test, OK (skipped=1: symlink). Linux (Python 3.12): 29 OK. Xem mục "Bằng chứng kỹ thuật G5". |
| 10 | Thay Claude bằng provider khác không đổi importer | Đạt một phần — Owner chấp nhận ở G6 (2026-12-20) | **Đạt một phần** (theo quyết định G5) — Test D (Windows): importer nhận kết quả mang nhãn `local-ollama` không đổi code. Còn lại: exporter và `Prompt_Template.md` ghi cứng `claude-free-manual`; chưa có adapter thứ hai |

## Approval decisions
| Gate | Decision | Approver | Date | Scope/artifact reference | Notes |
|---|---|---|---|---|---|
| G0 Intake | DONE | Orchestrator | 2026-12-20 | Yêu cầu của Owner trong hội thoại | |
| G1 Task approval | APPROVED | Human Project Owner | 2026-12-20 | Task GDAF-20261220-0002: phạm vi, quyền P2 và 10 tiêu chí như phiếu (giữ nguyên) | Owner xác nhận trong hội thoại: đồng ý phạm vi nguyên văn; giữ cả 10 tiêu chí; chấp nhận rủi ro MEDIUM và quyền P2; yêu cầu ghi chú thêm về phụ thuộc P2 |
| G2 Execution authorization | APPROVED | Human Project Owner | 2026-12-20 | Provider: Claude (claude.ai, handoff thủ công); data class PROJECT, không SECRET/CONFIDENTIAL (repo GDAF + 2 file .docx Owner tải lên); lệnh trong sandbox của Claude: git clone, tạo .venv, cài PowerShell 7.4.6 từ GitHub releases, chạy unittest và script PowerShell; không Administrator | Owner xác nhận 3 mục trong hội thoại. Xác nhận hồi tố: gói đã được soạn trước khi có G1/G2 |
| G3 Import approval | APPROVED | Human Project Owner | 2026-12-20 | Revision 3, 16 file bàn giao, hash gói b59e91ddfc5b (xem P3_artifact_manifest.json); nguồn Claude (claude.ai, handoff thủ công); đích C:\GDAF cùng đường dẫn tương đối | Lịch sử: (1) gói hash c95c96e9bed1 — Owner chọn APPROVED nhưng yêu cầu đổi test, hash đổi nên không áp dụng; (2) gói e23e207edc20 — APPROVED, sau đó G4 = REVISION_REQUIRED; (3) gói b59e91ddfc5b (sửa F1, F4; 29 test; 0 kết quả quét secret) — Owner duyệt APPROVED. Mỗi lần phê duyệt chỉ áp dụng cho đúng hash của nó Revision 4 (2026-12-20): sửa F5 (1 dòng trong `tests/test_bridge.py`, SHA256 `00efd1b1c56e…`) và cập nhật hồ sơ; Owner APPROVED trong hội thoại. Hash gói theo manifest không tính được trong repo nên tham chiếu bằng SHA256 của file mã; phê duyệt chỉ áp dụng cho đúng nội dung này |
| G4 Review decision | APPROVED | Human Project Owner | 2026-12-20 | Revision 3, hash gói b59e91ddfc5b; hồ sơ GDAF-REV-P3-001 | Lần 1 (rev 2, hash e23e207edc20): REVISION_REQUIRED — F1 sửa, F2/F3 hạn chế, F4 sửa. Lần 2 (rev 3): Owner tự review có Claude hỗ trợ kỹ thuật (Claude là tác giả, không làm reviewer); xác nhận 7/7 mục checklist đạt; chấp nhận tiêu chí 9 và 10 xử lý ở G5/G6 và F2, F3 là hạn chế đã biết. Review approval không phải test approval Revision 4 (F5): Owner APPROVED trong hội thoại (Claude là tác giả, không làm reviewer); F2, F3 là hạn chế đã biết; ghi thêm F6 |
| G5 Test approval | APPROVED | Human Project Owner | 2026-12-20 | Kế hoạch test A, B, C, D trên revision 3 (hash b59e91ddfc5b) | Môi trường: Windows 11, Windows PowerShell 5.1, Python 3.11+ tại C:\GDAF; Owner tự chạy. A = Test-P3-ClaudeBridge.ps1 (mong đợi PASS, 29 test); B = Test-P1.5-GovernanceValidation.ps1 (mong đợi PASS, 0 failed, 0 warnings); C = chạy tay export→import→promote→verify-audit với examples\; D = nhập kết quả mang nhãn provider khác (local-ollama) qua importer không đổi. Tiêu chí 10: Owner chọn kiểm từng phần và ghi là đạt một phần (exporter/Prompt_Template vẫn ghi cứng nhãn claude-free-manual). Chạy trên bản làm việc, chưa commit |
| G6 Verification decision | APPROVED | Human Project Owner | 2026-12-20 | Bằng chứng G5 A–D trên Windows 11 (mục "Bằng chứng kỹ thuật G5"), revision 4 (`tests/test_bridge.py` SHA256 `00efd1b1c56e…`) | Owner xác nhận trong hội thoại: chấp nhận tiêu chí 10 đạt một phần (exporter và `Prompt_Template.md` ghi cứng nhãn `claude-free-manual`) và test symlink bị bỏ qua trên Windows (F6). Verification approval không phải integration approval (G7) |
| G7 Integration approval | APPROVED | Human Project Owner | 2026-12-20 | Merge commit `6791c70` (`origin/p3-claude-bridge` 81ecde5 vào `main` 2cf7407); 18 file P3 | Owner xác nhận: merge sạch, không xung đột; test sau merge PASS (29 test OK, 1 skip symlink) trên Windows PowerShell 5.1. Owner tự merge, AI không push/merge. Rollback: `git revert -m 1 6791c70` |
| G8 Closure | APPROVED | Human Project Owner | 2026-12-20 | Task GDAF-20261220-0002, Change GDAF-CHG-20261220-0002 | Đóng Task. State cuối: INTEGRATED. Việc nối P3 với P2 (3 điểm nối) chuyển sang Task riêng |

PENDING không phải approval.

## Bằng chứng kỹ thuật G5 (ghi lại từ kết quả Owner chạy; KHÔNG phải approval)
Môi trường: Windows 11, Windows PowerShell 5.1.26100.10248, Python 3.15.2, bản làm việc tại `C:\GDAF_Temp\GDAF` (branch `p3-claude-bridge`, commit ce85dfa; lần chạy sau có thêm sửa F5 chưa commit). Ngày 2026-12-20.

| Kế hoạch | Kết quả | Ghi chú |
|---|---|---|
| A — `Test-P3-ClaudeBridge.ps1` | Lần 1: 29 test, 4 FAIL, 1 skipped. Sau sửa F5: **29 test, OK (skipped=1)** | 4 test lỗi: `test_accept`, `test_rejects_go_to_rejected`, `test_promote_ok`, `test_human_reject`. Nguyên nhân: test so sánh đường dẫn chưa resolve (`%TEMP%` dạng 8.3 `DINHLO~1`, bridge resolve thành `DINH LOC`). Xác nhận bằng lệnh `Path(...).resolve()` trên máy Owner và tái hiện trên Linux bằng thư mục tạm qua symlink (bản cũ 4 FAIL, bản sửa OK). Test bỏ qua: `test_symlink_refused` (máy không tạo được symlink) |
| B — `Test-P1.5-GovernanceValidation.ps1` | **PASS** (57 check, 0 failed, 0 warnings) | Chạy 2 lần (trước và sau sửa F5), cùng kết quả |
| C — export → import → promote → verify-audit (root tạm, `examples\`) | **PASS** | Gói Prepared có `prompt.md` và `context_manifest.json`; promote sai hash bị từ chối và không có gì vào Review; promote đúng hash chuyển sang Review kèm `approval_G3.json`; `task_id` sai và đường dẫn `../` đều REJECT, không có file nào ghi ra ngoài; audit 7 mục, chuỗi hash nguyên vẹn. Hash gói `1393084aad01` trùng với lần chạy trên Linux |
| D — kết quả nhãn `local-ollama` | **PASS** | Importer nhận (VALIDATED) không đổi code; reject thủ công giữ bản gốc trong Rejected. Hash gói không phụ thuộc nhãn provider (chỉ phụ thuộc nội dung file) |

Quét import mạng/browser trong `gdaf_bridge`: sạch. Quét mẫu secret trong repo: sạch.

## Revision 4 (đã duyệt G3, G4; xác minh G6)
| Mục | Nội dung |
|---|---|
| Lý do | Finding F5 (xem `02_P3_Review_Record.md`): lỗi trong test, chỉ lộ trên Windows |
| Thay đổi mã | Một dòng trong `tests/test_bridge.py` (`self.root = Path(self.tmp.name).resolve()`); không đổi hành vi của `gdaf_bridge`, không đổi `config.py` |
| Thay đổi tài liệu | Phiếu Task này và hồ sơ review (ghi bằng chứng G5, thêm F5) |
| Ảnh hưởng gate | Nội dung gói đã duyệt ở revision 3 (hash `b59e91ddfc5b`) thay đổi. Owner duyệt **G3 và G4 cho revision 4** (2026-12-20, trong hội thoại); tham chiếu bằng SHA256 `tests/test_bridge.py` = `00efd1b1c56e…` |
| G6 / G7 / G8 | G6: APPROVED (2026-12-20). G7 và G8: PENDING (sau khi Owner commit/push) |

## Đánh số lại Task ID (cập nhật khi áp lên `main` 2cf7407)
Task ID `GDAF-20261220-0001` và Change ID `GDAF-CHG-20261220-0001` đã được Task P2 sử dụng và đóng (INTEGRATED, commit 35828ed); công cụ P2 cấp ID mới bằng cách quét các phiếu `*Task_Record*.md`. Để ID là duy nhất, Task P3 được đánh số lại thành **`GDAF-20261220-0002` / `GDAF-CHG-20261220-0002`**.
- Các phê duyệt G1–G5 dưới đây được Owner đưa ra khi Task còn mang ID `…-0001`; nội dung gói không đổi, chỉ đổi nhãn ID trong phiếu, ví dụ và test.
- **Owner xác nhận việc đánh số lại này: XÁC NHẬN dùng `GDAF-20261220-0002` / `GDAF-CHG-20261220-0002` (2026-12-20, trong hội thoại).** Nhánh `p4-review-sandbox` vẫn đề xuất `…-0001` (đã bị P2 dùng): P4 cần được đánh số lại riêng trước khi gộp; việc này không thuộc phạm vi P3.

## Ghi chú phụ thuộc P2 (theo quyết định G1)
P3 chạy độc lập bằng `task.json` tối thiểu và audit log riêng. (Cập nhật: P2 đã hoàn thành và gộp vào `main`; bảng điểm lệch nằm trong README của connector — định dạng task, audit, prompt và kết quả của P3 chưa tuân theo P2.) Khi tích hợp, phải thay 3 điểm nối (đọc Task record, audit log chung, chuyển Task State) và chạy lại `Test-P3-ClaudeBridge.ps1`. Cho đến lúc đó, P3 không được coi là đã tích hợp với P2.

## Hạn chế đã biết
- (F2) Danh sách thư mục loại khỏi ngữ cảnh so khớp phân biệt hoa thường; Windows không phân biệt. Chưa kiểm chứng trên Windows.
- (F3) `.py` nằm trong danh sách đuôi file cho phép dù dự án chính dùng Godot (`.gd`).
- Bộ quét secret dựa trên mẫu (regex): có thể bỏ sót và có thể báo nhầm (ví dụ biến tên `token`/`password` gán chuỗi dài). Báo nhầm → từ chối và yêu cầu Claude viết lại; không có cơ chế bỏ qua.
- Chuỗi hash của audit log phát hiện sửa/xóa nhưng không chống được việc ai đó xóa toàn bộ log hoặc tính lại cả chuỗi.
- Không có khóa tệp khi nhiều tiến trình cùng ghi audit log.
- Danh sách đuôi file cho phép được chọn theo dự án Godot; dự án khác cần Owner phê duyệt thay đổi `config.py`.
- (F6) `test_symlink_refused` bị bỏ qua trên Windows khi máy không cho tạo symlink; chưa có bằng chứng Windows cho việc từ chối symlink (đã có trên Linux).

## Version history
| Version | Date | Change |
|---|---|---|
| 0.1.0 | 2026-12-20 | Tạo phiếu Task; bằng chứng kỹ thuật của AI; các gate PENDING |
| 0.2.0 | 2026-12-20 | Owner duyệt G1 (APPROVED); thêm ghi chú phụ thuộc P2; G2–G8 vẫn PENDING |
| 0.3.0 | 2026-12-20 | Owner duyệt G2 (APPROVED, hồi tố); G3–G8 vẫn PENDING |
| 0.3.1 | 2026-12-20 | Theo yêu cầu Owner (G3): sửa fixture trong tests/test_bridge.py để không bị quét secret báo nhầm; hash gói đổi; G3 chờ xác nhận lại |
| 0.4.0 | 2026-12-20 | Owner duyệt G3 (APPROVED) cho gói hash e23e207edc20; G4–G8 vẫn PENDING |
| 0.5.0 | 2026-12-20 | G4 = REVISION_REQUIRED (GDAF-REV-P3-001); sửa F1; ghi F2, F3 là hạn chế đã biết; F4 chờ quyết định |
| 0.6.0 | 2026-12-20 | Revision 3: sửa F1 (kiểm tra ID) và F4 (BOM/UTF-16), 29 test; chờ G3 và G4 lại |
| 0.7.0 | 2026-12-20 | Owner duyệt G3 (APPROVED) cho revision 3, hash b59e91ddfc5b; chờ G4 lại |
| 0.8.0 | 2026-12-20 | Owner duyệt G4 (APPROVED) cho revision 3; chờ G5 |
| 0.9.0 | 2026-12-20 | Owner duyệt G5 (APPROVED) kế hoạch test A–D; chờ kết quả test và G6 |
| 0.10.0 | 2026-12-20 | Áp lên `main` 2cf7407 (đã có P2): đánh số lại Task/Change ID 0001→0002 do trùng P2; cập nhật README connector (điểm lệch với P2); chờ Owner xác nhận đánh số lại |
| 0.11.0 | 2026-12-20 | Ghi bằng chứng kỹ thuật G5 (A, B, C, D) từ kết quả Owner chạy trên Windows; cập nhật bằng chứng tiêu chí 9 và 10; thêm hạn chế F6; đề xuất revision 4 (sửa F5). Không đổi trạng thái gate nào; G6–G8 vẫn PENDING |
| 0.12.0 | 2026-12-20 | Ghi quyết định của Owner trong hội thoại: G3 và G4 cho revision 4 APPROVED; G6 APPROVED (VERIFIED, chấp nhận tiêu chí 10 đạt một phần); xác nhận đánh số lại 0002; điền cột kết quả tiêu chí 1–10. G7 và G8 vẫn PENDING (sau commit/push của Owner) |
