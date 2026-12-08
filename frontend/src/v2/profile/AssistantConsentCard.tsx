import { useEffect, useRef, useState, type FormEvent } from "react";
import { messageWithRequestId } from "../../api/client";
import { updateAssistantSettings } from "../../api/assistant";
import "./assistant-consent.css";

type AssistantChoice = "enabled" | "disabled";

export function AssistantConsentCard({ csrfToken }: { csrfToken: string | null }) {
  const [choice, setChoice] = useState<AssistantChoice | null>(null);
  const [confirmed, setConfirmed] = useState<boolean | null>(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const request = useRef<AbortController | null>(null);

  useEffect(() => () => request.current?.abort(), []);

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setNotice(null);
    if (choice === null) {
      setError("Chọn Bật hoặc Tắt trợ lý AI trước khi lưu.");
      return;
    }
    if (!csrfToken) {
      setError("Phiên chưa sẵn sàng mã bảo vệ. Tải lại trang rồi thử lại.");
      return;
    }
    const controller = new AbortController();
    request.current?.abort();
    request.current = controller;
    setSaving(true);
    try {
      const result = await updateAssistantSettings(choice === "enabled", csrfToken, controller.signal);
      if (controller.signal.aborted) return;
      setConfirmed(result.assistant_enabled);
      setChoice(result.assistant_enabled ? "enabled" : "disabled");
      setNotice("Máy chủ xác nhận đã lưu: trợ lý AI " + (result.assistant_enabled ? "đang bật." : "đang tắt."));
    } catch (reason: unknown) {
      if (!controller.signal.aborted) setError(messageWithRequestId(reason, "Không lưu được lựa chọn trợ lý AI."));
    } finally {
      if (!controller.signal.aborted) setSaving(false);
    }
  }

  return (
    <section className="v2-card v2-assistant-consent" aria-labelledby="v2-assistant-consent-title">
      <p className="v2-eyebrow">Quyền riêng tư</p>
      <h2 id="v2-assistant-consent-title">Trợ lý AI</h2>
      <p>
        Tóm tắt sử dụng số liệu của danh mục đang chọn và tin tức tổng hợp. Khi dữ liệu được gửi đến nhà cung cấp AI,
        dữ liệu đã bỏ tên mã và được nhóm theo loại tài sản. Tài khoản mới mặc định tắt; bạn chủ động chọn bật.
      </p>
      <p role="status" className="v2-muted">
        {confirmed === null
          ? "Trạng thái đã lưu chưa được tải từ máy chủ. Chọn Bật hoặc Tắt để đặt trạng thái."
          : "Máy chủ xác nhận: trợ lý AI " + (confirmed ? "đang bật." : "đang tắt.")}
      </p>
      <form className="v2-assistant-consent-form" onSubmit={(event) => { void save(event); }}>
        <fieldset className="v2-assistant-consent-options">
          <legend>Chọn trạng thái trợ lý AI</legend>
          <label>
            <input type="radio" name="assistant-consent" value="enabled" checked={choice === "enabled"}
              onChange={() => { setChoice("enabled"); setNotice(null); }} />
            <span>Bật trợ lý AI</span>
          </label>
          <label>
            <input type="radio" name="assistant-consent" value="disabled" checked={choice === "disabled"}
              onChange={() => { setChoice("disabled"); setNotice(null); }} />
            <span>Tắt trợ lý AI</span>
          </label>
        </fieldset>
        {error ? <p className="v2-field-error" role="alert">{error}</p> : null}
        {notice ? <p className="v2-notice" role="status">{notice}</p> : null}
        <button type="submit" className="v2-button" disabled={saving || csrfToken === null}>
          {saving ? "Đang lưu…" : "Lưu lựa chọn"}
        </button>
      </form>
    </section>
  );
}
