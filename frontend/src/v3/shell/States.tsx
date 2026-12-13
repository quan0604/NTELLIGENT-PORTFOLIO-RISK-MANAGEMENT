import type { ReactNode } from "react";
import { Icon, type IconName } from "../design/icons";

export function Loading({ label = "Đang tải" }: { label?: string }) {
  return (
    <div aria-busy="true" aria-label={label}>
      <div className="kpis">
        {Array.from({ length: 4 }, (_, index) => <div className="card kpi" key={index}><div className="sk" style={{ height: 12, width: "50%" }} /><div className="sk" style={{ height: 26, width: "70%", marginTop: 12 }} /></div>)}
      </div>
      <div className="grid2"><div className="card" style={{ padding: 16 }}><div className="sk" style={{ height: 280 }} /></div><div className="card" style={{ padding: 16 }}><div className="sk" style={{ height: 280 }} /></div></div>
    </div>
  );
}

export function Empty({ title, body, action, icon = "list" }: { title: string; body: string; action?: { label: string; onClick: () => void }; icon?: IconName }) {
  return <div className="card"><div className="state"><div className="ic"><Icon name={icon} size={24} /></div><h3>{title}</h3><p>{body}</p>{action ? <button className="btn primary" type="button" onClick={action.onClick}><Icon name="plus" size={16} />{action.label}</button> : null}</div></div>;
}

export function ErrorBlock({ title, requestId, onRetry }: { title: string; requestId?: string | null; onRetry: () => void }) {
  return <div className="card"><div className="state error" role="alert"><div className="ic"><Icon name="alert" size={24} /></div><h3>{title}</h3><p>Dữ liệu đã có vẫn được giữ. Kiểm tra kết nối rồi thử lại.</p><button className="btn" type="button" onClick={onRetry}><Icon name="refresh" size={16} />Thử lại</button>{requestId ? <span className="rid">Mã yêu cầu {requestId}</span> : null}</div></div>;
}

export function PagePlaceholder({ children }: { children: ReactNode }) {
  return <div className="page scroll"><div className="view-content">{children}</div></div>;
}
