import { useEffect } from "react";
import { Icon } from "../design/icons";
import { computeLineDiff, type CopilotProposal } from "./script/copilot";

export interface ScriptDiffModalProps {
  proposal: CopilotProposal;
  currentCode: string;
  onApply: () => void;
  onApplyAndRun: () => void;
  onClose: () => void;
}

/**
 * Khung xem trước diff cho đề xuất script từ AI: chỉ hiển thị mã mới so với mã đang soạn
 * kèm tóm tắt; người dùng phải xác nhận tường minh thì mã mới được áp dụng. Modal không
 * tự gọi lưu trữ nào — áp dụng chỉ thay nội dung trình soạn ở phía WorkspacePage.
 */
export function ScriptDiffModal({ proposal, currentCode, onApply, onApplyAndRun, onClose }: ScriptDiffModalProps) {
  const diff = computeLineDiff(currentCode, proposal.code);
  const kindLabel = proposal.kind === "strategy" ? "Chiến lược" : "Chỉ báo";
  const added = diff.filter((d) => d.kind === "add").length;
  const removed = diff.filter((d) => d.kind === "del").length;

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        event.preventDefault();
        onClose();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [onClose]);

  return (
    <div className="modal-overlay" role="presentation" onClick={onClose}>
      <div
        className="modal script-diff-modal"
        role="dialog"
        aria-modal="true"
        aria-label="Xem trước đề xuất mã từ AI"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="modal-h">
          <Icon name="spark" size={16} />
          <h3>
            Đề xuất {kindLabel.toLowerCase()}: {proposal.name}
          </h3>
          <span className="chip">{kindLabel}</span>
        </div>

        {proposal.summary ? <p className="script-diff-summary">{proposal.summary}</p> : null}

        <p className="mut script-diff-meta">
          {added} dòng thêm · {removed} dòng xóa
          {proposal.autoFixRounds > 0 ? ` · AI tự sửa lỗi ${proposal.autoFixRounds} vòng` : ""}
        </p>

        <div className="script-diff-body scroll" aria-label="So sánh mã hiện tại và mã đề xuất">
          {diff.map((line, idx) => (
            <div key={idx} className={`diff-line is-${line.kind}`} data-kind={line.kind}>
              <span className="diff-no">{line.oldLine ?? ""}</span>
              <span className="diff-no">{line.newLine ?? ""}</span>
              <span className="diff-sign">{line.kind === "add" ? "+" : line.kind === "del" ? "−" : " "}</span>
              <span className="diff-text">{line.text || " "}</span>
            </div>
          ))}
        </div>

        <p className="mut" style={{ fontSize: 11.5, margin: "8px 0 0" }}>
          Áp dụng chỉ thay nội dung trình soạn; script chưa được lưu cho tới khi bạn bấm Lưu script.
        </p>

        <div className="modal-f">
          <button type="button" className="btn" onClick={onClose}>
            Hủy
          </button>
          <button type="button" className="btn" onClick={onApply}>
            Áp dụng vào trình soạn
          </button>
          <button type="button" className="btn sm primary" onClick={onApplyAndRun}>
            Áp dụng &amp; Chạy thử
          </button>
        </div>
      </div>
    </div>
  );
}
