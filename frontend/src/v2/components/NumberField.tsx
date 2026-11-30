import { useId, useState } from "react";
import { normalizeOnBlur, parseViNumber, type NumberRule, type ParseResult } from "../format/vi-number";

interface NumberFieldProps {
  label: string;
  rule: NumberRule;
  /** Đơn vị hiển thị trong dòng xem trước, ví dụ "USD / cổ phần". */
  unit?: string;
  help?: string;
  initialText?: string;
  /** Gọi mỗi khi giá trị đổi. `result.value` là số dùng để tính phí và thuế. */
  onResult?: (result: ParseResult) => void;
}

/**
 * Ô số vi-VN (LĐ-UI-08). Gõ bình thường; khi rời ô thì chuẩn hóa hiển thị.
 * Dòng xem trước dùng đúng `display` của `result.value`, nên số hiển thị khớp số dùng để tính.
 * Lỗi hiện ngay bên dưới ô và được gắn vào `aria-describedby`.
 */
export function NumberField({ label, rule, unit, help, initialText = "", onResult }: NumberFieldProps) {
  const id = useId();
  const [text, setText] = useState(initialText);
  const [result, setResult] = useState<ParseResult>(() => parseViNumber(initialText, rule));

  const publish = (next: ParseResult) => {
    setResult(next);
    onResult?.(next);
  };

  const onChange = (raw: string) => {
    setText(raw);
    publish(parseViNumber(raw, rule));
  };

  const onBlur = () => {
    const normalized = normalizeOnBlur(text, rule);
    setText(normalized.text);
    publish(normalized.result);
  };

  const helpId = `${id}-help`;
  const previewId = `${id}-preview`;
  const errorId = `${id}-error`;
  const describedBy = [help ? helpId : null, result.kind === "error" ? errorId : previewId].filter(Boolean).join(" ");

  return (
    <div className="v2-field">
      <label className="v2-label" htmlFor={id}>
        {label}
      </label>
      <input
        id={id}
        className="v2-input v2-input-number"
        type="text"
        inputMode="decimal"
        autoComplete="off"
        value={text}
        aria-invalid={result.kind === "error" ? true : undefined}
        aria-describedby={describedBy || undefined}
        onChange={(event) => onChange(event.target.value)}
        onBlur={onBlur}
      />
      {help ? (
        <p id={helpId} className="v2-field-help">
          {help}
        </p>
      ) : null}
      {result.kind === "error" ? (
        <p id={errorId} className="v2-field-error" aria-live="polite">
          {result.message}
        </p>
      ) : result.kind === "value" ? (
        <p id={previewId} className="v2-field-preview">
          Xem trước: {result.display}
          {unit ? ` ${unit}` : ""}
        </p>
      ) : null}
    </div>
  );
}
