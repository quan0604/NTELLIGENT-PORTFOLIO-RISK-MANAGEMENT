import { useEffect, useRef, useState } from "react";
import { Icon, type IconName } from "./components/icons";
import { NotificationsBell } from "./components/NotificationsBell";
import { ErrorState } from "./components/States";
import { FoundationPage } from "./pages/FoundationPage";
import { LoginPage } from "./pages/LoginPage";
import { AdminPage } from "./pages/AdminPage";
import { PendingPage } from "./pages/PendingPage";
import { RiskPage } from "./pages/RiskPage";
import { ProfilePage } from "./pages/ProfilePage";
import { ReportsPage } from "./reports/ReportsPage";
import { THEME_LABELS, THEME_PREFERENCES, type ThemePreference } from "./theme";
import { ThemeProvider, useTheme } from "./ThemeProvider";
import { SessionProvider, useSession, type SessionContextValue, type SessionRole } from "./session";
import { PortfolioPage } from "./pages/PortfolioPage";
import { TransactionsPage } from "./pages/TransactionsPage";
import { ImportPage } from "./pages/ImportPage";
import { WatchlistPage } from "./pages/WatchlistPage";
import { ScreenerPage } from "./pages/ScreenerPage";
import { BenchmarkPage } from "./pages/BenchmarkPage";
import { PaperGroupsPage, type PaperGroup } from "./pages/PaperGroupsPage";
import { PaperOrdersPage } from "./pages/PaperOrdersPage";
import { AlertsPage } from "./pages/AlertsPage";
import { WorkspacePage } from "./workspace/WorkspacePage";
import { MarketPage } from "./market/MarketPage";
import { marketHash, parseMarketHash } from "./market/market-model";
import { usePortfolioList, type PortfolioListState } from "./portfolio/hooks";
import { pageIdFromHash, portfolioIdFromHash } from "./portfolio/hash";
import { riskPeriodFromHash } from "./risk/riskQuery";
import { resolveSelectedId } from "./portfolio/selection";

/** Phần `?p=` giữ danh mục đang chọn khi chuyển trang; rỗng khi chưa có danh mục. */
function portfolioQuery(portfolioId: string | null): string {
  return portfolioId === null ? "" : `?p=${encodeURIComponent(portfolioId)}`;
}

export interface NavItem {
  id: string;
  label: string;
  icon: IconName;
  /** Lát G-UI1 phụ trách nội dung. "L1" là khung hiện tại; "B2" là bốn màn hình T30. */
  slice: "L1" | "L3" | "L4" | "L5" | "L6" | "B2" | "B3" | "B4" | "V3";
  /** Chỉ vai trò admin mới thấy (cùng quy tắc với v1). */
  adminOnly?: boolean;
}

/** Mục hiện trong menu desktop và thanh dưới mobile. */
export const NAV_ITEMS: readonly NavItem[] = [
  { id: "danh-muc", label: "Danh mục", icon: "portfolio", slice: "L3" },
  { id: "giao-dich", label: "Giao dịch", icon: "trade", slice: "L4" },
  { id: "rui-ro", label: "Rủi ro", icon: "risk", slice: "L5" },
  { id: "nhap-sao-ke", label: "Nhập sao kê", icon: "import", slice: "B2" },
  { id: "ma", label: "Thị trường", icon: "market", slice: "V3" },
  { id: "bieu-do", label: "Bàn biểu đồ", icon: "market", slice: "V3" },
  { id: "theo-doi", label: "Danh sách theo dõi", icon: "watchlist", slice: "B2" },
  { id: "bo-loc", label: "Bộ lọc mã", icon: "filter", slice: "B2" },
  { id: "so-sanh-chi-so", label: "So sánh chỉ số", icon: "benchmark", slice: "B2" },
  { id: "nhom-giay", label: "Nhóm giấy", icon: "portfolio", slice: "B3" },
  { id: "lenh-giay", label: "Lệnh giấy", icon: "trade", slice: "B3" },
  { id: "canh-bao", label: "Cảnh báo", icon: "bell", slice: "B3" },
  { id: "bao-cao", label: "Báo cáo", icon: "report", slice: "B4" },
  { id: "ho-so-rui-ro", label: "Hồ sơ rủi ro", icon: "profile", slice: "L5" },
  { id: "quan-tri", label: "Quản trị", icon: "admin", slice: "L6", adminOnly: true },
];

