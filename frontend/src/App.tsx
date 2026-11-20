import { useCallback, useEffect, useState } from "react";
import { AuthPage } from "./features/auth/AuthPage";
import { AuthProvider, useAuth } from "./features/auth/AuthProvider";
import { AdminForbidden, AdminNavLink, AdminPage } from "./features/admin/AdminPage";
import { DashboardPage } from "./features/dashboard/DashboardPage";
import { PortfoliosPage } from "./features/portfolios/PortfoliosPage";
import { RiskPage } from "./features/risk/RiskPage";
import { RiskProfilePage } from "./features/profile/RiskProfilePage";

function AppContent() {
  const auth = useAuth();
  const [pathname, setPathname] = useState(() => window.location.pathname);
  const [signingOut, setSigningOut] = useState(false);

  const navigate = useCallback((path: string, replace = false) => {
    if (replace) window.history.replaceState({}, "", path);
    else window.history.pushState({}, "", path);
    setPathname(path);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }, []);

  useEffect(() => {
    const onPopState = () => setPathname(window.location.pathname);
    window.addEventListener("popstate", onPopState);
    return () => window.removeEventListener("popstate", onPopState);
  }, []);

  useEffect(() => {
    if (auth.status === "signed-in" && pathname === "/") {
      navigate("/portfolios", true);
    }
  }, [auth.status, navigate, pathname]);

  if (auth.status === "checking") {
    return (
      <main className="loading-screen">
        <div className="loading-mark">IP</div>
        <p role="status">Đang kiểm tra phiên đăng nhập…</p>
      </main>
    );
  }

  if (!auth.user) {
    return <AuthPage notice={auth.notice} onAuthenticated={auth.setSession} onClearNotice={auth.clearNotice} />;
  }

  const profileSelected = pathname === "/profile/risk";
  const adminSelected = pathname === "/admin";
  const portfolioMatch = pathname.match(/^\/portfolios\/([^/]+)(?:\/(dashboard|risk))?\/?$/);
  const portfolioId = portfolioMatch ? decodeURIComponent(portfolioMatch[1]) : null;
  const dashboardSelected = portfolioMatch?.[2] === "dashboard";
  const riskSelected = portfolioMatch?.[2] === "risk";
  const section = adminSelected ? "admin" : profileSelected ? "profile" : "portfolios";

  const handleSignOut = async () => {
    setSigningOut(true);
    try {
      await auth.signOut();
    } catch {
      // The provider keeps the current view and shows why logout was not confirmed.
    } finally {
      setSigningOut(false);
    }
  };

  return (
    <main className="workspace-shell">
      <header className="workspace-header">
        <a className="workspace-brand" href="/portfolios" onClick={(event) => { event.preventDefault(); navigate("/portfolios"); }}>
          <span className="brand-mark small" aria-hidden="true">IP</span>
          <span><strong>Portfolio</strong><small>Không gian đầu tư</small></span>
        </a>
        <nav className="primary-nav" aria-label="Điều hướng chính">
          <button className={section === "portfolios" ? "nav-link active" : "nav-link"} type="button" onClick={() => navigate("/portfolios")} aria-current={section === "portfolios" ? "page" : undefined}>
            Danh mục
          </button>
          <button className={section === "profile" ? "nav-link active" : "nav-link"} type="button" onClick={() => navigate("/profile/risk")} aria-current={section === "profile" ? "page" : undefined}>
            Hồ sơ rủi ro
          </button>
          <AdminNavLink role={auth.user.role} active={section === "admin"} onNavigate={() => navigate("/admin")} />
        </nav>
        <div className="account-menu">
          <span className="user-avatar" aria-hidden="true">{(auth.user.display_name || auth.user.email).slice(0, 1).toUpperCase()}</span>
          <span className="account-email">{auth.user.email}</span>
          <button className="button button-quiet" type="button" onClick={handleSignOut} disabled={signingOut}>
            {signingOut ? "Đang đăng xuất…" : "Đăng xuất"}
          </button>
        </div>
      </header>

      <div className="workspace-content">
        {auth.notice && <div className="notice notice-warning workspace-notice" role="status">{auth.notice}</div>}
        {adminSelected && auth.user.role === "admin" ? (
          <AdminPage />
        ) : adminSelected ? (
          <AdminForbidden />
        ) : profileSelected ? (
          <RiskProfilePage key={auth.user.id} csrfToken={auth.csrfToken} />
        ) : riskSelected && portfolioId ? (
          <RiskPage key={`${auth.user.id}:${portfolioId}`} portfolioId={portfolioId} navigate={navigate} />
        ) : dashboardSelected && portfolioId ? (
          <DashboardPage key={`${auth.user.id}:${portfolioId}`} portfolioId={portfolioId} navigate={navigate} />
        ) : (
          <PortfoliosPage
            key={`${auth.user.id}:${portfolioId ?? "list"}`}
            portfolioId={portfolioId}
            csrfToken={auth.csrfToken}
            navigate={navigate}
          />
        )}
        <footer className="workspace-footer">
          <span>Quyền riêng tư là nền tảng của danh mục.</span>
          <span>{auth.user.display_name || auth.user.email}</span>
        </footer>
      </div>
    </main>
  );
}

export function App() {
  return (
    <AuthProvider>
      <AppContent />
    </AuthProvider>
  );
}
