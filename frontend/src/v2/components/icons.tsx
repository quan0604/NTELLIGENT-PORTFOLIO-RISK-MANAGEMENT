/** Biểu tượng nội tuyến (SVG) để không tải tài nguyên ngoài lúc chạy. Trang trí: luôn kèm nhãn văn bản. */

type IconName = "portfolio" | "trade" | "risk" | "profile" | "admin" | "bell" | "search" | "collapse" | "system" | "sun" | "moon" | "account" | "more";

const PATHS: Record<IconName, string> = {
  portfolio: "M4 7h16v12H4z M9 7V5h6v2",
  trade: "M4 8h13l-3-3 M20 16H7l3 3",
  risk: "M12 3l8 3v6c0 4.5-3.4 8-8 9-4.6-1-8-4.5-8-9V6z",
  profile: "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8z M4 21c1.5-4 4.5-6 8-6s6.5 2 8 6",
  admin: "M12 3l8 4v5c0 4.5-3.4 8-8 9-4.6-1-8-4.5-8-9V7z M9 12l2 2 4-4",
  bell: "M6 16V11a6 6 0 1 1 12 0v5l2 2H4z M10 21h4",
  search: "M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14z M20 20l-4-4",
  collapse: "M15 6l-6 6 6 6",
  system: "M4 5h16v11H4z M9 20h6 M12 16v4",
  sun: "M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8z M12 2v2 M12 20v2 M2 12h2 M20 12h2",
  moon: "M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z",
  account: "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8z M4 21c1.5-4 4.5-6 8-6s6.5 2 8 6",
  more: "M5 12h.01 M12 12h.01 M19 12h.01",
};

export function Icon({ name, size = 18 }: { name: IconName; size?: number }) {
  return (
    <svg
      className="v2-icon"
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.8}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
    >
      {PATHS[name].split(" M").map((segment, index) => (
        <path key={index} d={index === 0 ? segment : `M${segment}`} />
      ))}
    </svg>
  );
}

export type { IconName };
