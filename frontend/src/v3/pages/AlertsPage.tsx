import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ApiError, apiRequest, messageWithRequestId } from "../../api/client";
import {
  cancelPriceAlert,
  getAlertLog,
  listPriceAlerts,
  type InstrumentRow,
  type PriceAlert,
} from "../../api/workspace";
import {
  ASSET_KINDS,
  RSI_KINDS,
  SMA_KINDS,
  newRuleBody,
  ruleDetail,
} from "../../v2/market/alert-form";
import { AlertLogRow } from "../components/AlertLogRow";
import type { QuoteEvent } from "../../v2/workspace/live-model";
import { nf, pct } from "../design/format";
import { Icon } from "../design/icons";
import { staggerIn, syncPills } from "../design/motion";
import type { RouteId, RouteParams } from "../router";
import { Empty, ErrorBlock, Loading } from "../shell/States";
import { AlertDrawer } from "./AlertDrawer";
import { getProfileSettings, type ProfileSettings } from "./profile-api";

export interface AlertRuleRow {
  id: string;
  kind: string;
  threshold: string;
  window_days?: number | null;
  asset_id?: string | null;
  portfolio_id?: string | null;
  channels: string[];
  enabled: boolean;
}

const RULE_KIND_LABELS: Record<string, string> = {
  price_above_sma: "Giá cắt lên SMA",
  price_below_sma: "Giá cắt xuống SMA",
  rsi_above: "RSI vượt ngưỡng",
  rsi_below: "RSI dưới ngưỡng",
  price_change: "Biến động giá (%)",
  drawdown: "Sụt giảm danh mục (%)",
  sync_failed: "Lỗi đồng bộ dữ liệu",
};

type AlertsTab = "active" | "log" | "indicator";

export interface AlertsPageProps {
  csrfToken: string | null;
  instruments: InstrumentRow[];
  liveQuotes?: Record<number, QuoteEvent>;
  selectedPortfolioId: string | null;
  userEmail?: string | null;
  onNavigate: (id: RouteId, params?: RouteParams) => void;
  onToast: (title: string, body?: string, tone?: "normal" | "warn") => void;
  externalRefreshTick?: number;
  initialData?: {
    alerts: PriceAlert[];
    log: PriceAlert[];
    rules: AlertRuleRow[];
    profileSettings?: ProfileSettings | null;
  };
}

