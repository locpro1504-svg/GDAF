# AI Permission Matrix
| Field | Value |
|---|---|
| Document ID | GDAF-GOV-003 |
| Version | 0.1.1 |
| Status | APPROVED |
| Owner | Human Project Owner |
| Depends on | GDAF-GOV-001 v0.1.1; GDAF-GOV-002 v0.1.1 |
| Date | 2026-12-19 |

## 1. Permission levels
- P0 — DENY: không được phép.
- P1 — READ: chỉ đọc dữ liệu được chọn/cho phép.
- P2 — PROPOSE: phân tích, lập kế hoạch, tạo prompt/patch đề xuất; không ghi project chính.
- P3 — SANDBOX_WRITE: ghi trong sandbox/workspace được chỉ định.
- P4 — REVIEWED_IMPORT: chỉ người dùng import sau khi xem xét và phê duyệt rõ ràng.
- P5 — HUMAN_INTEGRATION: tích hợp nhánh chính/release do con người thực hiện; AI không có P5.

Đây là quyền tối đa, không tự động cấp. Mỗi Task phải có scope cụ thể.

## 2. Role matrix
| Agent logic | Default | Allowed | Prohibited |
|---|---|---|---|
| Project Planner | P2 | Kế hoạch, milestone proposal | Tự đổi baseline |
| Task Analyst | P2 | Breakdown, acceptance criteria | Tự approve Task |
| Game Designer | P2 | Design proposal | Tự sửa baseline |
| Technical Architect | P2 | Architecture proposal, ADR draft | Tự áp dụng đổi kiến trúc |
| Gameplay Programmer | P3 khi Task được duyệt | Patch trong sandbox | Ghi project chính, merge |
| Code Reviewer | P1/P2 | Đọc diff, nêu lỗi/rủi ro | Tự sửa và tự approve |
| Test Engineer | P2; test qua allowlist | Test plan, phân tích output | Tự VERIFIED khi thiếu evidence |
| Impact Analyst | P1/P2 | Impact analysis | Tự approve change |
| Orchestrator | P2 | Điều phối, kiểm tra policy | Tự cấp quyền/vượt gate |

## 3. Action matrix
| Action | AI permission | Condition |
|---|---|---|
| Read approved files | P1 | Scope allowlist |
| Create plan/prompt | P2 | Task ID |
| Write patch in sandbox | P3 | Approved Task, isolated sandbox |
| Write project main files | P0 | AI prohibited |
| Import patch | P4 | Human approval per artifact |
| Run test/lint | Allowlisted only | Command/path/timeout defined |
| Mark VERIFIED | P0 | Evidence-based process; AI may recommend only |
| Merge main/release | P0 | Human-only |
| Change policy/permission | P0 | Human-approved versioned change |
| Access secrets | P0 | Prohibited |

## 4. P3 sandbox requirements
Sandbox phải tách khỏi project chính; chỉ ghi Task folder; không Administrator; deny `.env`, credentials, private keys, browser profiles, system folders; tạo diff và file manifest; không tự chạy file mới nếu chưa kiểm tra.

## 5. Approval
P3 cần Human Project Owner approval cho từng Task. P4 là phê duyệt riêng cho artifact cụ thể, không kế thừa từ P3. P5 luôn do con người thực hiện.

## Version history

| Version | Date | Change | Status |
|---|---|---|---|
| 0.1.0 | 2026-12-18 | Bản dự thảo đầu tiên | DRAFT |
| 0.1.1 | 2026-12-19 | Chuẩn hóa metadata (Owner, Date, Depends on, Version history) | REVIEW_REQUIRED |
| 0.1.1 | 2026-12-19 | Phê duyệt theo GDAF-REV-P1.2-001 (Human Project Owner) | APPROVED |
