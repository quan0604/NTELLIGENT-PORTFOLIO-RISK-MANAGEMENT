/**
 * Nạp dữ liệu bổ sung cho ca rủi ro trên stack HTTPS thử nghiệm (T16-IMP-2).
 *
 * Chỉ chạy khi có cấu hình Docker; thiếu cấu hình thì trả về null để spec tự skip
 * và ghi rõ lý do. Không chứa thông tin đăng nhập, không in bí mật.
 *
 * Biến môi trường:
 * - IPRM_E2E_COMPOSE_PROJECT: tên project compose của stack (ví dụ iprm-t16-impl).
 * - IPRM_E2E_WSL_ROOT: thư mục gốc repo trong WSL (ví dụ /mnt/c/iprm-t16-impl).
 * - IPRM_E2E_COMPOSE_FILE: đường dẫn compose trong WSL (mặc định deploy/compose.yaml).
 */
import { execFileSync } from "node:child_process";

export interface ProvisionSummary {
  symbols: number;
  symbol_prices_inserted: number;
  history_symbol: string;
  history_sessions: number;
  history_inserted: number;
}

/** Ghép đường dẫn kiểu POSIX cho WSL; không dùng path.join vì Windows sẽ đổi "/" thành "\". */
function wslJoin(root: string, relative: string): string {
  return `${root.replace(/\/+$/, "")}/${relative.replace(/^\/+/, "")}`;
}

export function provisioningCommand(): string[] | null {
  const project = process.env.IPRM_E2E_COMPOSE_PROJECT;
  const root = process.env.IPRM_E2E_WSL_ROOT;
  if (!project || !root) return null;
  const compose = process.env.IPRM_E2E_COMPOSE_FILE ?? "deploy/compose.yaml";
  const script = wslJoin(root, "frontend/e2e/provision-risk.py");
  const command = [
    `cd ${root}`,
    `docker compose -p ${project} -f ${compose} exec -T backend python - < ${script}`,
  ].join(" && ");
  return ["--", "bash", "-lc", command];
}

export function provisionRiskFixtures(): ProvisionSummary | null {
  const args = provisioningCommand();
  if (!args) return null;
  const output = execFileSync("wsl", args, { encoding: "utf8", timeout: 120_000 });
  const lastLine = output.trim().split("\n").filter(Boolean).at(-1) ?? "{}";
  return JSON.parse(lastLine) as ProvisionSummary;
}
