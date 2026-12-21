# Hướng dẫn Handoff thủ công với Claude Free (P3)

Nguyên tắc: **bạn** là người thao tác với claude.ai. GDAF không đăng nhập, không gửi, không đọc trang Claude (GDAF-GOV-002 §6). Mỗi bước có Task ID.

## Quy trình khi Task có hồ sơ P2 (khuyên dùng)
Công cụ P2 do bạn chạy (cần gõ xác nhận), P3 chỉ đọc hồ sơ P2. Mỗi bước dưới đây chỉ chạy khi bước trước đã xong.
1. P2: `New-GDAFTask.ps1` → G1 (`Set-GDAFTaskGate`) → `Set-GDAFTaskState -To APPROVED` → `New-GDAFManifest.ps1` (liệt kê file ngữ cảnh) → `-To PREPARED` → G2 → `-To HANDED_OFF`.
2. P3 xuất prompt (state phải là `HANDED_OFF`):
   ```powershell
   cd C:\GDAF\02_AI_Framework\AI_Connectors\Claude
   python -m gdaf_bridge export --task-id <TaskID>
   ```
3. Bạn tự mở claude.ai, dán `prompt.md`, lưu câu trả lời ở dạng UTF-8 rồi: `python -m gdaf_bridge import --task-id <TaskID> --file result.txt`.
4. Đọc kỹ file trong `Incoming`, rồi `python -m gdaf_bridge promote --task-id <TaskID> --import-id <import_id> --approver "Tên bạn" --confirm <12 ký tự hash>`.
5. P3 in ra hai lệnh P2 để bạn chạy: `Set-GDAFTaskGate -Gate G3 ...` và `Set-GDAFTaskState -To IMPORTED`; sau đó P4 validate.
6. Nhật ký: `python -m gdaf_bridge verify-audit --task-id <TaskID>`.

Nếu P3 báo state không phải `HANDED_OFF`, hoặc file ngữ cảnh đã đổi so với manifest, hãy làm lại bước tương ứng bên P2 (build manifest mới thì phải ghi lại G2). Các bước 1–7 dưới đây là chế độ độc lập cho Task **không** có hồ sơ P2.

## Quy trình 7 bước (chế độ độc lập, không có hồ sơ P2)
1. **Tạo Task**: tạo file `task.json` (xem `examples/task.example.json`). `data_class` phải là PUBLIC hoặc PROJECT; `permission_level` tối đa P3; `allowed_paths` là thư mục/file Claude được phép trả về.
2. **Duyệt G1** (Owner ghi nhận trong phiếu Task).
3. **Xuất prompt**:
   ```powershell
   cd C:\GDAF\02_AI_Framework\AI_Connectors\Claude
   python -m gdaf_bridge export --task C:\path\task.json --context 02_Game_Design\file1.md 01_Project_Knowledge\file2.md
   ```
   Kết quả: `04_Workspace\Prepared\<TaskID>\vNNN\prompt.md` + `context_manifest.json`. Lệnh từ chối nếu context chứa secret, `.env`, file thực thi, file ngoài GDAF, hoặc dữ liệu CONFIDENTIAL/SECRET.
4. **Duyệt G2** (cho phép gửi ra Provider ngoài) rồi **tự mở claude.ai**, dán toàn bộ `prompt.md`, gửi.
5. **Sao chép câu trả lời** của Claude (đúng một khối `GDAF-RESULT v1`) và lưu vào file, ví dụ `result.txt`. **Lưu ở dạng UTF-8** (Notepad: *Save as → Encoding: UTF-8*). File UTF-8 có BOM được chấp nhận; file UTF-16 (ví dụ tạo bằng `>` hoặc `Out-File` của PowerShell 5.1) bị từ chối kèm thông báo rõ — dùng `Set-Content -Encoding UTF8` thay thế. Nếu Claude trả lời sai định dạng, nhắn lại: *"Hãy trả lời lại đúng định dạng GDAF-RESULT v1, không thêm lời dẫn."*
6. **Nhập kết quả**:
   ```powershell
   python -m gdaf_bridge import --task C:\path\task.json --file C:\path\result.txt
   ```
   - `[VALIDATED]`: file nằm ở `04_Workspace\Incoming\<TaskID>\<import_id>\files\`. Đọc kỹ từng file.
   - `[REJECT]`: toàn bộ bị cách ly ở `04_Workspace\Rejected\`; không dùng lại. Sửa prompt/nhắn Claude làm lại.
7. **Duyệt G3** (quyết định của người, gắn với đúng gói này):
   ```powershell
   python -m gdaf_bridge promote --task-id <TaskID> --import-id <import_id> --approver "Tên bạn" --confirm <12 ký tự hash in ra ở bước 6>
   ```
   Gói chuyển sang `04_Workspace\Review\`. Từ đây quy trình review/test/tích hợp (G4–G7) theo GDAF-WF-004. **Công cụ này không bao giờ ghi vào dự án chính.**

Từ chối thủ công: `python -m gdaf_bridge reject --task-id ... --import-id ... --approver ... --reason "..."`.

## Khi Claude Free hết hạn mức
Giữ nguyên `prompt.md`; quay lại gửi sau (pause/resume theo GDAF-WF-003). Không dùng nhiều tài khoản, không né giới hạn.

## Kiểm tra nhật ký
`python -m gdaf_bridge verify-audit` — kiểm tra chuỗi hash của `07_Logs\audit.jsonl` (chế độ độc lập); thêm `--task-id <ID>` để kiểm tra `bridge_audit.jsonl` của Task P2 (phát hiện sửa/xóa dòng).
