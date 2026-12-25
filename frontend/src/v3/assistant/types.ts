import type { SuggestedAction } from "../../api/aiChat";
import type { AssistantSummary } from "../../api/assistant";
import type { WsInterval } from "../../api/workspace";
import type { RangePreset } from "../../v2/workspace/workspace-model";
import type { DockTab } from "../chart/Dock";
import type { ChartType } from "../chart/engine/draw";
import type { IndicatorId } from "../chart/indicators";

export type ChartCommand =
  | {
      kind: "view";
      symbol?: string;
      interval?: WsInterval;
      range?: RangePreset;
      chart_type?: ChartType;
      reset_view?: boolean;
    }
  | {
      kind: "indicator";
      action: "enable" | "disable" | "toggle";
      indicators: IndicatorId[];
    }
  | {
      kind: "price_action";
      action: "enable" | "disable" | "toggle";
      features: ("fvg" | "orderBlock" | "liquidity")[];
    }
  | {
      kind: "draw_horizontal";
      price: number;
      targetSymbol?: string;
    }
  | {
      kind: "open_dock";
      tab: DockTab;
    }
  | {
      kind: "open_replay";
      targetSymbol?: string;
    }
  | {
      kind: "refresh_alerts";
    }
  | {
      kind: "propose_script";
      proposal: { kind: "indicator" | "strategy"; name: string; code: string; summary?: string };
    };

export interface ChartCommandItem {
  id: number;
  command: ChartCommand;
}

export type ActionCardStatus = "idle" | "running" | "done" | "error" | "dismissed";

export interface SkillExecutionResult {
  ok: boolean;
  message: string;
  summary?: AssistantSummary;
  openProfileHint?: boolean;
}

export interface ChatMessageItem {
  id: string;
  role: "user" | "assistant";
  content: string;
  streaming?: boolean;
  sources?: string[];
  disclaimer?: string | null;
  guardBlocked?: boolean;
  error?: string | null;
  suggestedAction?: SuggestedAction | null;
  actionStatus?: ActionCardStatus;
  actionResult?: SkillExecutionResult | null;
}
