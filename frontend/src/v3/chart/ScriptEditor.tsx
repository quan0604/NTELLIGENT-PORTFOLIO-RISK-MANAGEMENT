import { useRef } from "react";
import { Icon } from "../design/icons";
import type { CompileError, CompiledProgram } from "./script/compile";
import { highlightScript } from "./script/highlight";
import { SCRIPT_TEMPLATES } from "./script/templates";

export interface ScriptEditorProps {
  code: string;
  selectedTemplateId: string;
  selectedSavedName: string | null;
  compileError: CompileError | null;
  saveError: string | null;
  saveConflict: boolean;
  compiledActive: CompiledProgram | null;
  saving: boolean;
  canSave: boolean;
  onSelectTemplate: (templateId: string) => void;
  onCodeChange: (next: string) => void;
  onRun: () => void;
  onSave: () => void;
  onReloadScripts?: () => void;
  textareaRefOut?: React.RefObject<HTMLTextAreaElement | null>;
}

export function ScriptEditor({
  code,
  selectedTemplateId,
  selectedSavedName,
  compileError,
  saveError,
  saveConflict,
  compiledActive,
  saving,
  canSave,
  onSelectTemplate,
  onCodeChange,
  onRun,
  onSave,
  onReloadScripts,
  textareaRefOut,
}: ScriptEditorProps) {
  const internalTaRef = useRef<HTMLTextAreaElement>(null);
  const taRef = textareaRefOut ?? internalTaRef;
  const hlRef = useRef<HTMLPreElement>(null);
  const gutRef = useRef<HTMLDivElement>(null);

  const lineCount = Math.max(1, code.split(/\r?\n/).length);
  const highlightedHtml = highlightScript(code);

  const syncScroll = () => {
    const ta = taRef.current;
    if (!ta) return;
    if (hlRef.current) {
      hlRef.current.scrollTop = ta.scrollTop;
      hlRef.current.scrollLeft = ta.scrollLeft;
    }
    if (gutRef.current) {
      gutRef.current.scrollTop = ta.scrollTop;
    }
  };

  let statusContent: React.ReactNode;
  if (saveError) {
    statusContent = (
      <div className="cmsg bad" role="alert">
        <Icon name="alert" size={15} />
        <span style={{ display: "flex", flexDirection: "column", gap: 6 }}>
          <span>{saveError}</span>
          {saveConflict && onReloadScripts ? (
            <button type="button" className="btn sm ghost" onClick={onReloadScripts}>
              <Icon name="refresh" size={13} /> Tải lại danh sách script
            </button>
          ) : null}
        </span>
      </div>
    );
  } else if (compileError) {
    statusContent = (
      <div className="cmsg bad" role="alert">
        <Icon name="alert" size={15} />
        <span>
          <b>Dòng {compileError.line}:</b> {compileError.message}
        </span>
      </div>
    );
  } else if (compiledActive) {
    statusContent = (
      <div className="cmsg ok">
        <Icon name="check" size={15} />
        <span>
          <b>Đã thêm &quot;{compiledActive.name}&quot; vào biểu đồ.</b> {compiledActive.plots.length} đường vẽ
          {compiledActive.isStrategy
            ? ` · chiến lược ${compiledActive.rules.length} quy tắc, xem tab Kiểm thử chiến lược`
            : ""}
          .
        </span>
      </div>
    );
  } else {
    statusContent = (
      <div className="cmsg">
        <Icon name="text" size={15} />
        <span>
          Chọn mẫu hoặc viết script, rồi bấm <b>Thêm vào biểu đồ</b> (Ctrl+Enter).
        </span>
      </div>
    );
  }

  return (
    <div className="ed">
      <div className="ed-main">
        <div className="ed-bar">
          <label className="sr" htmlFor="tplSel">
            Mẫu script
          </label>
          <select
            className="input"
            id="tplSel"
            style={{ height: 30, fontSize: 13, padding: "0 8px" }}
            value={selectedTemplateId}
            onChange={(e) => onSelectTemplate(e.target.value)}
          >
            {SCRIPT_TEMPLATES.map((t) => (
              <option key={t.id} value={t.id}>
                Mẫu: {t.name}
              </option>
            ))}
          </select>
          <span className="chip">
            {selectedSavedName ? `Đang sửa: ${selectedSavedName}` : "Cú pháp kiểu Pine v5 · tập con"}
          </span>
          <span className="grow" />
          <button
            type="button"
            className="btn sm"
            data-script-save=""
            disabled={saving || !canSave}
            onClick={onSave}
          >
            {saving ? "Đang lưu…" : "Lưu script"}
          </button>
          <button
            type="button"
            className="btn sm primary"
            data-script-run=""
            onClick={onRun}
          >
            <Icon name="send" size={14} /> Thêm vào biểu đồ
          </button>
        </div>

        <div className="code">
          <div className="code-gut" id="codeGut" ref={gutRef} aria-hidden="true">
            {Array.from({ length: lineCount }, (_, i) => (
              <span key={i} className={compileError?.line === i + 1 ? "bad" : undefined}>
                {i + 1}
              </span>
            ))}
          </div>
          <div className="code-area">
            <pre
              className="code-hl"
              id="codeHl"
              ref={hlRef}
              aria-hidden="true"
              dangerouslySetInnerHTML={{ __html: highlightedHtml }}
            />
            <textarea
              ref={taRef}
              id="codeIn"
              className="code-in"
              spellCheck={false}
              autoComplete="off"
              aria-label="Mã script"
              aria-describedby="edMsg"
              value={code}
              onChange={(e) => onCodeChange(e.target.value)}
              onScroll={syncScroll}
              onKeyDown={(e) => {
                if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) {
                  e.preventDefault();
                  onRun();
                  return;
                }
                if (e.key === "Tab" && !e.shiftKey) {
                  e.preventDefault();
                  const ta = e.currentTarget;
                  const start = ta.selectionStart;
                  const end = ta.selectionEnd;
                  const next = `${code.slice(0, start)}    ${code.slice(end)}`;
                  onCodeChange(next);
                  requestAnimationFrame(() => {
                    ta.selectionStart = start + 4;
                    ta.selectionEnd = start + 4;
                    syncScroll();
                  });
                  return;
                }
                if (e.key === "Escape") {
                  e.preventDefault();
                  e.currentTarget.blur();
                }
              }}
            />
          </div>
        </div>
      </div>

      <aside className="ed-side scroll">
        <div id="edMsg" aria-live="polite">
          {statusContent}
        </div>
        <div className="mut" style={{ fontSize: 12, lineHeight: 1.65 }}>
          <b className="tx2">Hỗ trợ trong bản này</b>
          <br />
          indicator(), strategy(), plot()
          <br />
          ta.sma, ta.ema, ta.rsi
          <br />
          if ta.crossover / ta.crossunder
          <br />
          strategy.entry(…, strategy.long), strategy.close(…)
          <br />
          input.int, color.*
          <span style={{ display: "block", marginTop: 6 }}>
            Script chạy trên nến đang hiển thị trong trình duyệt; không gửi lệnh thật.
          </span>
        </div>
      </aside>
    </div>
  );
}
