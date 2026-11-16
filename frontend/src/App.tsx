import { useEffect, useState } from "react";
import { checkApiHealth } from "./api/health";

type Connection = "checking" | "connected" | "unavailable";

const connectionLabels: Record<Connection, string> = {
  checking: "Đang kiểm tra kết nối API…",
  connected: "Đã kết nối API",
  unavailable: "Chưa kết nối được API",
};

export function App() {
  const [connection, setConnection] = useState<Connection>("checking");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const request = new AbortController();
    const signal = AbortSignal.any([
      request.signal,
      AbortSignal.timeout(5_000),
    ]);

    checkApiHealth(signal).then(
      () => {
        if (!request.signal.aborted) setConnection("connected");
      },
      () => {
        if (!request.signal.aborted) setConnection("unavailable");
      },
    );

    return () => request.abort();
  }, [attempt]);

  return (
    <main className="min-h-screen bg-slate-50 px-6 py-20 font-sans text-slate-950">
      <section className="mx-auto max-w-xl space-y-6">
        <h1 className="text-3xl font-semibold leading-tight">
          Intelligent Portfolio &amp; Risk Management
        </h1>
        <p className="text-slate-700">
          Kiểm tra kết nối giao diện và API trong môi trường phát triển.
        </p>
        <div className="flex flex-wrap items-center gap-4 rounded-lg border border-slate-200 bg-white p-4">
          <p role="status">{connectionLabels[connection]}</p>
          {connection === "unavailable" && (
            <button
              type="button"
              className="rounded-md bg-slate-900 px-3 py-2 text-sm font-medium text-white hover:bg-slate-700"
              onClick={() => {
                setConnection("checking");
                setAttempt((previous) => previous + 1);
              }}
            >
              Thử lại
            </button>
          )}
        </div>
      </section>
    </main>
  );
}
