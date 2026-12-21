# GDAF — Game Development AI Framework

Framework hỗ trợ quy trình phát triển phần mềm/game bằng AI, dưới quyền quyết định của con người. GDAF không phụ thuộc cứng vào một game hay một nhà cung cấp AI.

## Nguyên tắc cốt lõi
- Human authority: con người giữ quyền quyết định cuối cùng.
- AI không tự phê duyệt, không ghi trực tiếp vào project chính, không commit/push/merge/tag/release.
- Free-first: Claude Free dùng thủ công (người dùng tự gửi và nhận kết quả), không tự động hóa giao diện.
- Mọi thay đổi gắn Task ID, Change ID và có bằng chứng; không xóa audit trail.

## Trạng thái (cập nhật 2026-12-21)
| Giai đoạn | Trạng thái |
|---|---|
| P0 — Environment Setup | CLOSED |
| P1.1–P1.4 — Governance, AI Governance, Workflow, Code Change Control | APPROVED |
| P1.5 — Governance Validation | VERIFIED (Task GDAF-20261219-0001) |
| P2 — Task pipeline (PowerShell) | Đã tích hợp |
| P3 — Claude Manual Bridge (`gdaf_bridge`) | Đã tích hợp |
| P4 — Review & Sandbox (`gdaf_p4`) | Đã tích hợp |
| P5 — Verification (`gdaf_p5`) | Đã tích hợp |
| P6 — Pilot Inventory | Đã merge theo quyết định của Owner (xem `00_Governance/P6_Pilot/`) |
| Orchestrator, Agents, Skills, Local AI (Ollama) | Chưa triển khai |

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
scripts/              Script khởi tạo và kiểm thử (P0–P6) và `run_all_tests.py`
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

## Kiểm thử tự động
Một lệnh chạy toàn bộ bộ test Python, không cần PowerShell (Windows/Linux/macOS, Python 3.11+):
```
python scripts/run_all_tests.py            # test đơn vị P3, P4, P5, hợp đồng P5/P6
python scripts/run_all_tests.py --lint     # thêm ruff với luật E4,E7,E9,F (luật P5 dùng)
python scripts/run_all_tests.py --coverage # thêm độ phủ (pip install coverage)
```
CI (`.github/workflows/ci.yml`) chạy lệnh này trên Ubuntu và Windows, Python 3.11 và 3.12. `smoke_real.py` cần Godot và gdtoolkit thật nên chỉ chạy tay trên máy Windows đã cài công cụ.

## Bảo mật
Không đưa vào repository: `.env`, khóa API, token, private key, cookie/hồ sơ trình duyệt. Xem `00_Governance/P1.2_AI_Governance/03_AI_Data_and_Security_Rules.md`.

## Giấy phép
Chưa chọn giấy phép; mặc định bảo lưu mọi quyền.
