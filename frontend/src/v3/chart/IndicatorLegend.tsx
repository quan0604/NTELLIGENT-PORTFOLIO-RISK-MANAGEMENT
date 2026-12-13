import { Icon } from "../design/icons";
import { getIndicatorDef, type ActiveIndicator, type IndicatorId } from "./indicators";

export interface IndicatorLegendProps {
  active: readonly ActiveIndicator[];
  activeScriptName?: string | null;
  onToggleHidden: (id: IndicatorId) => void;
  onRemove: (id: IndicatorId) => void;
  onEditScript?: () => void;
  onRemoveScript?: () => void;
}

export function IndicatorLegend({
  active,
  activeScriptName = null,
  onToggleHidden,
  onRemove,
  onEditScript,
  onRemoveScript,
}: IndicatorLegendProps) {
  return (
    <div className="ind-legend" id="indLegend">
      {active.map((item) => {
        const def = getIndicatorDef(item.t);
        if (!def) return null;
        return (
          <span key={item.t} className={`ichip${item.hidden ? " off" : ""}`}>
            <i style={{ background: def.color }} />
            {def.name}
            <button
              type="button"
              aria-label={`${item.hidden ? "Hiện" : "Ẩn"} ${def.name}`}
              onClick={() => onToggleHidden(item.t)}
            >
              <Icon name="eye" size={12} />
            </button>
            <button
              type="button"
              aria-label={`Gỡ ${def.name}`}
              onClick={() => onRemove(item.t)}
            >
              <Icon name="x" size={12} />
            </button>
          </span>
        );
      })}
      {activeScriptName ? (
        <span className="ichip">
          <i style={{ background: "linear-gradient(135deg,#7C5CFF,#2BC4A4)" }} />
          {activeScriptName}
          {onEditScript ? (
            <button type="button" aria-label="Sửa script" onClick={onEditScript}>
              <Icon name="text" size={12} />
            </button>
          ) : null}
          {onRemoveScript ? (
            <button type="button" aria-label="Gỡ script khỏi biểu đồ" onClick={onRemoveScript}>
              <Icon name="x" size={12} />
            </button>
          ) : null}
        </span>
      ) : null}
    </div>
  );
}
