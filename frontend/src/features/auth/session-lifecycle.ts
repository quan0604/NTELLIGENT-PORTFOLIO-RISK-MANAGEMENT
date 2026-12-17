import { getSessionGeneration, isCurrentSessionGeneration } from "../../api/client";
import { getCurrentSession } from "../../api/resources";
import type { AuthSession } from "../../api/types";

/** Ignore a CSRF refresh once the session that requested it has ended. */
export async function refreshSessionIfCurrent(
  onSuccess: (session: AuthSession) => void,
  onFailure: (error: unknown) => void,
  refresh: () => Promise<AuthSession> = getCurrentSession,
): Promise<void> {
  const generation = getSessionGeneration();
  let session: AuthSession;
  try {
    session = await refresh();
  } catch (error) {
    if (isCurrentSessionGeneration(generation)) onFailure(error);
    return;
  }
  if (isCurrentSessionGeneration(generation)) onSuccess(session);
}
