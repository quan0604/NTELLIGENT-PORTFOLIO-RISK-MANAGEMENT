import { describe, expect, it, vi } from "vitest";
import { advanceSessionGeneration, ApiError } from "../../api/client";
import type { AuthSession } from "../../api/types";
import { refreshSessionIfCurrent } from "./session-lifecycle";

const session: AuthSession = {
  user: { id: "a", email: "a@example.test", display_name: "A", role: "user" },
  csrf_token: "csrf-a",
  session_expires_at: "2030-01-01T00:00:00Z",
};

function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (error: unknown) => void;
  const promise = new Promise<T>((res, rej) => { resolve = res; reject = rej; });
  return { promise, resolve, reject };
}

describe("CSRF session refresh isolation", () => {
  it("applies a refresh for the current session", async () => {
    const success = vi.fn();
    const failure = vi.fn();
    await refreshSessionIfCurrent(success, failure, async () => session);
    expect(success).toHaveBeenCalledWith(session);
    expect(failure).not.toHaveBeenCalled();
  });

  it("reports a current refresh failure to the provider", async () => {
    const success = vi.fn();
    const failure = vi.fn();
    const error = new ApiError(503);
    await refreshSessionIfCurrent(success, failure, async () => { throw error; });
    expect(success).not.toHaveBeenCalled();
    expect(failure).toHaveBeenCalledWith(error);
  });

  it.each(["success", "failure"] as const)("ignores a late A refresh %s after B and a new A login", async (outcome) => {
    const pending = deferred<AuthSession>();
    const success = vi.fn();
    const failure = vi.fn();
    const refresh = refreshSessionIfCurrent(success, failure, () => pending.promise);
    advanceSessionGeneration(); // logout A
    advanceSessionGeneration(); // login B
    advanceSessionGeneration(); // logout B
    advanceSessionGeneration(); // login A again
    if (outcome === "success") pending.resolve(session);
    else pending.reject(new ApiError(401, { code: "session_expired", message: "Lỗi cũ của A" }));
    await refresh;
    expect(success).not.toHaveBeenCalled();
    expect(failure).not.toHaveBeenCalled();
  });
});
