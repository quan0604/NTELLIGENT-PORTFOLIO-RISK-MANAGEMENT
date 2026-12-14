import { ApiError, messageWithRequestId } from "../../../api/client";
import type { DrawingsDocument, DrawingsPutPayload } from "../../../api/drawings";
import type { Drawing } from "./types";

export interface DrawingsLoadState {
  loading: boolean;
  error: boolean;
}

export interface DrawingsSyncDeps {
  getDrawings: (instrumentId: number | string, signal?: AbortSignal) => Promise<DrawingsDocument>;
  putDrawings: (
    instrumentId: number | string,
    payload: DrawingsPutPayload,
    csrfToken: string,
    signal?: AbortSignal,
  ) => Promise<DrawingsDocument>;
  onItems: (key: string, items: Drawing[]) => void;
  onLoadState: (key: string, state: DrawingsLoadState) => void;
  onToast: (title: string, description: string, tone?: "normal" | "warn") => void;
}

interface SessionState {
  key: string;
  userId: string;
  instrumentId: number | string;
  csrfToken: string | null;
  loaded: boolean;
  loading: boolean;
  loadError: boolean;
  serverVersion: number;
  draft: Drawing[];
  deletedIds: Set<string>;
  dirty: boolean;
  draftSeq: number;
  loadSeq: number;
  inFlightPut: boolean;
  pendingFlush: boolean;
  debounceTimer: ReturnType<typeof setTimeout> | null;
  loadCtrl: AbortController | null;
  putCtrl: AbortController | null;
  disposed: boolean;
}

function cloneDrawings(items: readonly Drawing[]): Drawing[] {
  return items.map((d) => ({
    ...d,
    points: d.points.map((p) => ({ ...p })),
    style: { ...d.style },
  }));
}

export class DrawingsSyncManager {
  private readonly deps: DrawingsSyncDeps;
  private readonly sessions = new Map<string, SessionState>();
  private currentUserId: string | null = null;
  private activeKey: string | null = null;

  constructor(deps: DrawingsSyncDeps) {
    this.deps = deps;
  }

  getActiveKey(): string | null {
    return this.activeKey;
  }

  getCurrentItems(key: string | null): Drawing[] {
    if (!key) return [];
    return this.sessions.get(key)?.draft ?? [];
  }

  activateSession(
    userId: string | null,
    instrumentId: number | string | null,
    csrfToken: string | null,
  ): void {
    const prevKey = this.activeKey;
    const prevSession = prevKey ? this.sessions.get(prevKey) ?? null : null;

    // Account switch or logout: abort and discard all prior sessions immediately.
    if (this.currentUserId !== userId) {
      this.abortAllSessions();
      this.currentUserId = userId;
    } else if (prevSession && (!instrumentId || prevKey !== `${userId}::${instrumentId}`)) {
      // Switching instrument within the SAME account: protect unsaved draft by flushing in background.
      if (prevSession.debounceTimer !== null) {
        globalThis.clearTimeout(prevSession.debounceTimer);
        prevSession.debounceTimer = null;
      }
      prevSession.loadCtrl?.abort();
      prevSession.loadCtrl = null;
      prevSession.loading = false;
      prevSession.loadSeq += 1;
      if (prevSession.loaded && !prevSession.loadError && prevSession.dirty && prevSession.csrfToken) {
        this.flushSession(prevSession);
      }
    }

    if (!userId || instrumentId === null || instrumentId === undefined) {
      this.activeKey = null;
      return;
    }

    const nextKey = `${userId}::${instrumentId}`;
    this.activeKey = nextKey;

    let session = this.sessions.get(nextKey);
    if (!session || session.disposed) {
      session = {
        key: nextKey,
        userId,
        instrumentId,
        csrfToken,
        loaded: false,
        loading: false,
        loadError: false,
        serverVersion: 0,
        draft: [],
        deletedIds: new Set<string>(),
        dirty: false,
        draftSeq: 0,
        loadSeq: 0,
        inFlightPut: false,
        pendingFlush: false,
        debounceTimer: null,
        loadCtrl: null,
        putCtrl: null,
        disposed: false,
      };
      this.sessions.set(nextKey, session);
    } else {
      session.csrfToken = csrfToken;
    }

    // If this session already has an in-flight PUT or dirty draft from a quick switch back,
    // keep the current draft visible while refreshing/loading cleanly.
    this.deps.onItems(nextKey, session.draft);
    if (!session.loaded && !session.loading) {
      this.startLoad(session);
    } else if (session.loaded) {
      if (!session.dirty && !session.inFlightPut && !session.loading) {
        session.draftSeq = 0;
        session.deletedIds.clear();
        this.startLoad(session);
      } else {
        this.deps.onLoadState(nextKey, { loading: session.loading, error: session.loadError });
      }
    }
  }