/** Trang mở sau đăng nhập và khi hash rỗng. */
const DEFAULT_PAGE = "danh-muc";

/**
 * Tuyến truy cập trực tiếp nhưng không nằm trong menu: trang khung và trạng thái dùng chung (mẫu kiểm khung).
 * Giữ để QA và e2e mở được #/khung; người dùng thường không có liên kết tới nó.
 */
const DIRECT_ROUTES: readonly NavItem[] = [
  { id: "khung", label: "Khung và trạng thái", icon: "system", slice: "L1" },
];

/** Trang đã có nội dung. Mục menu nằm ngoài danh sách này sẽ hiện trang chờ. */
export const IMPLEMENTED_PAGE_IDS: readonly string[] = [
  "khung",
  "danh-muc",
  "giao-dich",
  "rui-ro",
  "nhap-sao-ke",
  "ma",
  "bieu-do",
  "theo-doi",
  "bo-loc",
  "so-sanh-chi-so",
  "ho-so-rui-ro",
  "bao-cao",
  "nhom-giay",
  "lenh-giay",
  "canh-bao",
];

/** Phiên mới (hoặc sau đăng nhập, đăng xuất) mở tuyến mặc định; bỏ hash và ?p= của tài khoản trước. */
function resetToDefaultRoute(): void {
  if (typeof window === "undefined") return;
  const { pathname, search } = window.location;
  window.history.replaceState(window.history.state, "", `${pathname}${search}#/${DEFAULT_PAGE}`);
}

/** Số mục hiện trực tiếp trên thanh dưới mobile; phần còn lại vào mục "Thêm". */
const BOTTOM_PRIMARY_COUNT = 4;

/** Đọc trang từ hash (#/danh-muc hoặc #/danh-muc?p=<id>). Hash rỗng hoặc không khớp thì về Danh mục. */
export function pageFromHash(hash: string): string {
  const id = pageIdFromHash(hash);
  return [...NAV_ITEMS, ...DIRECT_ROUTES].some((item) => item.id === id) ? id : DEFAULT_PAGE;
}

/**
 * Địa chỉ sau khi đổi danh mục. Ở trang Thị trường giữ mã và tab đang xem (không đưa người dùng về mã đầu);
 * các trang khác chỉ đổi tham số `p`.
 */
export function hashAfterPortfolioChange(hash: string, portfolioId: string | null): string {
  const page = pageFromHash(hash);
  if (page === "ma") {
    const market = parseMarketHash(hash);
    if (market.assetId) return marketHash(market.assetId, portfolioId, market.tab);
    return `#/ma${portfolioQuery(portfolioId)}`;
  }
  return `#/${page}${portfolioQuery(portfolioId)}`;
}

/** Mục điều hướng mà vai trò này được thấy. Dùng chung cho sidebar desktop và thanh dưới mobile. */
export function visibleNavItems(role: SessionRole): readonly NavItem[] {
  return NAV_ITEMS.filter((item) => !item.adminOnly || role === "admin");
}

const NEXT_PREFERENCE: Record<ThemePreference, ThemePreference> = { system: "light", light: "dark", dark: "system" };

