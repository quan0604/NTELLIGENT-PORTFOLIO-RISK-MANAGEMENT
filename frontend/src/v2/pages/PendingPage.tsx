import { EmptyState } from "../components/States";
import type { NavItem } from "../App";

/** Trang của các mục điều hướng chưa thuộc L1. Hiện trạng thái rõ ràng thay vì trang trống. */
export function PendingPage({ title, slice }: { title: string; slice: NavItem["slice"] }) {
  return (
    <div className="v2-page">
      <header className="v2-page-head">
        <h1>{title}</h1>
      </header>
      <EmptyState
        title="Mục này chưa mở trong lát L1"
        body={`Nội dung thuộc lát ${slice} của G-UI1. Khung và trạng thái dùng chung đã sẵn sàng để nối vào.`}
      />
    </div>
  );
}
