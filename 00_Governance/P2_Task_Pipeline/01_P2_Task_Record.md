# P2 Task Record — Task Pipeline (Task schema, prompt template, manifest, queue, audit log)

| Field | Value |
|---|---|
| Task ID | GDAF-20261220-0001 |
| Change ID | GDAF-CHG-20261220-0001 |
| Title | P2 — Task Pipeline |
| Project | GDAF (framework) |
| Task type / Change class | CODE (script PowerShell ghi vào 03_Task_Manager; không đụng Governance) |
| Requester / Owner | Human Project Owner |
| Agent / Provider | Technical Architect + Gameplay Programmer logic / Claude qua hội thoại claude.ai (handoff thủ công) |
| Permission level | P2 (thiết kế, đề xuất); mã giao dạng file để Owner import (P4) |
| Data class | PROJECT (không chứa SECRET) |
| Risk | MEDIUM (công cụ ghi nhận phê duyệt và audit; lỗi logic làm giảm độ tin cậy của kiểm soát) |
| Status | INTEGRATED — đóng bởi Human Project Owner (G8, 2026-12-20); commit `35828ed` trên `main` |
| Date | 2026-12-20 |

> Phiếu này được tạo tay (bootstrap) vì công cụ P2 chưa tồn tại lúc đề xuất. Từ Task sau, dùng `New-GDAFTask.ps1`; ID `GDAF-20261220-0001` được công cụ tự nhận diện là đã dùng.

## Objective
Cung cấp lớp hạ tầng Task cho GDAF: bản ghi Task có schema, hàng đợi Task, máy trạng thái WF-002 có kiểm soát gate WF-004, manifest ngữ cảnh theo CC-003/GOV-004, nhật ký audit chống chỉnh sửa có thể phát hiện, và mẫu prompt. Tất cả bằng Windows PowerShell 5.1.

## Scope
- In: `scripts\lib\GDAF.Core.ps1`; `New-GDAFTask`, `Get-GDAFTask`, `Set-GDAFTaskGate`, `Set-GDAFTaskState`, `Set-GDAFTaskPause`, `New-GDAFManifest`, `Close-GDAFTask`; `Test-P2-TaskPipeline.ps1`; `02_AI_Framework\Templates\Task_Record_Schema.md`, `Prompt_Template.md`; `docs\P2_Task_Pipeline\README_P2.md`.
- Out: xuất prompt, nhập kết quả, validator artifact (P3/P4); gọi bất kỳ AI/dịch vụ nào; tự động hóa giao diện Claude; chạy git; sửa Governance P1.x; Python/SQLite; quyền Administrator.

## Acceptance criteria
| # | Tiêu chí | Kết quả (Owner điền) | Bằng chứng |
|---|---|---|---|
| 1 | Chạy được trên Windows PowerShell 5.1, không lỗi cú pháp | PASS | Owner chạy trên Windows PowerShell 5.1 ngày 2026-12-20: không lỗi cú pháp, 112 kiểm tra chạy hết |
| 2 | `Test-P2-TaskPipeline.ps1` PASS trên máy Owner | PASS | Lần chạy đầu của Owner: 111 PASS, 1 FAIL (mẫu so khớp của test quá hẹp, đã sửa bằng bản vá 0002); lần chạy sau khi sửa: `[RESULT] PASS (112 checks, 0 failed, 1 skipped)`; bước symlink SKIP vì Windows cần Developer Mode/Administrator |
| 3 | Công cụ chặn đúng các vi phạm: nhảy state, thiếu gate, AI tự duyệt, path traversal, secret, context đổi sau G2 | PASS | 57 kiểm thử âm trong `Test-P2-TaskPipeline.ps1` (kết quả AI chạy, Owner chấp nhận 2026-12-20) |
| 4 | Audit phát hiện sửa/xóa sự kiện và sửa tay state | PASS | Mục 2.6 của test: sửa sự kiện, xóa sự kiện cuối, sửa state đều bị phát hiện |
| 5 | Các script P1.1–P1.5 vẫn PASS sau khi thêm P2 | PASS | P1.1–P1.4 PASS; P1.5 PASS 57 kiểm tra, 0 lỗi, 0 cảnh báo (bản sao repo đã gộp P2) |
| 6 | README_P2 đủ để Owner cài và chạy một Task mẫu từ PROPOSED đến VERIFIED | PASS (theo test tự động) | Vòng đời đầy đủ PROPOSED→INTEGRATED→TASK_CLOSED được test mô phỏng; Owner chưa tự làm theo README |