function ThemeMenu() {
  const { preference, remembered, setPreference } = useTheme();
  return (
    <details className="v2-menu">
      <summary className="v2-icon-button" aria-label={`Chủ đề: ${THEME_LABELS[preference]}`}>
        <Icon name={preference === "dark" ? "moon" : preference === "light" ? "sun" : "system"} />
        <span className="v2-visually-hidden">Chủ đề</span>
      </summary>
      <div className="v2-menu-panel" role="radiogroup" aria-label="Chọn chủ đề">
        {THEME_PREFERENCES.map((option) => (
          <label key={option} className="v2-radio">
            <input
              type="radio"
              name="v2-theme"
              value={option}
              checked={preference === option}
              onChange={() => setPreference(option)}
            />
            {THEME_LABELS[option]}
          </label>
        ))}
        {!remembered ? (
          <p className="v2-field-help" role="status">
            Trình duyệt không cho lưu lựa chọn. Chủ đề vẫn áp dụng cho phiên này.
          </p>
        ) : null}
        <button type="button" className="v2-button v2-button-quiet" onClick={() => setPreference(NEXT_PREFERENCE[preference])}>
          Đổi vòng tiếp theo
        </button>
      </div>
    </details>
  );
}

function portfolioOptionsText(portfolios: PortfolioListState): { placeholder: string; help: string } {
  if (portfolios.loading) return { placeholder: "Đang tải danh mục…", help: "Đang tải danh sách danh mục." };
  if (portfolios.error !== null) {
    return { placeholder: "Chưa tải được danh mục", help: "Không tải được danh sách danh mục. Mở mục Danh mục để thử lại." };
  }
  if (portfolios.items.length === 0) {
    return { placeholder: "Chưa có danh mục", help: "Chưa có danh mục. Tạo danh mục ở mục Danh mục." };
  }
  return { placeholder: "", help: "Chọn danh mục để xem số liệu ở mọi mục." };
}

function Topbar({
  portfolios,
  selectedId,
  onSelect,
  signingOut,
  onSignOut,
  userId,
  csrfToken,
}: {
  portfolios: PortfolioListState;
  selectedId: string | null;
  onSelect: (portfolioId: string) => void;
  signingOut: boolean;
  onSignOut: () => void;
  userId: string | null;
  csrfToken: string | null;
}) {
  const options = portfolioOptionsText(portfolios);
  const disabled = portfolios.loading || portfolios.error !== null || portfolios.items.length === 0;
  return (
    <header className="v2-topbar">
      <a className="v2-brand" href="#/danh-muc">
        <span className="v2-brand-mark" aria-hidden="true">IP</span>
        <span className="v2-brand-text">
          <strong>IPRM</strong>
          <small>Không gian đầu tư</small>
        </span>
      </a>
      <form className="v2-search" role="search" onSubmit={(event) => event.preventDefault()}>
        <Icon name="search" size={16} />
        <input type="search" aria-label="Tìm mã nhanh" placeholder="Tìm mã, ví dụ AAPL" className="v2-input" />
      </form>
      <label className="v2-visually-hidden" htmlFor="v2-portfolio">
        Chọn danh mục
      </label>
      <select
        id="v2-portfolio"
        className="v2-select"
        disabled={disabled}
        value={selectedId ?? ""}
        onChange={(event) => onSelect(event.currentTarget.value)}
        aria-describedby="v2-portfolio-help"
      >
        {disabled ? <option value="">{options.placeholder}</option> : null}
        {portfolios.items.map((item) => (
          <option key={item.id} value={item.id}>{item.name}</option>
        ))}
      </select>
      <span id="v2-portfolio-help" className="v2-visually-hidden">
        {options.help}
      </span>
      <NotificationsBell key={userId} csrfToken={csrfToken} />
      <ThemeMenu />
      <button type="button" className="v2-icon-button v2-topbar-account" aria-label="Tài khoản">
        <Icon name="account" />
      </button>
      <button type="button" className="v2-button v2-button-quiet" onClick={onSignOut} disabled={signingOut}>
        {signingOut ? "Đang đăng xuất…" : "Đăng xuất"}
      </button>
    </header>
  );
}

