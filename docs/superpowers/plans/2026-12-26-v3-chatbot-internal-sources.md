# Kế hoạch sửa chatbot V3 hiện tên tài liệu nội bộ

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Mục tiêu** · Ngăn tên và đường dẫn tài liệu nội bộ xuất hiện trong nguồn, câu trả lời và lịch sử chatbot V3.

**Kiến trúc** · Proxy IPRM chuẩn hóa dữ liệu trước khi trả cho web client. Dùng cùng chính sách nhận diện tham chiếu nội bộ cho nội dung SSE và lịch sử. Giữ phần văn bản chưa quyết định ở cuối mỗi delta để xử lý tên file bị chia.

**Công nghệ** · Python 3.12+, FastAPI, SSE, httpx MockTransport, pytest, Vitest.

**Đặc tả đã duyệt** · [Đăng nhập điện thoại và chatbot](../specs/2026-12-26-v3-phone-auth-chatbot-design.md), commit `6eea762`.

## Ràng buộc chung

- Đích tích hợp `v3/thi-truong`, worktree `C:/iprm-w/v3`. Bản sửa độc lập với xác thực và có thể tích hợp trước.
- Giữ câu trả lời tiếng Việt, Markdown thông thường, URL nguồn công khai hợp lệ, nội dung người dùng đã nhập, SSE có phản hồi dần và hành động Pine hợp lệ. Lọc tên `.md` đứng riêng trong lời assistant, tên/đường dẫn tài liệu nội bộ và URL nội bộ đã xác định.
- Giữ hợp đồng `delta`, `replace`, `meta`, `error`, `done` và kiểm tra auth/CSRF/consent hiện tại. URL nguồn cần được kiểm tra trên chuỗi, không gọi mạng để quyết định có cho trình duyệt xem hay không.
- Dùng payload đã lược bỏ dữ liệu nhạy cảm từ server AI nếu có. Fixture mô phỏng đủ cho kiểm thử tự động. Bằng chứng kiểm tra với server AI của nhóm chỉ ghi khi đã chạy thực tế.

## Trọng tâm rà soát

- Tên nội bộ chia nhiều delta hoặc ngay trước EOF vẫn bị lọc ở tác vụ 2.
- `replace` đến khi bộ lọc còn giữ đuôi của câu cũ. Đuôi cũ bị bỏ và nội dung thay thế sạch ở tác vụ 2.
- Tên tài liệu công khai trong URL và một đoạn mã Pine đi qua nguyên văn ở tác vụ 1 và 2.
- JSON lỗi, HTTP lỗi hoặc chi tiết lỗi upstream chứa đường dẫn máy chủ. Browser nhận thông báo do IPRM định nghĩa ở tác vụ 2.
- Tải lịch sử có cả user và assistant nhắc cùng một tên file. Nội dung user giữ nguyên, nội dung assistant được xử lý ở tác vụ 2.

## Bản đồ tệp

| Tệp | Trách nhiệm |
| --- | --- |
| `backend/app/services/ai_chat_output.py` | Nhận diện tham chiếu, lọc văn bản hoàn chỉnh và giữ đuôi an toàn khi stream |
| `backend/app/services/ai_chat_proxy.py` | Chọn trường metadata công khai, giữ các kiểm tra hành động hiện tại |
| `backend/app/api/v1/ai_chat.py` | Áp dụng bộ lọc tại SSE và history, phát lỗi có kiểm soát |
| `backend/tests/test_v3_ai_chat_output.py`, `test_v3_ai_chat_proxy_unit.py`, `test_v3_ai_chat_proxy_api.py` | Kiểm thử bộ lọc, metadata và hợp đồng API |

## Tác vụ 1 · Bộ lọc và hợp đồng metadata

**Giao diện** · `filter_sources(value: object, *, upstream_host: str) -> list[str]` và `redact_assistant_text(text: str, *, upstream_host: str) -> str` trong `ai_chat_output.py`. `sanitize_meta_payload(payload, *, upstream_host="") -> dict[str, Any]` trong `ai_chat_proxy.py`.

