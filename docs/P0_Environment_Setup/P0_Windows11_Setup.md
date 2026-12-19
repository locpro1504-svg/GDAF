# P0 — Hướng dẫn chuẩn bị môi trường Windows 11

## 1. Mục tiêu và giả định

Mục tiêu là tạo môi trường phát triển GDAF trên Windows 11. Cấu hình máy mục tiêu đã xác định: Intel i5-12450H, RAM 16 GB, RTX 2050 4 GB và ổ trống khoảng 50–100 GB.

GDAF giai đoạn đầu dùng Python standard library và SQLite. Không cần Docker, WSL, CUDA hoặc framework AI nặng để hoàn thành P0.

## 2. Công cụ cần có

| Công cụ | Mức độ | Vai trò |
|---|---|---|
| Python 3.11+ | Bắt buộc | Runtime cho GDAF |
| VS Code | Bắt buộc | Soạn thảo và chạy script |
| Git | Bắt buộc | Version control |
| Godot 4.x | Bắt buộc cho game project | Engine phát triển game |
| PowerShell 7 hoặc Windows PowerShell 5.1 | Bắt buộc | Chạy script Windows |
| Ollama | Tùy chọn ở P0 | AI local, cấu hình sau |
| GitHub account | Cần khi thiết lập remote | Lưu trữ repository |

## 3. Kiểm tra Windows và dung lượng

1. Nhấn `Win + R`, nhập `winver`, xác nhận Windows 11.
2. Mở File Explorer → This PC.
3. Xác nhận ổ dự kiến chứa GDAF còn tối thiểu 10 GB trống; nên dành thêm dung lượng cho Godot, model local và project game.
4. Khuyến nghị dùng `C:\GDAF`. Nếu máy không có ổ D:, chỉnh biến `$GdafRoot` trong script thành đường dẫn phù hợp trước khi chạy.

## 4. Cài công cụ

Mở Windows Terminal hoặc PowerShell bình thường, không cần Administrator trừ khi Windows yêu cầu.

### 4.1 Kiểm tra winget

```powershell
winget --version
```

Nếu có winget, tìm package theo tên trước khi cài:

```powershell
winget search Python
winget search Git
winget search "Visual Studio Code"
winget search Godot
winget search Ollama
```

Đọc kỹ Publisher và Package Identifier trong kết quả. Cài từ publisher chính thức, ví dụ dùng:

```powershell
winget install --id <PACKAGE_ID> -e
```

Thay `<PACKAGE_ID>` bằng ID vừa xác minh từ kết quả tìm kiếm. Không đoán ID nếu kết quả khác.

Nếu không có winget, tải từ trang chính thức:
- Python: https://www.python.org/downloads/windows/
- Git: https://git-scm.com/download/win
- VS Code: https://code.visualstudio.com/
- Godot: https://godotengine.org/download/windows/
- Ollama (tùy chọn): https://ollama.com/download/windows

Khi cài Python, bật tùy chọn thêm Python vào PATH nếu trình cài đặt cung cấp.

### 4.2 Mở terminal mới

Sau khi cài, đóng và mở lại PowerShell để PATH được cập nhật.

Chạy:

```powershell
python --version
py --version
git --version
code --version
godot --version
```

Nếu lệnh `godot` không được nhận diện, thử mở Godot từ Start Menu hoặc thêm thư mục executable vào PATH. Một số bản phân phối có tên executable khác; ghi lại đường dẫn thực tế để nghiệm thu.

Ollama nếu đã cài:

```powershell
ollama --version
```

Chưa cần tải model trong P0.

## 5. Chuẩn bị bộ GDAF

1. Giải nén `GDAF_P0_Starter.zip`.
2. Mở PowerShell tại thư mục đã giải nén.
3. Cho phép script trong phiên hiện tại duy nhất:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

4. Chạy khởi tạo:

```powershell
.\scripts\Initialize-GDAF.ps1
```

Script sẽ:
- Tạo cấu trúc thư mục GDAF tại `C:\GDAF`.
- Tạo Python virtual environment tại `C:\GDAF\.venv`, nếu Python phù hợp được tìm thấy.
- Không tự cài package, không tạo repository Git và không ghi code vào game project.

Nếu không có ổ D:, mở `scripts\Initialize-GDAF.ps1`, đổi `$GdafRoot = "C:\GDAF"` thành đường dẫn mong muốn, lưu lại rồi chạy.

## 6. Kiểm tra môi trường

Chạy:

```powershell
.\scripts\Test-GDAFEnvironment.ps1
```

Kết quả cần có:
- Python 3.11+ — PASS.
- Git — PASS.
- VS Code — PASS.
- Godot — PASS.
- GDAF root và các thư mục — PASS.
- `.venv` — PASS.

Ollama được ghi nhận là OPTIONAL; không làm P0 thất bại nếu chưa cài.

## 7. Thiết lập Git identity (sau khi xác nhận email)

Chỉ thực hiện nếu bạn đã quyết định tên/email sẽ dùng trong commit:

```powershell
git config --global user.name "Tên hiển thị"
git config --global user.email "email-của-bạn"
git config --global --list
```

Không gửi email cá nhân nếu không muốn chia sẻ. P0 không yêu cầu tạo GitHub token hoặc lưu credential trong file.

## 8. Khắc phục lỗi thường gặp

### `python` không được nhận diện
- Mở terminal mới.
- Thử `py --version`.
- Nếu vẫn lỗi, chạy lại installer Python và bật PATH.

### `code` không được nhận diện
- Mở VS Code → Command Palette (`Ctrl+Shift+P`).
- Tìm `Shell Command: Install 'code' command in PATH` nếu có; hoặc sửa PATH theo hướng dẫn cài đặt VS Code trên Windows.
- Mở terminal mới.

### `godot` không được nhận diện
- Mở Godot từ Start Menu.
- Ghi nhận đường dẫn executable. Có thể bổ sung PATH sau; không tải file executable từ nguồn không chính thức.

### Script bị chặn
Chạy `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` trong đúng cửa sổ PowerShell hiện tại. Không đặt `Unrestricted` hoặc thay đổi policy toàn máy.

### Không có ổ D:
Sửa `$GdafRoot` trong script khởi tạo. Không cần tạo phân vùng mới chỉ để làm theo ví dụ.

## 9. Hoàn tất P0

Gửi lại:
1. Toàn bộ output của `Test-GDAFEnvironment.ps1`.
2. Nếu có mục FAIL, gửi thêm output của lệnh tương ứng.
3. Xác nhận đường dẫn GDAF đã tạo.

Không gửi token, mật khẩu, API key hoặc thông tin đăng nhập. Sau khi P0 đạt, bước tiếp theo là P1 — tạo và phê duyệt bộ Governance.
