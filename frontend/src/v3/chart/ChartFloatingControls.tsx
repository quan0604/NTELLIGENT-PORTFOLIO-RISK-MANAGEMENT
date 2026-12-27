import { Icon } from "../design/icons";

export interface ChartFloatingControlsProps {
  onZoomOut: () => void;
  onZoomIn: () => void;
  onResetView: () => void;
  onScrollToLatest: () => void;
}

export function ChartFloatingControls({
  onZoomOut,
  onZoomIn,
  onResetView,
  onScrollToLatest,
}: ChartFloatingControlsProps) {
  return (
    <div
      className="chart-floating-controls"
      data-chart-floating-controls=""
      role="group"
      aria-label="Điều khiển góc nhìn biểu đồ"
      onPointerDown={(e) => e.stopPropagation()}
      onDoubleClick={(e) => e.stopPropagation()}
    >
      <button
        type="button"
        className="chart-floating-btn"
        data-chart-ctrl="zoom-out"
        aria-label="Thu nhỏ biểu đồ"
        title="Thu nhỏ (−)"
        onClick={(e) => {
          e.stopPropagation();
          onZoomOut();
        }}
      >
        −
      </button>
      <button
        type="button"
        className="chart-floating-btn"
        data-chart-ctrl="zoom-in"
        aria-label="Phóng to biểu đồ"
        title="Phóng to (+)"
        onClick={(e) => {
          e.stopPropagation();
          onZoomIn();
        }}
      >
        +
      </button>
      <span className="chart-floating-sep" aria-hidden="true" />
      <button
        type="button"
        className="chart-floating-btn"
        data-chart-ctrl="reset"
        aria-label="Đặt lại góc nhìn"
        title="Đặt lại góc nhìn"
        onClick={(e) => {
          e.stopPropagation();
          onResetView();
        }}
      >
        <Icon name="refresh" size={14} />
      </button>
      <button
        type="button"
        className="chart-floating-btn"
        data-chart-ctrl="latest"
        aria-label="Về nến mới nhất"
        title="Về nến mới nhất"
        onClick={(e) => {
          e.stopPropagation();
          onScrollToLatest();
        }}
      >
        →|
      </button>
    </div>
  );
}
