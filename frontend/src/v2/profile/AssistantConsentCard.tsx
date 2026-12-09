import { useEffect, useRef, useState, type FormEvent } from "react";
import { messageWithRequestId } from "../../api/client";
import { getAssistantSettings, updateAssistantSettings } from "../../api/assistant";
import "./assistant-consent.css";

type AssistantChoice = "enabled" | "disabled";

export function AssistantConsentCard({ csrfToken }: { csrfToken: string | null }) {
  const [choice, setChoice] = useState<AssistantChoice | null>(null);
  const [confirmed, setConfirmed] = useState<boolean | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [loadAttempt, setLoadAttempt] = useState(0);
  const saveRequest = useRef<AbortController | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setConfirmed(null);
    setChoice(null);
    setError(null);
    setNotice(null);

    getAssistantSettings(controller.signal).then(
      (settings) => {
        if (controller.signal.aborted) return;
        setConfirmed(settings.assistant_enabled);
        setChoice(settings.assistant_enabled ? "enabled" : "disabled");
      },
      (reason: unknown) => {
        if (!controller.signal.aborted) {
          setError(messageWithRequestId(reason, "Không tải được trạng thái trợ lý AI."));
        }
      },
    ).finally(() => {
      if (!controller.signal.aborted) setLoading(false);
    });

    return () => {
      controller.abort();
      saveRequest.current?.abort();
    };
  }, [loadAttempt]);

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
    saveRequest.current?.abort();
    saveRequest.current = controller;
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
        {loading
          ? "Đang tải trạng thái đã lưu từ máy chủ…"
          : confirmed === null
            ? "Chưa tải được trạng thái đã lưu từ máy chủ."
            : "Máy chủ xác nhận: trợ lý AI " + (confirmed ? "đang bật." : "đang tắt.")}
      </p>
      {error ? <p className="v2-field-error" role="alert">{error}</p> : null}
      {confirmed === null && !loading && error ? (
        <button type="button" className="v2-button v2-button-secondary" onClick={() => setLoadAttempt((value) => value + 1)}>
          Tải lại trạng thái
        </button>
      ) : null}
      <form className="v2-assistant-consent-form" onSubmit={(event) => { void save(event); }}>
        <fieldset className="v2-assistant-consent-options">
          <legend>Chọn trạng thái trợ lý AI</legend>
          <label>
            <input type="radio" name="assistant-consent" value="enabled" checked={choice === "enabled"}
              disabled={loading || saving || confirmed === null}
              onChange={() => { setChoice("enabled"); setNotice(null); setError(null); }} />
            <span>Bật trợ lý AI</span>
          </label>
          <label>
            <input type="radio" name="assistant-consent" value="disabled" checked={choice === "disabled"}
              disabled={loading || saving || confirmed === null}
              onChange={() => { setChoice("disabled"); setNotice(null); setError(null); }} />
            <span>Tắt trợ lý AI</span>
          </label>
        </fieldset>
        {notice ? <p className="v2-notice" role="status">{notice}</p> : null}
        <button type="submit" className="v2-button" disabled={loading || confirmed === null || saving || csrfToken === null}>
          {loading ? "Đang tải trạng thái…" : saving ? "Đang lưu…" : "Lưu lựa chọn"}
        </button>
      </form>
    </section>
  );
}