function SidebarNav({
  page,
  collapsed,
  items,
  query,
}: {
  page: string;
  collapsed: boolean;
  items: readonly NavItem[];
  query: string;
}) {
  return (
    <nav className="v2-sidebar-nav" aria-label="Điều hướng chính">
      {items.map((item) => (
        <a
          key={item.id}
          href={`#/${item.id}${query}`}
          className={item.id === page ? "v2-nav-link is-active" : "v2-nav-link"}
          aria-current={item.id === page ? "page" : undefined}
          title={collapsed ? item.label : undefined}
        >
          <Icon name={item.icon} />
          <span className={collapsed ? "v2-visually-hidden" : undefined}>{item.label}</span>
        </a>
      ))}
    </nav>
  );
}

/**
 * Thanh dưới mobile: bốn mục đầu hiện trực tiếp, các mục còn lại nằm trong "Thêm".
 * "Thêm" là nút có aria-expanded và điều khiển một khối đóng/mở, Enter/Space mở, Esc đóng và trả focus về nút.
 */
export function BottomNav({ page, items, query = "" }: { page: string; items: readonly NavItem[]; query?: string }) {
  const [open, setOpen] = useState(false);
  const moreButton = useRef<HTMLButtonElement>(null);
  const primary = items.slice(0, BOTTOM_PRIMARY_COUNT);
  const overflow = items.slice(BOTTOM_PRIMARY_COUNT);
  const overflowActive = overflow.some((item) => item.id === page);

  return (
    <nav
      className="v2-bottom-nav"
      aria-label="Điều hướng dưới"
      onKeyDown={(event) => {
        if (event.key === "Escape" && open) {
          setOpen(false);
          moreButton.current?.focus();
        }
      }}
    >
      {primary.map((item) => (
        <a
          key={item.id}
          href={`#/${item.id}${query}`}
          className={item.id === page ? "v2-bottom-link is-active" : "v2-bottom-link"}
          aria-current={item.id === page ? "page" : undefined}
        >
          <Icon name={item.icon} size={20} />
          <span>{item.label}</span>
        </a>
      ))}
      <button
        ref={moreButton}
        type="button"
        className={overflowActive ? "v2-bottom-link is-active" : "v2-bottom-link"}
        aria-expanded={open}
        aria-controls="v2-bottom-more-panel"
        onClick={() => setOpen((value) => !value)}
      >
        <Icon name="more" size={20} />
        <span>Thêm</span>
      </button>
      <div id="v2-bottom-more-panel" className="v2-bottom-more-panel" hidden={!open}>
        {overflow.map((item) => (
          <a
            key={item.id}
            href={`#/${item.id}${query}`}
            className={item.id === page ? "v2-bottom-more-link is-active" : "v2-bottom-more-link"}
            aria-current={item.id === page ? "page" : undefined}
            onClick={() => setOpen(false)}
          >
            <Icon name={item.icon} size={18} />
            <span>{item.label}</span>
          </a>
        ))}
      </div>
    </nav>
  );
}

