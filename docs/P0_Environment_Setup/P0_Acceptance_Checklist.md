# P0 — Acceptance Checklist

Điền trạng thái sau khi chạy script trên máy Windows 11.

| ID | Tiêu chí | PASS khi |
|---|---|---|
| P0-01 | Windows | Xác nhận Windows 11 bằng `winver` |
| P0-02 | Python | `python --version` hoặc `py --version` cho thấy 3.11+ |
| P0-03 | Git | `git --version` chạy thành công |
| P0-04 | VS Code | `code --version` chạy thành công hoặc xác nhận executable và đường dẫn đã hoạt động |
| P0-05 | Godot | `godot --version` chạy thành công hoặc xác nhận mở được Godot 4.x và ghi nhận đường dẫn |
| P0-06 | GDAF root | Thư mục gốc đã tạo đúng đường dẫn |
| P0-07 | Folder tree | Tất cả thư mục trong README đã tồn tại |
| P0-08 | Python venv | `.venv` tồn tại và `.\.venv\Scripts\python.exe --version` chạy được |
| P0-09 | Safety | Không lưu secret/token trong thư mục dự án; không bật quyền Administrator mặc định |
| P0-10 | Verification | Script kiểm tra không còn FAIL ở tiêu chí bắt buộc |

Ollama là OPTIONAL ở P0, không phải điều kiện chặn.

## Quy tắc quyết định

- **PASS:** P0-01 đến P0-10 đạt. Có thể chuyển P1.
- **BLOCKED:** Thiếu quyền cài đặt, thiếu dung lượng hoặc lỗi môi trường chưa xử lý.
- **FAIL:** Một hay nhiều tiêu chí bắt buộc không đạt.

Chỉ người dùng xác nhận kết quả mới được coi là cổng P0 đã đóng. Script không tự phê duyệt hoặc tự chuyển giai đoạn.
