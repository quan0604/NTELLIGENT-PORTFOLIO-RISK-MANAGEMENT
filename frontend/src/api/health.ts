export async function checkApiHealth(signal?: AbortSignal): Promise<void> {
  const response = await fetch("/api/v1/health", { signal });

  if (!response.ok) {
    throw new Error(`Health endpoint returned ${response.status}`);
  }

  const payload: unknown = await response.json();
  if (
    typeof payload !== "object" ||
    payload === null ||
    !("status" in payload) ||
    payload.status !== "ok"
  ) {
    throw new Error("Unexpected health response");
  }
}