  retryLoad(): void {
    if (!this.activeKey) return;
    const session = this.sessions.get(this.activeKey);
    if (!session || session.disposed || session.loading) return;
    this.startLoad(session);
  }

  scheduleSave(nextDrawings: Drawing[]): void {
    if (!this.activeKey) return;
    const session = this.sessions.get(this.activeKey);
    if (!session || session.disposed) return;

    const cloned = cloneDrawings(nextDrawings);
    const nextIds = new Set(cloned.map((d) => d.id));
    for (const prev of session.draft) {
      if (!nextIds.has(prev.id)) {
        session.deletedIds.add(prev.id);
      }
    }
    for (const id of nextIds) {
      session.deletedIds.delete(id);
    }
    session.draft = cloned;
    session.draftSeq += 1;
    session.dirty = true;
    this.deps.onItems(session.key, cloned);

    if (session.debounceTimer !== null) {
      globalThis.clearTimeout(session.debounceTimer);
      session.debounceTimer = null;
    }
    if (!session.csrfToken) return;

    session.debounceTimer = globalThis.setTimeout(() => {
      session.debounceTimer = null;
      this.flushSession(session);
    }, 800);
  }

  dispose(): void {
    this.abortAllSessions();
    this.currentUserId = null;
    this.activeKey = null;
  }

  private abortAllSessions(): void {
    for (const session of this.sessions.values()) {
      session.disposed = true;
      if (session.debounceTimer !== null) {
        globalThis.clearTimeout(session.debounceTimer);
        session.debounceTimer = null;
      }
      session.loadCtrl?.abort();
      session.loadCtrl = null;
      session.putCtrl?.abort();
      session.putCtrl = null;
    }
    this.sessions.clear();
  }

  private startLoad(session: SessionState): void {
    session.loadCtrl?.abort();
    const ctrl = new AbortController();
    const seq = ++session.loadSeq;
    session.loadCtrl = ctrl;
    session.loading = true;
    session.loadError = false;
    if (this.activeKey === session.key) {
      this.deps.onLoadState(session.key, { loading: true, error: false });
    }

    this.deps
      .getDrawings(session.instrumentId, ctrl.signal)
      .then((doc) => {
        if (
          session.disposed
          || ctrl.signal.aborted
          || session.loadSeq !== seq
          || this.currentUserId !== session.userId
        ) {
          return;
        }
        session.loading = false;
        session.loadError = false;

        // Ignore stale GET responses older than a server version already confirmed via PUT.
        if (session.loaded && doc.version < session.serverVersion) {
          if (this.activeKey === session.key) {
            this.deps.onLoadState(session.key, { loading: false, error: false });
          }
          return;
        }

        // If another session updated the server while local had unsaved edits, treat as conflict
        // and adopt server state instead of overwriting the other session's changes.
        if (session.loaded && session.dirty && doc.version > session.serverVersion) {
          if (session.inFlightPut) {
            // Let the in-flight PUT resolve (it will either succeed with its own version or return 409).
            if (this.activeKey === session.key) {
              this.deps.onLoadState(session.key, { loading: false, error: false });
            }
            return;
          }
          if (session.debounceTimer !== null) {
            globalThis.clearTimeout(session.debounceTimer);
            session.debounceTimer = null;
          }
          session.serverVersion = doc.version;
          session.draft = cloneDrawings(doc.drawings);
          session.dirty = false;
          session.draftSeq = 0;
          session.deletedIds.clear();
          session.pendingFlush = false;
          if (this.activeKey === session.key) {
            this.deps.onItems(session.key, session.draft);
            this.deps.onLoadState(session.key, { loading: false, error: false });
            this.deps.onToast(
              "Bản vẽ đã thay đổi ở nơi khác",
              "Đã tải lại phiên bản mới nhất; thay đổi cục bộ chưa được lưu.",
              "warn",
            );
          }
          return;
        }

        session.loaded = true;
        session.serverVersion = doc.version;

        if (session.draftSeq === 0) {
          session.draft = cloneDrawings(doc.drawings);
          session.dirty = false;
          session.deletedIds.clear();
        } else {
          const localIds = new Set(session.draft.map((d) => d.id));
          const merged = [
            ...cloneDrawings(
              doc.drawings.filter((d) => !localIds.has(d.id) && !session.deletedIds.has(d.id)),
            ),
            ...session.draft,
          ];
          session.draft = merged;
          session.dirty = true;
        }

        if (this.activeKey === session.key) {
          this.deps.onItems(session.key, session.draft);
          this.deps.onLoadState(session.key, { loading: false, error: false });
        }

        if (session.dirty && session.debounceTimer === null) {
          this.flushSession(session);
        }
      })
      .catch((err) => {
        if (
          session.disposed
          || ctrl.signal.aborted
          || session.loadSeq !== seq
          || this.currentUserId !== session.userId
        ) {
          return;
        }
        session.loading = false;
        session.loadError = true;
        if (this.activeKey === session.key) {
          this.deps.onLoadState(session.key, { loading: false, error: true });
          this.deps.onToast(
            "Không tải được nét vẽ",
            messageWithRequestId(err, "Vui lòng thử lại."),
            "warn",
          );
        }
      })
      .finally(() => {
        if (session.loadCtrl === ctrl) {
          session.loadCtrl = null;
        }
      });
  }