## Approval decisions
| Gate | Decision | Approver | Date | Scope/artifact reference | Notes |
|---|---|---|---|---|---|
| G0 Intake | DONE | Orchestrator | 2026-12-20 | Yêu cầu "làm tiếp P2" trong hội thoại | |
| G1 Task approval | APPROVED | Human Project Owner | 2026-12-20 | Task GDAF-20261220-0001, phạm vi như trên | Owner trả lời "Đồng ý" trong hội thoại |
| G2 Execution authorization | APPROVED | Human Project Owner | 2026-12-20 | Provider: Claude (claude.ai, handoff thủ công); data class PROJECT; không SECRET | Cùng quyết định "G1–G6" của Owner |
| G3 Import approval | APPROVED | Human Project Owner | 2026-12-20 | Gói GDAF_P2_TaskPipeline.zip (13 file: 9 script, 2 mẫu, 1 README, 1 phiếu Task) | Chép/áp dụng vào repo qua patch do Owner thực hiện |
| G4 Review decision | APPROVED | Human Project Owner | 2026-12-20 | Mã, mẫu, README, kết quả test | Không có finding BLOCKER/MAJOR; 4 điểm Governance mở chuyển sang Task GOV riêng |
| G5 Test approval | APPROVED | Human Project Owner | 2026-12-20 | Chạy toàn bộ P1.1–P1.5 và P2 trên bản sao repo gộp | Owner chấp nhận test do AI chạy trên PS 7.4.6 làm cơ sở ban đầu; sau đó Owner tự chạy trên PS 5.1 (xem tiêu chí 2) |
| G6 Verification decision | APPROVED | Human Project Owner | 2026-12-20 | Tiêu chí 3–6 PASS; tiêu chí 1–2 chấp nhận có điều kiện | Điều kiện (Owner chạy test trên PS 5.1) đã đóng 2026-12-20: `Test-P2` PASS 112/0/1 skip; `Test-P1.5` PASS 57 kiểm tra, 0 lỗi, 0 cảnh báo |
| G7 Integration approval | APPROVED | Human Project Owner | 2026-12-20 | Commit `35828ed` (`ff0b626..35828ed`) trên nhánh `main` của GitHub `locpro1504-svg/GDAF`; 13 file P2 | Owner tự áp patch 0001–0003 và tự `git push`; AI không push/merge. Rollback: `git revert 35828ed` |
| G8 Closure | APPROVED | Human Project Owner | 2026-12-20 | Task GDAF-20261220-0001, Change GDAF-CHG-20261220-0001 | Đóng Task. State cuối: INTEGRATED. Việc còn lại chuyển sang Task GOV riêng và P3 |

PENDING không phải approval. Mỗi approval chỉ áp dụng cho Task, scope và artifact nêu trong dòng đó.

## Điểm Governance còn mở — Owner chọn: tạo Task GOV riêng, không sửa trong Task này
1. **G7 = N/A và đóng Task:** WF-002/004 chỉ cho G8 sau INTEGRATED hoặc CANCELLED. Phiếu P1.5 đóng Task ở VERIFIED. Công cụ P2 làm đúng tài liệu nên Task không có đích tích hợp phải đi VERIFIED → INTEGRATED. Cần Owner làm rõ WF-004 hoặc chấp nhận quy ước.
2. **VALIDATED → FAILED_VALIDATION:** WF-002 ghi chuỗi này, nhưng state VALIDATED nghĩa là "qua kiểm tra". Công cụ cho phép cả IMPORTED → FAILED_VALIDATION (hợp lý) và VALIDATED → FAILED_VALIDATION (đúng chữ). Nên làm rõ ở WF-002.
3. **Tiền tố `GDAF-TPL-NNN`** cho biểu mẫu chưa có trong quy ước GOV-001 §6.
4. **CONFIDENTIAL:** công cụ chặn gửi ra Provider ngoài (chỉ Local_AI), chặt hơn GOV-004 §4 (cho phép nếu có phê duyệt riêng). Nếu muốn cơ chế ngoại lệ, cần quy trình riêng.

## Technical evidence (do AI chuẩn bị — không phải Human Approval)
- Chạy thử trên PowerShell 7.4.6 (Linux): `Test-P2-TaskPipeline.ps1` PASS 113/113 kiểm tra, trong đó phần lớn là kiểm thử âm.
- **Owner đã chạy trên Windows PowerShell 5.1 (2026-12-20):** `Test-P2` PASS 112 kiểm tra, 0 lỗi, 1 SKIP (symlink); `Test-P1.5` PASS 57/57. Lần chạy đầu có 1 FAIL do mẫu so khớp của test (Windows báo "drive-letter path", Linux báo "absolute path"); công cụ vẫn từ chối đúng. Đã sửa trong cùng commit. Đã tránh cú pháp chỉ có ở PS 7 (kiểm tra tĩnh trong script), nhưng Owner cần chạy để xác nhận (tiêu chí 1–2).
- Chạy thử công cụ trên bản sao repo thật: tạo Task, build manifest trên toàn bộ `00_Governance` (18 file, 0 báo nhầm secret); `Test-P1.4` vẫn PASS.
- Lỗi phát hiện và sửa trong lúc kiểm thử: thư mục loại trừ (`.git`, `node_modules`) bị quét khi được chỉ định trực tiếp; đã sửa và thêm kiểm tra.

## Version history
| Version | Date | Change |
|---|---|---|
| 0.1.0 | 2026-12-20 | Tạo phiếu Task P2; G0 DONE; chờ G1 |
| 0.2.0 | 2026-12-20 | Owner duyệt G1–G6 trong hội thoại (AI chỉ ghi lại quyết định); ghi kết quả nghiệm thu; 4 điểm Governance chuyển Task GOV riêng; G7–G8 PENDING |
| 0.3.0 | 2026-12-20 | Owner chạy test trên Windows PowerShell 5.1: tiêu chí 1–2 PASS, điều kiện G6 đã đóng; G7–G8 vẫn PENDING |
| 0.4.0 | 2026-12-20 | Owner push commit 35828ed lên main; Owner duyệt G7 và G8 trong hội thoại (AI chỉ ghi lại); Task INTEGRATED và đóng |

## Ghi chú về quy trình
Quyết định G1–G6 là của Human Project Owner, đưa ra bằng lựa chọn trong hội thoại sau khi AI báo cáo kết quả test; AI chỉ ghi lại vào phiếu, không tự phê duyệt (GDAF-GOV-002). AI không push và không merge vào main; việc áp patch và push do Owner thực hiện (G7). Đã xác nhận phía GitHub: `main` = `35828ed` ngay trên `ff0b626`.
