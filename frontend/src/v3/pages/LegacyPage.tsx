import type { Portfolio } from "../../api/types";
import type { PortfolioListState } from "../../v2/portfolio/hooks";
import { AdminPage } from "../../v2/pages/AdminPage";
import { BenchmarkPage } from "../../v2/pages/BenchmarkPage";
import { ImportPage } from "../../v2/pages/ImportPage";
import { PaperGroupsPage, type PaperGroup } from "../../v2/pages/PaperGroupsPage";
import { PaperOrdersPage } from "../../v2/pages/PaperOrdersPage";
import { ScreenerPage } from "../../v2/pages/ScreenerPage";
import "../legacy.css";

export type LegacyRouteId =
  | "nhom-giay"
  | "lenh-giay"
  | "bo-loc"
  | "nhap-sao-ke"
  | "so-sanh-chi-so"
  | "quan-tri";

export interface LegacyPageProps {
  id: LegacyRouteId;
  userId: string | null;
  role: "user" | "admin" | null;
  csrfToken: string | null;
  portfolios: Portfolio[];
  portfoliosLoading: boolean;
  portfoliosError: { message: string; requestId?: string | null } | null;
  selectedPortfolioId: string | null;
  onSelectPortfolio: (id: string) => void;
  onRetryPortfolios: () => void;
  paperGroup: PaperGroup | null;
  onPaperGroup: (group: PaperGroup | null) => void;
}

export function LegacyPage({
  id,
  userId,
  role,
  csrfToken,
  portfolios,
  portfoliosLoading,
  portfoliosError,
  selectedPortfolioId,
  onSelectPortfolio,
  onRetryPortfolios,
  paperGroup,
  onPaperGroup,
}: LegacyPageProps) {
  if (id === "quan-tri" && role !== "admin") {
    return null;
  }

  const portfolioListState: PortfolioListState = {
    items: portfolios,
    loading: portfoliosLoading,
    error: portfoliosError?.message ?? null,
    retry: onRetryPortfolios,
  };

  return (
    <div className="v3-legacy">
      {id === "nhom-giay" ? (
        <PaperGroupsPage
          key={userId ?? "anonymous"}
          csrfToken={csrfToken}
          group={paperGroup}
          onGroup={onPaperGroup}
        />
      ) : null}
      {id === "lenh-giay" ? (
        <PaperOrdersPage
          key={userId ?? "anonymous"}
          csrfToken={csrfToken}
          group={paperGroup}
        />
      ) : null}
      {id === "bo-loc" ? <ScreenerPage /> : null}
      {id === "nhap-sao-ke" ? (
        <ImportPage
          portfolios={portfolioListState}
          selectedId={selectedPortfolioId}
          csrfToken={csrfToken}
          onWritten={onRetryPortfolios}
        />
      ) : null}
      {id === "so-sanh-chi-so" ? (
        <BenchmarkPage
          portfolios={portfolioListState}
          selectedId={selectedPortfolioId}
          csrfToken={csrfToken}
          onCreated={(portfolioId) => {
            onRetryPortfolios();
            onSelectPortfolio(portfolioId);
          }}
          onPortfolioRetry={onRetryPortfolios}
        />
      ) : null}
      {id === "quan-tri" && role === "admin" ? (
        <AdminPage role={role} csrfToken={csrfToken} />
      ) : null}
    </div>
  );
}
