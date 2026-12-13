import { Icon } from "../design/icons";
import { getIndicatorDef, type ActiveIndicator, type IndicatorId } from "./indicators";

export interface IndicatorLegendProps {
  active: readonly ActiveIndicator[];
  onToggleHidden: (id: IndicatorId) => void;
  onRemove: (id: IndicatorId) => void;
}

export function IndicatorLegend({
  active,
  onToggleHidden,
  onRemove,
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
    </div>
  );
}
