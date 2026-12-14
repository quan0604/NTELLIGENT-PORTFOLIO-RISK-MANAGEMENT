import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "./client";
import { getInstrumentDrawings, putInstrumentDrawings } from "./drawings";
import type { Drawing } from "../v3/chart/drawing/types";

afterEach(() => vi.unstubAllGlobals());

describe("drawings API client", () => {
  it("loads drawings document for an instrument", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      Response.json({ version: 2, drawings: [] }, { status: 200 }),
    );
    vi.stubGlobal("fetch", fetchMock);

    const res = await getInstrumentDrawings(5);
    expect(fetchMock).toHaveBeenCalledWith("/api/v1/instruments/5/drawings", expect.objectContaining({
      credentials: "include",
    }));
    expect(res).toEqual({ version: 2, drawings: [] });
  });

  it("saves drawings with CSRF header and ms Point.t matching ChartEngine Bar.t", async () => {
    const sample: Drawing = {
      id: "drw-1",
      tool: "trend",
      points: [
        { t: 1_765_500_000_000, p: 3020.5 },
        { t: 1_765_500_300_000, p: 3045.25 },
      ],
      style: { color: "#2BC4A4", width: 2, dash: false },
      locked: false,
      hidden: false,
    };
    const fetchMock = vi.fn().mockResolvedValue(
      Response.json({ version: 1, drawings: [sample] }, { status: 200 }),
    );
    vi.stubGlobal("fetch", fetchMock);

    const res = await putInstrumentDrawings(
      5,
      { base_version: 0, drawings: [sample] },
      "csrf-drw-1",
    );

    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe("/api/v1/instruments/5/drawings");
    expect(init.method).toBe("PUT");
    expect(new Headers(init.headers).get("X-CSRF-Token")).toBe("csrf-drw-1");
    expect(JSON.parse(String(init.body))).toEqual({
      base_version: 0,
      drawings: [sample],
    });
    expect(res.version).toBe(1);
    expect(res.drawings[0].points[0].t).toBe(1_765_500_000_000);
  });

  it("propagates 409 drawings_conflict and 413 drawings_too_large as ApiError", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        Response.json(
          { error: { code: "drawings_conflict", message: "Bản vẽ đã được cập nhật." } },
          { status: 409 },
        ),
      ),
    );
    await expect(
      putInstrumentDrawings(5, { base_version: 0, drawings: [] }, "csrf-1"),
    ).rejects.toMatchObject({
      status: 409,
      code: "drawings_conflict",
    } satisfies Partial<ApiError>);

    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        Response.json(
          { error: { code: "drawings_too_large", message: "Tối đa 48 KiB." } },
          { status: 413 },
        ),
      ),
    );
    await expect(
      putInstrumentDrawings(5, { base_version: 1, drawings: [] }, "csrf-1"),
    ).rejects.toMatchObject({
      status: 413,
      code: "drawings_too_large",
    } satisfies Partial<ApiError>);
  });
});
