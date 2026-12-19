# GDAF — Game Development AI Framework

Framework hỗ trợ quy trình phát triển phần mềm/game bằng AI, dưới quyền quyết định của con người. GDAF không phụ thuộc cứng vào một game hay một nhà cung cấp AI.

## Nguyên tắc cốt lõi
- Human authority: con người giữ quyền quyết định cuối cùng.
- AI không tự phê duyệt, không ghi trực tiếp vào project chính, không commit/push/merge/tag/release.
- Free-first: Claude Free dùng thủ công (người dùng tự gửi và nhận kết quả), không tự động hóa giao diện.
- Mọi thay đổi gắn Task ID, Change ID và có bằng chứng; không xóa audit trail.

## Trạng thái (theo ghi nhận ngày 2026-12-19)
| Giai đoạn | Trạng thái |
|---|---|
| P0 — Environment Setup | CLOSED |
| P1.1 — Framework Governance | APPROVED |
| P1.2 — AI Governance | APPROVED |
| P1.3 — Development Workflow | APPROVED |
| P1.4 — Code Change Control | APPROVED |
| P1.5 — Governance Validation | VERIFIED (Task GDAF-20261219-0001) |

## Cấu trúc
```
00_Governance/        Tài liệu quản trị (GOV, WF, CC), review record, phiếu Task
01_Project_Knowledge/ Kiến thức dự án
02_AI_Framework/      Orchestrator, Agents, Skills, Templates, Workflows, AI_Connectors
03_Task_Manager/      Quản lý Task
04_Workspace/         Incoming, Prepared, Review, Rejected (nội dung không đưa vào Git)
05_Sandbox/           Vùng sandbox (nội dung không đưa vào Git)
06_Test_Evidence/     Bằng chứng kiểm thử
07_Logs/              Log (nội dung không đưa vào Git)
08_Release/           Đầu ra phát hành (nội dung không đưa vào Git)
tools/                Công cụ cục bộ (nội dung không đưa vào Git)
scripts/              Script khởi tạo và kiểm thử (P0, P1.1–P1.5)
docs/                 Tài liệu P0 (cài đặt môi trường, nghiệm thu)
```
Thư mục rỗng được giữ bằng file `.gitkeep`. Thư mục `.venv` không nằm trong Git; tạo lại bằng `scripts\Initialize-GDAF.ps1`.

## Thiết lập trên máy mới
```powershell
git clone <url-repo> C:\GDAF
Set-Location "C:\GDAF"
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\scripts\Initialize-GDAF.ps1
.\scripts\Test-GDAFEnvironment.ps1
.\scripts\Test-P1.5-GovernanceValidation.ps1
```
Chạy bằng Windows PowerShell, không dùng quyền Administrator. Technical PASS không đồng nghĩa Human Approval.

## Bảo mật
Không đưa vào repository: `.env`, khóa API, token, private key, cookie/hồ sơ trình duyệt. Xem `00_Governance/P1.2_AI_Governance/03_AI_Data_and_Security_Rules.md`.

## Giấy phép
Chưa chọn giấy phép; mặc định bảo lưu mọi quyền.
