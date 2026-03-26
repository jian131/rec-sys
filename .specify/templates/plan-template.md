# Implementation Plan: [FEATURE]

**Branch**: `[###-feature-name]` | **Date**: [DATE] | **Spec**: [link]
**Input**: Feature specification from `/specs/[###-feature-name]/spec.md`

**Note**: This template is filled in by the `/speckit.plan` command. See `.specify/templates/plan-template.md` for the execution workflow.

## Summary

[Extract from feature spec: primary requirement + technical approach from research]

## Technical Context

<!--
  ACTION REQUIRED: Replace the content in this section with the technical details
  for the project. The structure here is presented in advisory capacity to guide
  the iteration process.
-->

**Language/Version**: [e.g., Python 3.11, Swift 5.9, Rust 1.75 or NEEDS CLARIFICATION]
**Primary Dependencies**: [e.g., FastAPI, UIKit, LLVM or NEEDS CLARIFICATION]
**Storage**: [if applicable, e.g., PostgreSQL, CoreData, files or N/A]
**Testing**: [e.g., pytest, XCTest, cargo test or NEEDS CLARIFICATION]
**Target Platform**: [e.g., Linux server, iOS 15+, WASM or NEEDS CLARIFICATION]
**Project Type**: [e.g., library/cli/web-service/mobile-app/compiler/desktop-app or NEEDS CLARIFICATION]
**Performance Goals**: [domain-specific, e.g., 1000 req/s, 10k lines/sec, 60 fps or NEEDS CLARIFICATION]
**Constraints**: [domain-specific, e.g., <200ms p95, <100MB memory, offline-capable or NEEDS CLARIFICATION]
**Scale/Scope**: [domain-specific, e.g., 10k users, 1M LOC, 50 screens or NEEDS CLARIFICATION]

## Constitution Check

_CỔNG KIỂM TRA: Phải vượt qua trước khi bắt đầu Phase 0 nghiên cứu. Kiểm tra lại sau Phase 1 thiết kế._

| #   | Nguyên Tắc                       | Câu Hỏi Kiểm Tra                                                                                                                                                                                                           | Trạng Thái |
| --- | -------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------- |
| I   | Lõi Gợi Ý Hybrid                 | Tính năng này có liên quan đến mô hình SVD (CF), TF-IDF/Cosine (CB), hoặc tầng kết hợp hybrid không? Nếu có, cả hai mô hình có thể kiểm thử độc lập chưa?                                                                  | ☐          |
| II  | Kiến Trúc Dữ Liệu Hình Sao       | Tất cả bảng mới có tuân theo lược đồ hình sao (fact/dimension) không? Toàn bộ code `/data-pipeline` có dùng vector hóa Pandas (không có vòng lặp hàng) không?                                                              | ☐          |
| III | Quy Mô Dữ Liệu & Tuân Thủ ETL    | Có bước ETL nào dùng nguồn không phải API không? Tính idempotent có được đảm bảo không? Ngưỡng tối thiểu (10k sản phẩm, 1M đánh giá) đã được xác minh trước khi huấn luyện chưa?                                           | ☐          |
| IV  | Mô Tả Tiếng Việt Qua LLM         | `description_vi` có được LLM điền vào cho tất cả sản phẩm mới không? Nhà cung cấp/phiên bản LLM có được ghi trong `llm_metadata` không?                                                                                    | ☐          |
| V   | FastAPI + Streamlit (Python)     | Có bất kỳ công nghệ web nào ngoài Python (FastAPI/Streamlit) đang được thêm vào không? (BẮT BUỘC là Không.) FastAPI API contract có được định nghĩa bằng JSON schema không? Mọi service có trong docker-compose.yml không? | ☐          |
| VI  | Đánh Giá Mô Hình Có Thể Đo Lường | Tính năng này có ảnh hưởng đến huấn luyện hoặc triển khai mô hình không? Nếu có, RMSE, MAE, Precision@K, và Coverage có được tính và lưu trong `evaluation_runs` không?                                                    | ☐          |

> **Tất cả cổng PHẢI đạt ✅ trước khi bắt đầu Phase 1 thiết kế. Bất kỳ ❌ nào cần có mục Complexity Tracking bên dưới.**

## Project Structure

### Documentation (this feature)

```text
specs/[###-feature]/
├── plan.md              # This file (/speckit.plan command output)
├── research.md          # Phase 0 output (/speckit.plan command)
├── data-model.md        # Phase 1 output (/speckit.plan command)
├── quickstart.md        # Phase 1 output (/speckit.plan command)
├── contracts/           # Phase 1 output (/speckit.plan command)
└── tasks.md             # Phase 2 output (/speckit.tasks command - NOT created by /speckit.plan)
```

### Source Code (repository root)

<!--
  ACTION REQUIRED: Replace the placeholder tree below with the concrete layout
  for this feature. Delete unused options and expand the chosen structure with
  real paths (e.g., apps/admin, packages/something). The delivered plan must
  not include Option labels.
-->

```text
# [REMOVE IF UNUSED] Option 1: Single project (DEFAULT)
src/
├── models/
├── services/
├── cli/
└── lib/

tests/
├── contract/
├── integration/
└── unit/

# [REMOVE IF UNUSED] Option 2: Web application (when "frontend" + "backend" detected)
backend/
├── src/
│   ├── models/
│   ├── services/
│   └── api/
└── tests/

frontend/
├── src/
│   ├── components/
│   ├── pages/
│   └── services/
└── tests/

# [REMOVE IF UNUSED] Option 3: Mobile + API (when "iOS/Android" detected)
api/
└── [same as backend above]

ios/ or android/
└── [platform-specific structure: feature modules, UI flows, platform tests]
```

**Structure Decision**: [Document the selected structure and reference the real
directories captured above]

## Complexity Tracking

> **Fill ONLY if Constitution Check has violations that must be justified**

| Violation                  | Why Needed         | Simpler Alternative Rejected Because |
| -------------------------- | ------------------ | ------------------------------------ |
| [e.g., 4th project]        | [current need]     | [why 3 projects insufficient]        |
| [e.g., Repository pattern] | [specific problem] | [why direct DB access insufficient]  |