  private flushSession(session: SessionState): void {
    if (session.disposed || this.currentUserId !== session.userId) return;
    if (!session.loaded || session.loadError || !session.dirty || !session.csrfToken) return;

    if (session.inFlightPut) {
      session.pendingFlush = true;
      return;
    }

    session.inFlightPut = true;
    session.pendingFlush = false;
    const sentSeq = session.draftSeq;
    const sentDrawings = cloneDrawings(session.draft);
    const baseVersion = session.serverVersion;

    const ctrl = new AbortController();
    session.putCtrl = ctrl;

    this.deps
      .putDrawings(
        session.instrumentId,
        { base_version: baseVersion, drawings: sentDrawings },
        session.csrfToken,
        ctrl.signal,
      )
      .then((saved) => {
        session.inFlightPut = false;
        if (session.putCtrl === ctrl) session.putCtrl = null;
        if (session.disposed || ctrl.signal.aborted || this.currentUserId !== session.userId) {
          return;
        }

        session.serverVersion = saved.version;
        if (session.draftSeq === sentSeq) {
          session.draft = cloneDrawings(saved.drawings);
          session.dirty = false;
          session.deletedIds.clear();
          if (this.activeKey === session.key) {
            this.deps.onItems(session.key, session.draft);
          }
        } else {
          // Newer local edits occurred while PUT was in flight; serialize next PUT with updated version.
          session.dirty = true;
          this.flushSession(session);
        }
      })
      .catch((err) => {
        session.inFlightPut = false;
        if (session.putCtrl === ctrl) session.putCtrl = null;
        if (session.disposed || ctrl.signal.aborted || this.currentUserId !== session.userId) {
          return;
        }

        if (err instanceof ApiError && err.code === "drawings_conflict") {
          session.pendingFlush = false;
          if (this.activeKey === session.key) {
            this.deps.onToast(
              "Bản vẽ đã thay đổi ở nơi khác",
              "Đang tải lại phiên bản nét vẽ mới nhất.",
              "warn",
            );
          }
          session.draftSeq = 0;
          session.dirty = false;
          session.deletedIds.clear();
          session.loaded = false;
          this.startLoad(session);
          return;
        }

        if (this.activeKey === session.key) {
          this.deps.onToast(
            "Không lưu được nét vẽ",
            messageWithRequestId(err, "Vui lòng thử lại."),
            "warn",
          );
        }
      });
  }
}
