# Task Record - Toolset optimization (hardening, tests, CI)

| Field | Value |
|---|---|
| Task ID | Chưa tạo (Owner chạy `New-GDAFTask.ps1`; xem "Điểm cần Owner quyết định" mục 1) |
| Change ID | Chưa tạo |
| Agent / Provider | AI / Claude (thủ công, giao patch qua hội thoại; chế độ REVIEW) |
| Branch | `optimize-toolset` (2 commit từ `main` tại `dea3aac`) |
| Status | Chờ Owner: G7 (merge) và G8 (đóng) còn PENDING |

## Mục tiêu
Tối ưu bộ công cụ P2-P6 hiện có: vá điểm yếu kiểm tra ID/hash và người duyệt, tăng độ phủ test, thêm một lệnh chạy toàn bộ test và CI. Không thêm tính năng mới.

## Scope in
- `02_AI_Framework/AI_Connectors/Claude/gdaf_bridge/` (cli, config, exporter, importer) và `tests/`
- `02_AI_Framework/Review_Sandbox/gdaf_p4/` (contract, policy, validate) và `tests/`
- `02_AI_Framework/Verification/gdaf_p5/verify.py` và `tests/`
- `scripts/lib/GDAF.Core.ps1` (một dòng: danh sách tên trong `Assert-GdafHumanName`)
- `scripts/run_all_tests.py`, `.github/workflows/ci.yml`, `README.md`, tài liệu này

## Thay đổi chạm vào mã đã duyệt
| # | Thay đổi | Lý do |
|---|---|---|
| 1 | ID/hash dùng `fullmatch` thay `match` (P4 contract, validate; P5 verify; P3 exporter) | `$` khớp cả trước ký tự xuống dòng cuối; importer và p2link đã dùng `fullmatch` |
| 2 | P3 `promote`/`reject` từ chối tên người duyệt kiểu AI (`config.FORBIDDEN_APPROVER_RE`) | Trước đây chỉ P4 chặn, sau khi gói đã sang Review |
| 3 | Danh sách tên của P2, P3, P4 thống nhất (thêm `llm`, `assistant` vào P2; thêm `gemini`, `copilot`, `ollama`, `qwen`, `gdaf-tool`, `system` vào P4) | Ba nơi lệch nhau; test mới yêu cầu ba danh sách bằng nhau |

Phần còn lại là dọn lint (E4,E7,E9,F), không đổi hành vi.

## Bằng chứng kỹ thuật
AI (Linux, Python 3.12): 222 test đạt trước khi sửa P2; độ phủ P3/P4/P5 từ 91/87/81% lên 93/93/93%; hoàn nguyên `fullmatch` thì 4 test mới fail, thay lại thì đạt; xóa `llm` khỏi P2 thì test đối chiếu fail.

Owner (Windows PowerShell 5.1, Python 3.15.2, 2026-12-21):
- `python scripts\run_all_tests.py --lint`: 223 test đạt, lint sạch.
- Kiểm tra tên: `Claude` bị chặn, `Dinh Loc` không bị chặn. `Assert-GdafHumanName`: `Assistant` bị chặn, `Dinh Loc` qua.
- `smoke_real.py`: 3/3 ca đúng kỳ vọng (gdlint 4.8.0, Godot 4.8).
- `Test-P2-TaskPipeline` 112 kiểm tra (1 bỏ qua), `Test-P3-ClaudeBridge` 83 test (1 bỏ qua), `Test-P3-P2Link` 23, `Test-P4-ReviewSandbox` 82 test (2 bỏ qua), `Test-P5-Verification` 28, `Test-P5P6-Contract` 11 test, `Test-P6-Pilot` PASS, `Test-P1.5-GovernanceValidation` 57: tất cả `exit 0`.

## Gate
| Gate | Quyết định | Người duyệt | Ngày | Phạm vi |
|---|---|---|---|---|
| G1 Task approval | APPROVED | Owner locpro1504-svg | 2026-12-21 | Việc tối ưu bộ công cụ theo yêu cầu trong hội thoại |
| G2 - G6 | PENDING | | | |
| G7 Integration approval | PENDING | | | |
| G8 Closure | PENDING | | | |

PENDING không phải approval. Mỗi approval chỉ áp dụng cho Task, scope và artifact nêu trên.

## Ghi nhận trong hội thoại (không phải gate)
Owner đã nêu trong hội thoại: chấp nhận hai thay đổi (`fullmatch`; chặn tên AI ở P3), yêu cầu hoàn thiện phần còn lại (gồm khớp danh sách của P2), và giữ nguyên các dòng cảnh báo "not human approval". Owner chưa chọn duyệt G4 hoặc G6 trong phiếu này, nên chúng không được ghi thành gate. AI chỉ ghi lại lời Owner, không tự ghi thay.

## Điểm cần Owner quyết định
1. Chưa có Task/Change ID thật. Gate thật được ghi trong `03_Task_Manager/<TaskId>/task.json` bằng `Set-GDAFTaskGate.ps1` (cần terminal tương tác của người).
2. Thay đổi mã đã duyệt (P2-P5) cần được xem là một Change theo `GDAF-CC-001`.
3. `ci.yml` chưa chạy trên GitHub; Python 3.11 chưa kiểm. Push file workflow cần token có quyền `workflow`.
4. `Test-P5-Verification` in `gdformat exit 1` ở bước 5 (kỳ vọng `FAILED`). Owner đã chạy lại trên `main` (2026-12-21) và `main` cũng in đúng dòng đó, nên không do thay đổi này. Nguyên nhân: file mẫu của test (`func add_item(): pass` trên một dòng) không đúng định dạng gdformat; AI đã tái hiện bằng gdtoolkit. Không sửa trong phiếu này.
5. Test symlink bị bỏ qua trên Windows (cần Developer Mode); chỉ được kiểm trên Linux/CI.
6. Hai Task GDAF-20261221-0001 (P5) và -0002 (P6) vẫn APPROVED, ngoài phạm vi phiếu này.

Technical PASS không phải approval. Owner quyết định trong task record của P2.

## Lịch sử
| Version | Date | Change |
|---|---|---|
| 0.1.0 | 2026-12-21 | Tạo phiếu; G1 APPROVED theo lời Owner (locpro1504-svg) trong hội thoại; G2-G8 PENDING |
| 0.1.1 | 2026-12-21 | Mục 4: đã so sánh với `main`, lỗi `gdformat` có từ trước |
