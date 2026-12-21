# P5 Task Record - Verification

| Field | Value |
|---|---|
| Task ID | GDAF-20261221-0001 |
| Change ID | GDAF-CHG-20261221-0001 |
| Title | P5 - Verification |
| Agent / Provider | AI-A / Claude (qua claude.ai, giao patch) |
| Data class | PROJECT |
| Risk | MEDIUM (thực thi mã do AI sinh) |
| Status | Chờ Owner review |

## Scope
`02_AI_Framework/Verification/`, `scripts/Test-P5-Verification.ps1`, tài liệu này.

## Acceptance criteria
| # | Tiêu chí | Kết quả (Owner điền) | Bằng chứng kỹ thuật (không phải approval) |
|---|---|---|---|
| 1 | Lệnh verify đúng hợp đồng | PENDING | unit test, chạy CLI thật |
| 2 | Báo cáo đúng report_schema | PENDING | `validate_contract.py check-report` OK |
| 3 | Test PASS trên Windows PS 5.1 | PENDING | Owner chạy `Test-P5-Verification.ps1` trên Windows PS 5.1 (trước bản sửa 0.1.1): 28/28 PASS; sau bản sửa cần chạy lại |

## Gate
| Gate | Decision | Approver | Date |
|---|---|---|---|
| G1 | PENDING (xem task.json của P2) | | |
| G2 | PENDING | | |
| G3 | PENDING | | |
| G4 | PENDING | | |
| G5 | PENDING | | |
| G6 | PENDING | | |
| G7 | PENDING | | |
| G8 | PENDING | | |

## Điểm cần Owner quyết định
1. Hợp đồng bắt P5 chạy ở VALIDATED, trước G5, trong khi WF-004 yêu cầu G5 trước khi chạy test. P5 tạm xử lý bằng xác nhận gõ Task ID, **không thay thế** G5. Nên tạo change request.
2. Dự án chỉ có GDScript (P6 Inventory) không thể PASS vì lớp Python SKIPPED. Cần sửa hợp đồng, hoặc P6 có test Python thật.
