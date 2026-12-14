import type { Drawing } from "../v3/chart/drawing/types";
import { apiRequest } from "./client";

export interface DrawingsDocument {
  version: number;
  drawings: Drawing[];
}

export interface DrawingsPutPayload {
  base_version: number;
  drawings: Drawing[];
}

export function getInstrumentDrawings(
  instrumentId: number | string,
  signal?: AbortSignal,
): Promise<DrawingsDocument> {
  return apiRequest<DrawingsDocument>(
    `/instruments/${encodeURIComponent(String(instrumentId))}/drawings`,
    { signal },
  );
}

export function putInstrumentDrawings(
  instrumentId: number | string,
  payload: DrawingsPutPayload,
  csrfToken: string,
  signal?: AbortSignal,
): Promise<DrawingsDocument> {
  return apiRequest<DrawingsDocument>(
    `/instruments/${encodeURIComponent(String(instrumentId))}/drawings`,
    {
      method: "PUT",
      body: payload,
      csrfToken,
      signal,
    },
  );
}