- [ ] Viết `test_v3_ai_chat_output.py::test_mixed_sources` kiểm tra `SKILL.md`, `skills/strategy/README.md`, đường dẫn Windows/POSIX và URL trên host upstream bị bỏ, còn `https://docs.example.org/guide.md` giữ nguyên. Thêm `test_assistant_references` cho tên đứng riêng, nguồn xuất hiện trong câu, Markdown thường và link công khai. Thêm ca metadata lạ và suggested action hợp lệ trong `test_v3_ai_chat_proxy_unit.py`.
- [ ] Từ `backend/`, chạy `uv run --locked pytest -q tests/test_v3_ai_chat_output.py tests/test_v3_ai_chat_proxy_unit.py`. Xác nhận ca mới đỏ vì thiếu lọc.
- [ ] Cài bộ lọc giữ URL HTTP(S) công khai hợp lệ trong `sources`, bỏ URL có userinfo, loopback, địa chỉ IP riêng, tên nội bộ và upstream host. Với nội dung, nhận diện tên `.md` đứng riêng, link tương đối trỏ vào nội bộ và đường dẫn nội bộ. Giữ khoảng trắng/dấu câu có nghĩa và các tham chiếu công khai trong URL. Đối chiếu trường metadata với `frontend/src/api/aiChat.ts`. Giữ `session_id`, `sources`, `suggested_action`, `disclaimer`, `guard_blocked` nếu đúng loại. Tiếp tục kiểm tra action allowlist và điều kiện `script_propose`.
- [ ] Chạy lại hai suite. Kỳ vọng kiểm tra metadata bỏ nguồn nội bộ, giữ nguồn công khai và giữ hành động Pine hợp lệ.
- [ ] Commit `fix(v3): filter internal chatbot source references`.

## Tác vụ 2 · SSE, lịch sử và hồi quy V3

**Giao diện** · `AssistantDeltaFilter(upstream_host: str)` có `feed(text: str) -> str`, `finish() -> str` và `reset() -> None`. Tích hợp tại `_render_sse_block` và bộ sinh SSE trong `stream_chat`. `get_history` áp dụng `redact_assistant_text` cho role `assistant`.

- [ ] Thêm vào `test_v3_ai_chat_proxy_api.py` các ca `test_stream_redacts_reference_split_across_deltas`, `test_replace_discards_pending_delta`, `test_stream_eof_flushes_safe_text`, `test_stream_error_does_not_forward_provider_detail` và `test_history_redacts_only_assistant_content`. Dùng fixture chia `skills/README.md` qua nhiều delta, kiểm cả khung SSE trung gian và tổng nội dung. Thêm ca đối với đuôi quá giới hạn, event lạ, JSON hỏng và payload Pine hợp lệ trên kênh script.
- [ ] Chạy `uv run --locked pytest -q tests/test_v3_ai_chat_proxy_api.py`. Xác nhận nguyên trạng còn cho lọt tham chiếu hoặc chưa có hành vi yêu cầu trong các test mới.
- [ ] Giữ đuôi ứng viên chưa phân loại theo tối đa 1 KiB UTF-8 mỗi stream. Với ứng viên tham chiếu nội bộ vượt ngưỡng, bỏ ứng viên tới dấu phân cách rồi tiếp tục trả văn bản. Phát dần đoạn đã an toàn. Xả đuôi sạch trước `done` hoặc EOF. Với `replace`, bỏ đuôi cũ trước khi lọc toàn bộ text mới. Kiểm tra loại dữ liệu của sự kiện đã hỗ trợ, loại event ngoài hợp đồng và chuyển lỗi upstream sang thông báo hiện có. Luôn đóng response upstream trong `finally`.
- [ ] Lọc lịch sử phía proxy cho role assistant và giữ nguyên nội dung role user. Duy trì cơ chế tạo session ID theo tài khoản/kênh và hành vi auth, CSRF, consent.
- [ ] Chạy `uv run --locked pytest -q tests/test_v3_ai_chat_output.py tests/test_v3_ai_chat_proxy_unit.py tests/test_v3_ai_chat_proxy_api.py`. Từ `frontend/`, chạy `npm test -- src/api/aiChat.test.ts src/v3/assistant/AssistantDrawer.test.tsx src/v3/chart/script/copilot.test.ts` và `npm run build`. Kiểm tra drawer và Pine Copilot với stream mô phỏng. Nếu có server AI thử nghiệm, lưu đầu ra SSE và lịch sử đã lược dữ liệu của một lần hỏi có nguồn nội bộ, cùng một lần hỏi trả nguồn công khai.
- [ ] Commit `fix(v3): sanitize chatbot stream and history`.
