# GDAF P4 - Review & Sandbox

Phiên bản 0.2.0 · Python 3.11+ (chỉ stdlib) · Windows 11 / PowerShell 5.1 · Task GDAF-20261220-0003

P4 kiểm tra lại gói mà **P3** đã đưa vào `04_Workspace\Review\<Task>\<import_id>\` (sau G3 của con người), đọc bản ghi Task của
**P2** (`03_Task_Manager\<Task>\task.json`), so với baseline, sinh diff và báo cáo. Mục tiêu (báo cáo Claude Bridge, P4):
**không thể ghi nhầm vào main**. P4 chỉ ghi vào `04_Workspace\Review`, `Rejected`, `05_Sandbox`, `07_Logs`; nó không có lệnh nào
áp patch vào dự án (đó là G7 của con người).

## Vị trí trong quy trình

| # | Ai | Việc | Công cụ |
|---|---|---|---|
| 1 | P2 | Tạo Task, G1, G2, state HANDED_OFF | `scripts\*.ps1` |
| 2 | P3 | Xuất prompt; bạn tự gửi Claude; nhập kết quả (cách ly ở `Incoming`) | `gdaf_bridge` |
| 3 | P3 | **promote** = G3 của người, chuyển sang `Review\<Task>\<import_id>\` kèm `approval_G3.json` | `gdaf_bridge` |
| 4 | P2 | Ghi G3, chuyển state **IMPORTED** | `Set-GDAFTaskGate`, `Set-GDAFTaskState` |
| 5 | **P4** | **validate** (lệnh dưới) | `python -m gdaf_p4` |
| 6 | P2 | State VALIDATED (`-ValidationRef`) rồi REVIEW_REQUIRED (P4 in sẵn lệnh) | `Set-GDAFTaskState` |
| 7 | Bạn | Đọc `p4_report.md`, `p4_diff\`, quyết định G4/G5... | - |

P4 **không tự đổi state** và không ghi vào `03_Task_Manager` (vùng bảo vệ). Nó in ra đúng lệnh P2 bạn cần chạy tiếp.

## Lệnh

```powershell
cd C:\GDAF\02_AI_Framework\Review_Sandbox
python -m gdaf_p4 --root C:\GDAF validate --task GDAF-20261220-0003 --import-id imp-20261220T010203Z-abcd1234
python -m gdaf_p4 --root C:\GDAF validate --task ... --import-id ... --baseline D:\snapshot --scope scripts/ --scope data/items.json
python -m gdaf_p4 --root C:\GDAF init-sandbox --task GDAF-20261220-0003
```
- `--baseline` mặc định lấy `context.project_root` của P2 (`<gdaf-root>` nghĩa là chính `C:\GDAF`). Baseline chỉ được **đọc**.
- `--scope` mặc định lấy `scope_in` của P2 task.json. Không có scope hoặc baseline thì kết quả là **BLOCKED**.
- Mã thoát: `0` PASS · `1` FAILED · `2` BLOCKED.

## P4 kiểm tra gì (làm lại độc lập, vì không tin lớp trước)

| Nhóm | Kiểm tra |
|---|---|
| Bố cục | Chỉ các mục P3 tạo ra; không symlink/junction |
| Manifest | schema 1, status VALIDATED, task_id/import_id khớp, `package_sha256` tính lại đúng công thức của P3, `raw_result.txt` khớp `raw_sha256` |
| G3 | `approval_G3.json`: APPROVED, người duyệt không giống AI/agent, gắn đúng `package_sha256`, đúng Task/import |
| File | Thiếu/thừa, size, SHA-256, đường dẫn (tuyệt đối, `..`, ổ đĩa, `:`, tên thiết bị Windows, thư mục ẩn), đuôi cho phép và tên nhạy cảm (giống P3), NUL, secret (không in giá trị), giới hạn kích thước |
| P2 | Nếu có `task.json`: `id` khớp, chưa đóng, state phải là **IMPORTED** (sai state = BLOCKED) |
| Baseline | Mỗi file là `added` hoặc `modified`; sinh diff; baseline nhị phân bị từ chối |

Kết quả: PASS thì giữ trong Review kèm `p4_report.json/.md` và `p4_diff\`. FAILED thì ghi báo cáo rồi chuyển cả thư mục sang
`Rejected\<Task>\<import_id>` (hậu tố `-p4-N` nếu trùng tên). BLOCKED thì không thay đổi gì. Log: `07_Logs\p4_audit.jsonl`
(chuỗi SHA-256, chỉ metadata, không có nội dung file).

## Kiểm thử

```powershell
.\scripts\Test-P4-ReviewSandbox.ps1     # unit test (41 test; thêm 3 test tích hợp khi nhánh P3 có trong cây thư mục)
.\scripts\Smoke-P4.ps1                  # end-to-end qua dòng lệnh thật, chỉ dùng thư mục tạm
```

## Giới hạn đã biết
1. **P3 chưa ráp với P2** (xem README của connector): P3 không tự đổi state, nên bước 4 và 6 là thao tác tay của bạn.
2. Chính sách file (đuôi, tên, secret) là bản sao quy tắc của P3 vì P3 chưa được gộp vào `main`. Khi P3 đổi `config.py`/`safety.py`, P4 phải đổi theo (tests có `test_name_rules_match_p3` để nhắc).
3. Baseline phải là snapshot **đã duyệt**; nếu dùng thư mục làm việc đang bị sửa thì diff chỉ phản ánh thời điểm chạy.
4. P2 `scope_in` là văn bản tự do; chỉ các mục giống đường dẫn mới dùng được. Mục lạ khiến file bị coi là ngoài scope (an toàn: từ chối). Nên truyền `--scope` rõ ràng.
5. Công cụ là **kiểm soát quy trình**, không phải rào chắn bảo mật: người có quyền ghi tệp vẫn sửa được tệp. Lịch sử Git là lớp bảo vệ cuối.
6. Không phát hiện được mã độc hại về mặt ngữ nghĩa; quét secret dựa trên mẫu nên có thể sót hoặc báo nhầm. Người review vẫn phải đọc diff.
7. File nhị phân (png, wav...) bị từ chối giống P3; muốn nhận phải đổi policy qua change control.
8. Gốc GDAF không được là symlink/junction.