export function SignedInShell({ session }: { session: SessionContextValue }) {
  const [hash, setHash] = useState(() => (typeof window === "undefined" ? "" : window.location.hash));
  const [collapsed, setCollapsed] = useState(false);
  // Lựa chọn danh mục của phiên, giữ qua mọi trang v2 (không lưu sang lần tải lại trang).
  const [chosenId, setChosenId] = useState<string | null>(() => portfolioIdFromHash(hash));
  const [signingOut, setSigningOut] = useState(false);
  const [paperGroup, setPaperGroup] = useState<{ owner: string | null; group: PaperGroup } | null>(null);
  const { role, csrfToken, userId } = session;
  const items = visibleNavItems(role);
  const portfolios = usePortfolioList();
  const page = pageFromHash(hash);

  useEffect(() => {
    const onHash = () => setHash(window.location.hash);
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  // ?p= trên hash là lựa chọn mới của người dùng (ô chọn, tạo danh mục, liên kết cũ).
  useEffect(() => {
    const fromHash = portfolioIdFromHash(hash);
    if (fromHash !== null) setChosenId(fromHash);
  }, [hash]);

  // Đăng xuất hoặc đổi tài khoản thì bỏ lựa chọn và tuyến của tài khoản cũ. Lần đầu có phiên (null -> người dùng) thì giữ.
  const ownerRef = useRef<string | null>(null);
  useEffect(() => {
    const previous = ownerRef.current;
    ownerRef.current = userId;
    if (previous !== null && previous !== userId) {
      setChosenId(null);
      resetToDefaultRoute();
    }
  }, [userId]);

  const selectedId = resolveSelectedId(chosenId, portfolios);
  const currentGroup = paperGroup?.owner === userId ? paperGroup.group : null;
  const query = portfolioQuery(selectedId);
  const selectPortfolio = (portfolioId: string) => {
    setChosenId(portfolioId);
    window.location.hash = hashAfterPortfolioChange(hash, portfolioId);
  };

  const handleSignOut = async () => {
    setSigningOut(true);
    try {
      await session.signOut();
      setChosenId(null);
      resetToDefaultRoute();
    } catch {
      // Giữ nguyên màn hiện tại; thông báo lỗi nằm ở session.notice.
    } finally {
      setSigningOut(false);
    }
  };

  // Trang Quản trị do người dùng mở thẳng vẫn giữ tuyến để hiện đúng màn không có quyền, không rơi về trang khung.
  const adminRoute = page === "quan-tri";
  const current = adminRoute ? null : [...items, ...DIRECT_ROUTES].find((item) => item.id === page) ?? items[0];

  return (
    <div className="v2-app">
      <a className="v2-skip-link" href="#v2-main">
        Chuyển tới nội dung chính
      </a>
      <Topbar
        userId={userId}
        csrfToken={csrfToken}
        portfolios={portfolios}
        selectedId={selectedId}
        onSelect={selectPortfolio}
        signingOut={signingOut}
        onSignOut={() => { void handleSignOut(); }}
      />
      <div className={collapsed ? "v2-body is-collapsed" : "v2-body"}>
        <aside className="v2-sidebar" aria-label="Menu">
          <button
            type="button"
            className="v2-collapse"
            aria-expanded={!collapsed}
            aria-controls="v2-sidebar-nav"
            onClick={() => setCollapsed((value) => !value)}
          >
            <Icon name="collapse" size={16} />
            <span className={collapsed ? "v2-visually-hidden" : undefined}>{collapsed ? "Mở menu" : "Thu gọn menu"}</span>
          </button>
          <div id="v2-sidebar-nav">
            <SidebarNav page={page} collapsed={collapsed} items={items} query={query} />
          </div>
        </aside>
        <main id="v2-main" className="v2-main" tabIndex={-1}>
          {session.notice ? (
            <div className="v2-notice v2-notice-warn" role="status">{session.notice}</div>
          ) : null}
          {adminRoute ? <AdminPage role={role} csrfToken={csrfToken} /> : null}
          {!adminRoute && current?.id === "khung" ? <FoundationPage /> : null}
          {!adminRoute && current?.id === "danh-muc" ? (
            <PortfolioPage
              portfolios={portfolios}
              selectedId={selectedId}
              userId={userId}
              csrfToken={csrfToken}
              onCreated={(portfolioId) => {
                portfolios.retry();
                setChosenId(portfolioId);
                window.location.hash = `#/danh-muc${portfolioQuery(portfolioId)}`;
              }}
            />
          ) : null}
          {!adminRoute && current?.id === "giao-dich" ? (
            <TransactionsPage
              portfolios={portfolios}
              selectedId={selectedId}
              csrfToken={csrfToken}
              onWritten={() => portfolios.retry()}
            />
          ) : null}
          {!adminRoute && current?.id === "nhap-sao-ke" ? (
            <ImportPage
              portfolios={portfolios}
              selectedId={selectedId}
              csrfToken={csrfToken}
              onWritten={() => portfolios.retry()}
            />
          ) : null}
          {!adminRoute && current?.id === "ma" ? <MarketPage key={userId} hash={hash} portfolioId={selectedId} csrfToken={csrfToken} /> : null}
          {!adminRoute && current?.id === "bieu-do" ? (
            <WorkspacePage key={userId ?? "anonymous"} hash={hash} csrfToken={csrfToken} portfolioId={selectedId} />
          ) : null}
          {!adminRoute && current?.id === "theo-doi" ? <WatchlistPage csrfToken={csrfToken} /> : null}
          {!adminRoute && current?.id === "bo-loc" ? <ScreenerPage /> : null}
          {!adminRoute && current?.id === "nhom-giay" ? <PaperGroupsPage key={userId} csrfToken={csrfToken} group={currentGroup} onGroup={(group) => setPaperGroup({ owner: userId, group })} /> : null}
          {!adminRoute && current?.id === "lenh-giay" ? <PaperOrdersPage key={userId} csrfToken={csrfToken} group={currentGroup} /> : null}
          {!adminRoute && current?.id === "canh-bao" ? <AlertsPage key={userId} csrfToken={csrfToken} portfolioId={selectedId} /> : null}
          {!adminRoute && current?.id === "so-sanh-chi-so" ? (
            <BenchmarkPage
              portfolios={portfolios}
              selectedId={selectedId}
              csrfToken={csrfToken}
              onCreated={(portfolioId) => {
                portfolios.retry();
                setChosenId(portfolioId);
                window.location.hash = `#/so-sanh-chi-so${portfolioQuery(portfolioId)}`;
              }}
              onPortfolioRetry={() => portfolios.retry()}
            />
          ) : null}
          {!adminRoute && current?.id === "rui-ro" ? (
            <RiskPage
              portfolioId={portfolioIdFromHash(hash) ?? selectedId}
              portfoliosLoading={portfolios.loading}
              initialPeriod={riskPeriodFromHash(hash)}
            />
          ) : null}
          {!adminRoute && current?.id === "ho-so-rui-ro" ? <ProfilePage key={userId ?? "anonymous"} userId={userId} csrfToken={csrfToken} /> : null}
          {!adminRoute && current?.id === "bao-cao" ? (
            <ReportsPage
              key={(userId ?? "anonymous") + ":" + (selectedId ?? "none")}
              portfolioId={selectedId}
              portfolioName={portfolios.items.find((item) => item.id === selectedId)?.name ?? null}
              csrfToken={csrfToken}
            />
          ) : null}
          {!adminRoute && current && !IMPLEMENTED_PAGE_IDS.includes(current.id) ? (
            <PendingPage title={current.label} slice={current.slice} />
          ) : null}
        </main>
      </div>
      <BottomNav page={page} items={items} query={query} />
    </div>
  );
}

/** Cổng phiên: phân biệt đang kiểm phiên, lỗi tải phiên có thể thử lại và chưa đăng nhập. */
function Shell() {
  const session = useSession();

  if (session.status === "checking") {
    return (
      <main className="v2-auth-gate">
        <span className="v2-brand-mark" aria-hidden="true">IP</span>
        <p role="status">Đang kiểm tra phiên đăng nhập…</p>
      </main>
    );
  }

  if (session.status === "error") {
    return (
      <main className="v2-auth-gate">
        <div className="v2-auth-gate-panel">
          <ErrorState
            title="Không kiểm tra được phiên đăng nhập"
            body={session.error ?? "Kiểm tra kết nối rồi thử lại."}
            onRetry={session.retry}
          />
        </div>
      </main>
    );
  }

  if (session.status === "signed-out") {
    return (
      <LoginPage
        onSignedIn={(authSession) => {
          resetToDefaultRoute();
          session.signIn(authSession);
        }}
        notice={session.notice}
        onClearNotice={session.clearNotice}
      />
    );
  }

  return <SignedInShell session={session} />;
}

/** Lớp vỏ v2. Chỉ được gắn khi cờ VITE_UI_V2 bật; cờ tắt thì v1 chạy như cũ. */
export function V2App() {
  return (
    <ThemeProvider>
      <SessionProvider>
        <Shell />
      </SessionProvider>
    </ThemeProvider>
  );
}