export function AlertsPage({
  csrfToken,
  instruments,
  liveQuotes = {},
  selectedPortfolioId,
  userEmail,
  onNavigate,
  onToast,
  externalRefreshTick = 0,
  initialData,
}: AlertsPageProps) {
  const [tab, setTab] = useState<AlertsTab>("active");
  const [alerts, setAlerts] = useState<PriceAlert[]>(initialData?.alerts ?? []);
  const [log, setLog] = useState<PriceAlert[]>(initialData?.log ?? []);
  const [rules, setRules] = useState<AlertRuleRow[]>(initialData?.rules ?? []);
  const [profileSettings, setProfileSettings] = useState<ProfileSettings | null>(
    initialData?.profileSettings ?? null,
  );
  const [loading, setLoading] = useState(!initialData);
  const [error, setError] = useState<{ requestId?: string | null } | null>(null);
  const [reloadTick, setReloadTick] = useState(0);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [cancellingId, setCancellingId] = useState<number | null>(null);

  // Indicator rule form state
  const [ruleKind, setRuleKind] = useState<string>("price_above_sma");
  const [ruleWindowDays, setRuleWindowDays] = useState<20 | 50 | 200>(50);
  const [ruleThreshold, setRuleThreshold] = useState("70");
  const [ruleAssetId, setRuleAssetId] = useState<string>("");
  const [ruleSaving, setRuleSaving] = useState(false);
  const [ruleError, setRuleError] = useState<string | null>(null);

  const rootRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!ruleAssetId && instruments.length > 0) {
      const firstWithAsset = instruments.find((i) => i.asset_id != null) ?? instruments[0];
      if (firstWithAsset?.asset_id) setRuleAssetId(String(firstWithAsset.asset_id));
    }
  }, [instruments, ruleAssetId]);

  useEffect(() => {
    if (rootRef.current) {
      syncPills(rootRef.current);
      staggerIn(rootRef.current);
    }
  }, [tab, alerts.length, log.length, rules.length, loading]);

  useEffect(() => {
    if (initialData) return;
    const controller = new AbortController();
    setLoading(true);
    setError(null);

    Promise.all([
      listPriceAlerts("active", controller.signal),
      getAlertLog(controller.signal),
      apiRequest<{ items: AlertRuleRow[] }>("/alert-rules", { signal: controller.signal }).catch(() => ({
        items: [] as AlertRuleRow[],
      })),
      getProfileSettings(controller.signal).catch(() => null),
    ])
      .then(([activeRes, logRes, rulesRes, profileRes]) => {
        if (controller.signal.aborted) return;
        setAlerts(activeRes);
        setLog(logRes);
        setRules(rulesRes.items);
        setProfileSettings(profileRes);
        setLoading(false);
      })
      .catch((err: unknown) => {
        if (controller.signal.aborted) return;
        setError({ requestId: err instanceof ApiError ? err.requestId : null });
        setLoading(false);
      });

    return () => controller.abort();
  }, [reloadTick, externalRefreshTick, initialData]);

  const instrumentById = useMemo(() => {
    const map = new Map<number, InstrumentRow>();
    for (const inst of instruments) {
      map.set(inst.id, inst);
    }
    return map;
  }, [instruments]);

  const failedEmailAlert = useMemo(
    () => log.find((item) => item.email_status === "failed") ?? null,
    [log],
  );

  const handleCancel = useCallback(
    async (alert: PriceAlert) => {
      if (!csrfToken || cancellingId !== null) return;
      setCancellingId(alert.id);
      try {
        await cancelPriceAlert(alert.id, csrfToken);
        setAlerts((prev) => prev.filter((item) => item.id !== alert.id));
        onToast("Đã hủy cảnh báo", `Đã hủy cảnh báo ${alert.symbol}.`);
      } catch (err) {
        onToast("Không hủy được cảnh báo", messageWithRequestId(err, "Vui lòng thử lại."), "warn");
      } finally {
        setCancellingId(null);
      }
    },
    [csrfToken, cancellingId, onToast],
  );

  const handleCreateRule = async () => {
    if (!csrfToken || ruleSaving) return;
    setRuleError(null);
    setRuleSaving(true);
    try {
      const body = newRuleBody({
        kind: ruleKind,
        threshold: ruleThreshold,
        windowDays: ruleWindowDays,
        assetId: ruleAssetId,
        portfolioId: selectedPortfolioId,
        channels: ["in_app", "email"],
      });
      const created = await apiRequest<AlertRuleRow>("/alert-rules", {
        method: "POST",
        body,
        csrfToken,
      });
      setRules((prev) => [created, ...prev]);
      onToast("Đã tạo quy tắc chỉ báo", RULE_KIND_LABELS[ruleKind] ?? ruleKind);
    } catch (err) {
      setRuleError(messageWithRequestId(err, "Không tạo được quy tắc chỉ báo."));
    } finally {
      setRuleSaving(false);
    }
  };

  const handleToggleRule = async (rule: AlertRuleRow) => {
    if (!csrfToken) return;
    try {
      const updated = await apiRequest<AlertRuleRow>(`/alert-rules/${encodeURIComponent(rule.id)}`, {
        method: "PATCH",
        csrfToken,
        body: { enabled: !rule.enabled },
      });
      setRules((prev) => prev.map((r) => (r.id === rule.id ? updated : r)));
    } catch (err) {
      onToast("Không cập nhật được quy tắc", messageWithRequestId(err, "Vui lòng thử lại."), "warn");
    }
  };

  if (loading) return <Loading label="Đang tải cảnh báo" />;
  if (error) {
    return (
      <ErrorBlock
        title="Không tải được cảnh báo"
        requestId={error.requestId}
        onRetry={() => setReloadTick((tick) => tick + 1)}
      />
    );
  }

  return (
    <div ref={rootRef}>
      <div style={{ display: "flex", gap: 10, alignItems: "center", marginBottom: 14, flexWrap: "wrap" }}>
        <div className="seg" role="tablist" aria-label="Lọc cảnh báo">
          <button
            type="button"
            role="tab"
            aria-selected={tab === "active"}
            onClick={() => setTab("active")}
          >
            Đang chạy <span className="num mut">{alerts.length}</span>
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={tab === "log"}
            onClick={() => setTab("log")}
          >
            Đã kích hoạt <span className="num mut">{log.length}</span>
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={tab === "indicator"}
            onClick={() => setTab("indicator")}
          >
            Theo chỉ báo
          </button>
        </div>
        <div className="grow" />
        <button type="button" className="btn primary" onClick={() => setDrawerOpen(true)}>
          <Icon name="plus" size={16} />
          Tạo cảnh báo
        </button>
      </div>

      {failedEmailAlert ? (
        <div className="banner warn" role="status" style={{ marginBottom: 12 }}>
          <Icon name="warn" size={18} />
          <div>
            <b>Một email cảnh báo gửi lỗi</b> ({failedEmailAlert.symbol}). Thông báo trong ứng dụng vẫn còn.{" "}
            <a
              href="#/ho-so"
              style={{ color: "var(--warn)" }}
              onClick={(e) => {
                e.preventDefault();
                onNavigate("ho-so");
              }}
            >
              Kiểm tra cài đặt email
            </a>
          </div>
        </div>
      ) : null}

      {tab === "active" ? (
        <div className="grid2" style={{ marginTop: 0 }}>
          <section className="card">
            <div className="card-h">
              <h2>Cảnh báo giá đang chạy</h2>
            </div>
            {alerts.length === 0 ? (
              <div className="card-b">
                <Empty
                  title="Chưa có cảnh báo nào"
                  body="Đặt cảnh báo giá để nhận email khi giá chạm mức bạn chọn."
                  icon="bell"
                  action={{ label: "Tạo cảnh báo", onClick: () => setDrawerOpen(true) }}
                />
              </div>
            ) : (
              <table className="tbl" style={{ marginTop: 8 }}>
                <thead>
                  <tr>
                    <th>Mã</th>
                    <th>Điều kiện</th>
                    <th className="r">Giá hiện tại</th>
                    <th className="r">Còn cách</th>
                    <th>Gửi tới</th>
                    <th />
                  </tr>
                </thead>
                <tbody>
                  {alerts.map((alert) => {
                    const inst = instrumentById.get(alert.instrument_id);
                    const quote = liveQuotes[alert.instrument_id];
                    const matchingQuote = quote && quote.source === alert.source ? quote : null;
                    const lastPrice = matchingQuote ? Number(matchingQuote.price) : NaN;
                    const targetNum = Number(alert.target_price);
                    const decimals = inst?.price_decimals ?? (Number.isFinite(targetNum) && targetNum >= 100 ? 2 : 4);
                    const hasLiveQuote = Number.isFinite(lastPrice) && lastPrice > 0;
                    const dist = hasLiveQuote && Number.isFinite(targetNum)
                      ? ((targetNum - lastPrice) / lastPrice) * 100
                      : null;

                    return (
                      <tr key={alert.id}>
                        <td><b>{alert.symbol}</b></td>
                        <td>
                          {alert.direction === "cross_up" ? "Cắt lên" : "Cắt xuống"}{" "}
                          <span className="num">
                            {Number.isFinite(targetNum) ? nf(targetNum, decimals) : alert.target_price}
                          </span>
                        </td>
                        <td className="r num">
                          {hasLiveQuote ? nf(lastPrice, decimals) : "—"}
                        </td>
                        <td className={`r num ${dist === null ? "" : dist >= 0 ? "up" : "dn"}`}>
                          {dist !== null ? pct(dist) : "—"}
                        </td>
                        <td>
                          {profileSettings ? (
                            profileSettings.notify_email || profileSettings.notify_in_app ? (
                              <>
                                {profileSettings.notify_email ? (
                                  <span className="chip"><Icon name="mail" size={12} /> Email</span>
                                ) : null}{" "}
                                {profileSettings.notify_in_app ? (
                                  <span className="chip"><Icon name="bell" size={12} /> App</span>
                                ) : null}
                              </>
                            ) : (
                              <span className="chip mut">Đang tắt</span>
                            )
                          ) : (
                            <span className="chip mut">Theo Hồ sơ</span>
                          )}
                        </td>
                        <td className="r">
                          <button
                            type="button"
                            className="btn sm ghost danger"
                            disabled={cancellingId === alert.id}
                            onClick={() => { void handleCancel(alert); }}
                          >
                            Hủy
                          </button>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            )}
          </section>

          <section className="card">
            <div className="card-h">
              <h2>Nhật ký thông báo</h2>
            </div>
            <div className="card-b" style={{ padding: "8px 0" }}>
              {log.length === 0 ? (
                <p className="mut" style={{ margin: "12px 16px" }}>Chưa có cảnh báo nào được kích hoạt.</p>
              ) : (
                log.map((item) => <AlertLogRow key={item.id} alert={item} />)
              )}
            </div>
          </section>
        </div>
      ) : tab === "log" ? (
        <section className="card">
          <div className="card-h">
            <h2>Nhật ký thông báo</h2>
          </div>
          <div className="card-b" style={{ padding: "8px 0" }}>
            {log.length === 0 ? (
              <p className="mut" style={{ margin: "12px 16px" }}>Chưa có cảnh báo nào được kích hoạt.</p>
            ) : (
              log.map((item) => <AlertLogRow key={item.id} alert={item} />)
            )}
          </div>
        </section>
      ) : (
        <div className="grid2" style={{ marginTop: 0 }}>
          <section className="card">
            <div className="card-h">
              <h2>Quy tắc theo chỉ báo</h2>
            </div>
            <div className="card-b" style={{ display: "flex", flexDirection: "column", gap: 12 }}>
              <div className="field">
                <label htmlFor="ind-kind">Loại quy tắc</label>
                <select
                  id="ind-kind"
                  className="input"
                  value={ruleKind}
                  onChange={(e) => setRuleKind(e.target.value)}
                >
                  {Object.entries(RULE_KIND_LABELS).map(([k, label]) => (
                    <option key={k} value={k}>{label}</option>
                  ))}
                </select>
              </div>

              {ASSET_KINDS.includes(ruleKind) ? (
                <div className="field">
                  <label htmlFor="ind-asset">Mã tài sản</label>
                  <select
                    id="ind-asset"
                    className="input"
                    value={ruleAssetId}
                    onChange={(e) => setRuleAssetId(e.target.value)}
                  >
                    {instruments
                      .filter((i) => i.asset_id != null)
                      .map((i) => (
                        <option key={i.id} value={String(i.asset_id)}>
                          {i.symbol} — {i.name}
                        </option>
                      ))}
                  </select>
                </div>
              ) : null}

              {SMA_KINDS.includes(ruleKind) ? (
                <div className="field">
                  <label htmlFor="ind-sma">Cửa sổ SMA</label>
                  <select
                    id="ind-sma"
                    className="input"
                    value={ruleWindowDays}
                    onChange={(e) => setRuleWindowDays(Number(e.target.value) as 20 | 50 | 200)}
                  >
                    <option value={20}>SMA 20 phiên</option>
                    <option value={50}>SMA 50 phiên</option>
                    <option value={200}>SMA 200 phiên</option>
                  </select>
                </div>
              ) : (
                <div className="field">
                  <label htmlFor="ind-thresh">
                    {RSI_KINDS.includes(ruleKind) ? "Ngưỡng RSI (0–100)" : "Ngưỡng"}
                  </label>
                  <input
                    id="ind-thresh"
                    className="input num"
                    value={ruleThreshold}
                    onChange={(e) => setRuleThreshold(e.target.value)}
                  />
                </div>
              )}

              {ruleError ? (
                <p className="err-text" role="alert" style={{ margin: 0 }}>
                  <Icon name="alert" size={14} /> {ruleError}
                </p>
              ) : null}

              <div>
                <button
                  type="button"
                  className="btn primary"
                  disabled={ruleSaving}
                  onClick={() => { void handleCreateRule(); }}
                >
                  {ruleSaving ? "Đang lưu..." : "Lưu quy tắc chỉ báo"}
                </button>
              </div>
            </div>
          </section>

          <section className="card">
            <div className="card-h">
              <h2>Danh sách quy tắc chỉ báo</h2>
            </div>
            {rules.length === 0 ? (
              <div className="card-b">
                <p className="mut" style={{ margin: 0 }}>Chưa có quy tắc theo chỉ báo nào.</p>
              </div>
            ) : (
              <table className="tbl">
                <thead>
                  <tr>
                    <th>Quy tắc</th>
                    <th>Chi tiết</th>
                    <th>Trạng thái</th>
                    <th className="r" />
                  </tr>
                </thead>
                <tbody>
                  {rules.map((rule) => (
                    <tr key={rule.id}>
                      <td><b>{RULE_KIND_LABELS[rule.kind] ?? rule.kind}</b></td>
                      <td className="num">{ruleDetail(rule)}</td>
                      <td>
                        <span className={`chip ${rule.enabled ? "up" : ""}`}>
                          {rule.enabled ? "Đang bật" : "Đang tắt"}
                        </span>
                      </td>
                      <td className="r">
                        <button
                          type="button"
                          className="btn sm ghost"
                          onClick={() => { void handleToggleRule(rule); }}
                        >
                          {rule.enabled ? "Tắt" : "Bật"}
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </section>
        </div>
      )}

      <AlertDrawer
        open={drawerOpen}
        instruments={instruments}
        liveQuotes={liveQuotes}
        profileSettings={profileSettings}
        userEmail={userEmail}
        csrfToken={csrfToken}
        onNavigateHoSo={() => onNavigate("ho-so")}
        onClose={() => setDrawerOpen(false)}
        onCreated={(created) => {
          setAlerts((prev) => [created, ...prev]);
          onToast("Đã tạo cảnh báo", "Thông báo sẽ gửi theo cài đặt trong Hồ sơ.");
        }}
      />
    </div>
  );
}
