# Hướng dẫn Handoff thủ công với Claude Free (P3)

Nguyên tắc: **bạn** là người thao tác với claude.ai. GDAF không đăng nhập, không gửi, không đọc trang Claude (GDAF-GOV-002 §6). Mỗi bước có Task ID.

## Quy trình 7 bước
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
`python -m gdaf_bridge verify-audit` — kiểm tra chuỗi hash của `07_Logs\audit.jsonl` (phát hiện sửa/xóa dòng).
