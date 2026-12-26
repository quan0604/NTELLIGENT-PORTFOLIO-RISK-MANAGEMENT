export const DEFAULT_DOCK_HEIGHT = 240;
export const MIN_DOCK_HEIGHT = 120;
export const COLLAPSE_DOCK_THRESHOLD = 84;
export const MIN_CHART_HEIGHT = 180;

export const DEFAULT_SIDE_WIDTH = 340;
export const MIN_SIDE_WIDTH = 260;
export const MAX_SIDE_WIDTH = 560;
export const MIN_CHART_WIDTH = 360;

const DOCK_HEADER_HEIGHT = 40;
const RAIL_WIDTH = 48;

const DOCK_HEIGHT_STORAGE_KEY = "v3-ws-dock-h";
const SIDE_WIDTH_STORAGE_KEY = "v3-ws-side-w";

export function clampDockHeight(raw: number, containerHeight: number): number {
  if (!Number.isFinite(raw)) {
    return DEFAULT_DOCK_HEIGHT;
  }
  const rounded = Math.round(raw);
  if (!Number.isFinite(containerHeight) || containerHeight <= 0) {
    return Math.max(MIN_DOCK_HEIGHT, rounded);
  }
  const maxAllowed = Math.max(
    MIN_DOCK_HEIGHT,
    Math.floor(containerHeight - MIN_CHART_HEIGHT - DOCK_HEADER_HEIGHT),
  );
  return Math.min(maxAllowed, Math.max(MIN_DOCK_HEIGHT, rounded));
}

export function resolveDockDrag(
  startHeight: number,
  deltaY: number,
  containerHeight: number,
): { collapsed: boolean; height: number } {
  const safeStart = Number.isFinite(startHeight) && startHeight > 0 ? startHeight : DEFAULT_DOCK_HEIGHT;
  const safeDelta = Number.isFinite(deltaY) ? deltaY : 0;
  // Dragging down (positive deltaY) shrinks the bottom dock; dragging up grows it.
  const nextRaw = safeStart - safeDelta;
  if (nextRaw < COLLAPSE_DOCK_THRESHOLD) {
    return {
      collapsed: true,
      height: clampDockHeight(Math.max(DEFAULT_DOCK_HEIGHT, safeStart), containerHeight),
    };
  }
  return {
    collapsed: false,
    height: clampDockHeight(nextRaw, containerHeight),
  };
}

export function clampSideWidth(raw: number, containerWidth: number): number {
  if (!Number.isFinite(raw)) {
    return DEFAULT_SIDE_WIDTH;
  }
  const rounded = Math.round(raw);
  if (!Number.isFinite(containerWidth) || containerWidth <= 0) {
    return Math.min(MAX_SIDE_WIDTH, Math.max(MIN_SIDE_WIDTH, rounded));
  }
  const maxByContainer = Math.floor(containerWidth - RAIL_WIDTH - MIN_CHART_WIDTH);
  const maxAllowed = Math.max(MIN_SIDE_WIDTH, Math.min(MAX_SIDE_WIDTH, maxByContainer));
  return Math.min(maxAllowed, Math.max(MIN_SIDE_WIDTH, rounded));
}

function readStoredNumber(key: string): number | null {
  try {
    const raw = globalThis.localStorage?.getItem(key);
    if (raw === null || raw === undefined || raw.trim() === "") {
      return null;
    }
    const parsed = Number(raw);
    if (!Number.isFinite(parsed) || parsed <= 0) {
      return null;
    }
    return parsed;
  } catch {
    return null;
  }
}

function writeStoredNumber(key: string, value: number): void {
  if (!Number.isFinite(value)) {
    return;
  }
  try {
    globalThis.localStorage?.setItem(key, String(Math.round(value)));
  } catch {
    // Ignore storage quota or security errors in restricted contexts.
  }
}

export function loadDockHeight(fallback: number = DEFAULT_DOCK_HEIGHT): number {
  const stored = readStoredNumber(DOCK_HEIGHT_STORAGE_KEY);
  if (stored === null) {
    return fallback;
  }
  return Math.max(MIN_DOCK_HEIGHT, Math.round(stored));
}

export function saveDockHeight(height: number): void {
  if (!Number.isFinite(height)) {
    return;
  }
  writeStoredNumber(DOCK_HEIGHT_STORAGE_KEY, Math.max(MIN_DOCK_HEIGHT, height));
}

export function loadSideWidth(fallback: number = DEFAULT_SIDE_WIDTH): number {
  const stored = readStoredNumber(SIDE_WIDTH_STORAGE_KEY);
  if (stored === null) {
    return fallback;
  }
  return Math.min(MAX_SIDE_WIDTH, Math.max(MIN_SIDE_WIDTH, Math.round(stored)));
}

export function saveSideWidth(width: number): void {
  if (!Number.isFinite(width)) {
    return;
  }
  writeStoredNumber(
    SIDE_WIDTH_STORAGE_KEY,
    Math.min(MAX_SIDE_WIDTH, Math.max(MIN_SIDE_WIDTH, width)),
  );
}
