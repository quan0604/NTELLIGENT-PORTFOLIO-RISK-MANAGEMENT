import { apiRequest } from "./client";

export type ScriptKind = "indicator" | "strategy";

export interface UserScript {
  id: string;
  name: string;
  code: string;
  kind: ScriptKind;
  created_at: string;
  updated_at: string;
}

export interface UserScriptCreate {
  name: string;
  code: string;
  kind: ScriptKind;
}

export interface UserScriptUpdate extends UserScriptCreate {
  base_updated_at: string;
}

export async function listScripts(signal?: AbortSignal): Promise<UserScript[]> {
  const res = await apiRequest<{ items: UserScript[] }>("/scripts", { signal });
  return res.items;
}

export async function createScript(
  body: UserScriptCreate,
  csrfToken: string,
  signal?: AbortSignal,
): Promise<UserScript> {
  return apiRequest<UserScript>("/scripts", {
    method: "POST",
    body,
    csrfToken,
    signal,
  });
}

export async function updateScript(
  id: string,
  body: UserScriptUpdate,
  csrfToken: string,
  signal?: AbortSignal,
): Promise<UserScript> {
  return apiRequest<UserScript>(`/scripts/${encodeURIComponent(id)}`, {
    method: "PUT",
    body,
    csrfToken,
    signal,
  });
}

export async function deleteScript(
  id: string,
  csrfToken: string,
  signal?: AbortSignal,
): Promise<void> {
  await apiRequest<void>(`/scripts/${encodeURIComponent(id)}`, {
    method: "DELETE",
    csrfToken,
    signal,
  });
}
