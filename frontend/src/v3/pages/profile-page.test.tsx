import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import { ProfilePage } from "./ProfilePage";

describe("v3 ProfilePage 2-column layout", () => {
  it("renders centered hero account card and balanced 2-column grid with all settings sections", () => {
    const html = renderToStaticMarkup(
      <ProfilePage
        userId="u1"
        csrfToken="tok"
        role="user"
        theme="dark"
        density="compact"
        onThemeChange={vi.fn()}
        onDensityChange={vi.fn()}
        onSignOut={vi.fn()}
        onNavigate={vi.fn()}
        onToast={vi.fn()}
        initialAccount={{
          user: {
            id: "u1",
            email: "quan@example.com",
            display_name: "Quan Tran",
            role: "user",
          },
          csrf_token: "tok",
          session_expires_at: "2027-01-27T00:03:00Z",
          has_password: true,
          google_linked: false,
          session_created_at: "2026-12-27T00:03:00Z",
        }}
        initialProfile={{
          notify_email: true,
          notify_in_app: true,
          assistant_enabled: false,
        }}
        initialGoogleEnabled={true}
        initialSessions={[
          {
            id: "s1",
            device: "Chrome trên Windows",
            is_current: true,
            created_at: "2026-12-27T00:03:00Z",
            last_seen_at: "2026-12-27T00:07:00Z",
            expires_at: "2027-01-27T00:03:00Z",
          },
        ]}
      />,
    );

    expect(html).toContain('class="profile-shell"');
    expect(html).toContain('class="card profile-hero"');
    expect(html).toContain('class="profile-grid"');
    expect(html).toContain("Tài khoản");
    expect(html).toContain("Mật khẩu");
    expect(html).toContain("Phiên đăng nhập");
    expect(html).toContain("Thông báo");
    expect(html).toContain("Giao diện");
    expect(html).toContain("Công cụ khác");
    expect(html).not.toContain("max-width:760px");
  });
});
