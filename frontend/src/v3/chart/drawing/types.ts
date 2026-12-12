export const TOOL_IDS = [
  'trend', 'horizontal', 'ray', 'extended', 'vertical', 'parallel-channel', 'regression-channel',
  'pitchfork', 'schiff-pitchfork', 'fib-retracement', 'fib-extension', 'fib-fan', 'gann-fan',
  'gann-box', 'rectangle', 'ellipse', 'triangle', 'text', 'flag',
] as const;

export type ToolId = (typeof TOOL_IDS)[number];
export type Point = { t: number; p: number };
export type Drawing = {
  id: string;
  tool: ToolId;
  points: Point[];
  style: { color: string; width: number; dash: boolean };
  locked: boolean;
  hidden: boolean;
  text?: string;
};
