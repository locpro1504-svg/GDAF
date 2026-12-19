# GDAF — P0 Starter Pack

Phiên bản: 0.1.0  
Phạm vi: P0 — chuẩn bị môi trường Windows 11  
Trạng thái: READY FOR LOCAL SETUP

## Mục tiêu

Chuẩn bị máy Windows 11 để có thể phát triển GDAF bằng Python, Git, VS Code và Godot. Ollama là thành phần tùy chọn ở P0; chưa cấu hình model hoặc kết nối AI.

## Quy tắc an toàn

- Không chạy PowerShell với quyền Administrator nếu không cần.
- Không đưa API key, mật khẩu, token hoặc dữ liệu cá nhân vào thư mục dự án.
- Không bật tự động ghi code vào dự án game.
- Không cài package Python toàn cục; dùng `.venv`.
- Các script trong `scripts/` chỉ kiểm tra môi trường, tạo thư mục và virtual environment. Chúng không tự tải/cài phần mềm, không thay đổi Execution Policy ở cấp máy, không khởi tạo Git và không sửa registry.

## Bắt đầu

1. Đọc `docs/P0_Windows11_Setup.md`.
2. Cài các công cụ cần thiết theo hướng dẫn.
3. Giải nén bộ này, mở PowerShell tại thư mục `GDAF_P0_Starter`.
4. Chạy:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\scripts\Initialize-GDAF.ps1
.\scripts\Test-GDAFEnvironment.ps1
```

5. Đối chiếu `docs/P0_Acceptance_Checklist.md`.
6. Gửi lại toàn bộ output của `Test-GDAFEnvironment.ps1` (che thông tin cá nhân nếu có). Chỉ khi P0 đạt mới chuyển P1.

## Cấu trúc thư mục được tạo

```text
C:\GDAF\
├── 00_Governance\
├── 01_Project_Knowledge\
├── 02_AI_Framework\
│   ├── Orchestrator\
│   ├── Agents\
│   ├── Skills\
│   ├── Templates\
│   ├── Workflows\
│   └── AI_Connectors\
│       ├── Claude\
│       └── Local_AI\
├── 03_Task_Manager\
├── 04_Workspace\
│   ├── Incoming\
│   ├── Prepared\
│   ├── Review\
│   └── Rejected\
├── 05_Sandbox\
├── 06_Test_Evidence\
├── 07_Logs\
├── 08_Release\
└── tools\
```

## P0 không bao gồm

- Chưa tạo Agent, Skill, Orchestrator hoặc Task Manager.
- Chưa cài Python dependencies bên ngoài standard library.
- Chưa tự động hóa Claude Free hoặc điều khiển trình duyệt.
- Chưa tạo file governance chính thức (được thực hiện ở P1).
