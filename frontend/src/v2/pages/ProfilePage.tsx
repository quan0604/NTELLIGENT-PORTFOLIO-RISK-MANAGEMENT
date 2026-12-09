import { useEffect, useState, type FormEvent } from "react";
import { ApiError, messageWithRequestId } from "../../api/client";
import { getRiskProfile, saveRiskProfile } from "../../api/resources";
import type { RiskProfile } from "../../api/types";
import { focusFirstInvalid } from "../../features/shared/forms";
import { ProfileForm } from "../profile/ProfileForm";
import {
  EMPTY_DRAFT,
  draftFromProfile,
  saveRiskDraft,
  type FieldErrors,
  type RiskDraft,
} from "../profile/profile-logic";
import { Skeleton } from "../components/States";
import { AssistantConsentCard } from "../profile/AssistantConsentCard";

export interface ProfilePageProps {
  csrfToken: string | null;
  userId: string | null;
}

const loadApi = { load: () => getRiskProfile() };

/** Trang Hồ sơ rủi ro (L5). Tải hồ sơ, sửa bản nháp, lưu qua PUT rồi tải lại từ máy chủ. */
export function ProfilePage({ csrfToken, userId }: ProfilePageProps) {
  const [draft, setDraft] = useState<RiskDraft>(EMPTY_DRAFT);
  const [profile, setProfile] = useState<RiskProfile | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});
  const [success, setSuccess] = useState<string | null>(null);
  const [notConfigured, setNotConfigured] = useState(false);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setLoadError(null);
    getRiskProfile(controller.signal).then(
      (result) => {
        if (controller.signal.aborted) return;
        setProfile(result);
        setDraft(draftFromProfile(result));
        setNotConfigured(false);
      },
      (error: unknown) => {
        if (controller.signal.aborted) return;
        if (error instanceof ApiError && error.status === 404 && error.code === "risk_profile_not_set") {
          setProfile(null);
          setDraft(EMPTY_DRAFT);
          setNotConfigured(true);
          return;
        }
        setLoadError(messageWithRequestId(error, "Không tải được hồ sơ rủi ro."));
      },
    ).finally(() => {
      if (!controller.signal.aborted) setLoading(false);
    });
    return () => controller.abort();
  }, [attempt]);

  if (loading) {
    return (
      <div className="v2-page">
        <h1>Hồ sơ rủi ro</h1>
        <Skeleton label="Đang tải hồ sơ rủi ro" />
      </div>
    );
  }

  const onChange = <K extends keyof RiskDraft>(key: K, value: RiskDraft[K]) => {
    setDraft((current) => ({ ...current, [key]: value }));
    setFieldErrors((current) => ({ ...current, [key]: "" }));
    setSuccess(null);
  };

  const onSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setSaveError(null);
    setSuccess(null);
    setSaving(true);
    const outcome = await saveRiskDraft(draft, csrfToken, { save: saveRiskProfile, load: loadApi.load });
    setSaving(false);

    if (outcome.ok) {
      setProfile(outcome.profile);
      setDraft(draftFromProfile(outcome.profile));
      setNotConfigured(false);
      setFieldErrors({});
      setSuccess(
        outcome.reloaded
          ? "Hồ sơ rủi ro đã được lưu."
          : "Hồ sơ đã lưu, nhưng chưa tải lại được. Tải lại trang để xem bản mới nhất.",
      );
      return;
    }
    // Lưu lỗi: giữ nguyên bản nháp để người dùng sửa tiếp, chỉ hiện lỗi theo trường và thông điệp.
    setFieldErrors(outcome.fieldErrors);
    if (Object.keys(outcome.fieldErrors).length > 0) focusFirstInvalid();
    setSaveError(outcome.message === "" ? null : outcome.message);
  };

  return (
    <div className="v2-profile-page">
    <ProfileForm
      draft={draft}
      profile={profile}
      fieldErrors={fieldErrors}
      saving={saving}
      loadError={loadError}
      saveError={saveError}
      success={success}
      notConfigured={notConfigured}
      onChange={onChange}
      onSubmit={onSubmit}
      onRetryLoad={() => setAttempt((value) => value + 1)}
    />
    <AssistantConsentCard key={userId ?? "anonymous"} csrfToken={csrfToken} />
    </div>
  );
}
