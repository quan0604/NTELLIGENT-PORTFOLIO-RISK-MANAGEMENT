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
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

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

/**
 * Chế độ mặc định chạy qua WSL (IPRM_E2E_WSL_ROOT). Đặt IPRM_E2E_PROVISION_VIA=host để chạy cùng lệnh
 * docker compose exec trên Docker của máy Windows (Docker Desktop), không cần tích hợp WSL. Script được
 * đưa vào stdin, không qua shell, nên không đổi nội dung nạp dữ liệu.
 */
export function provisionRiskFixtures(): ProvisionSummary | null {
  if (process.env.IPRM_E2E_PROVISION_VIA === "host") return provisionOnHost();
  const args = provisioningCommand();
  if (!args) return null;
  const output = execFileSync("wsl", args, { encoding: "utf8", timeout: 120_000 });
  const lastLine = output.trim().split("\n").filter(Boolean).at(-1) ?? "{}";
  return JSON.parse(lastLine) as ProvisionSummary;
}

function provisionOnHost(): ProvisionSummary | null {
  const project = process.env.IPRM_E2E_COMPOSE_PROJECT;
  // Chỉ nạp vào Compose project thử nghiệm được chỉ định rõ, không đoán tên mặc định.
  if (!project) return null;
  if (!/^iprm-[a-z0-9-]+$/.test(project)) {
    throw new Error(`IPRM_E2E_COMPOSE_PROJECT không hợp lệ: "${project}" (cần dạng iprm-…).`);
  }
  const compose = process.env.IPRM_E2E_COMPOSE_FILE ?? "deploy/compose.yaml";
  const repoRoot = process.env.IPRM_E2E_REPO_ROOT ?? resolve(process.cwd(), "..");
  const script = readFileSync(resolve(repoRoot, "frontend", "e2e", "provision-risk.py"));
  const output = execFileSync(
    "docker",
    ["compose", "-p", project, "-f", compose, "exec", "-T", "backend", "python", "-"],
    { cwd: repoRoot, input: script, encoding: "utf8", timeout: 120_000 },
  );
  const lastLine = output.trim().split("\n").filter(Boolean).at(-1) ?? "{}";
  return JSON.parse(lastLine) as ProvisionSummary;
}

export interface B2ProvisionSummary {
  stage: "main" | "flat" | "short";
  sessions: string[];
  bmkfx5_id?: string;
  synthetic?: number;
}

export interface B2FixtureReturns {
  portfolio_returns: string[];
  benchmark_returns: string[];
}

/**
 * Nạp dữ liệu B2 vào stack thử nghiệm bằng Docker của máy Windows (IPRM_E2E_PROVISION_VIA=host).
 * Ba giai đoạn đổi giá SPX giữa các ca FX-5; workers=1 nên không chồng lấn.
 * Không dùng shell: tệp script đi qua stdin, lợi suất fixture đi qua biến môi trường.
 */
export function provisionB2(
  stage: "main" | "flat" | "short",
  email: string,
  returns: B2FixtureReturns,
): B2ProvisionSummary {
  if (process.env.IPRM_E2E_PROVISION_VIA !== "host") {
    throw new Error("Nạp B2 yêu cầu IPRM_E2E_PROVISION_VIA=host (Docker của máy chạy Playwright).");
  }
  const project = process.env.IPRM_E2E_COMPOSE_PROJECT;
  if (!project) throw new Error("Thiếu IPRM_E2E_COMPOSE_PROJECT cho stack thử nghiệm.");
  if (!/^iprm-[a-z0-9-]+$/.test(project)) {
    throw new Error(`IPRM_E2E_COMPOSE_PROJECT không hợp lệ: "${project}" (cần dạng iprm-…).`);
  }
  const compose = process.env.IPRM_E2E_COMPOSE_FILE ?? "deploy/compose.yaml";
  const repoRoot = process.env.IPRM_E2E_REPO_ROOT ?? resolve(process.cwd(), "..");
  const script = readFileSync(resolve(repoRoot, "frontend", "e2e", "provision-b2.py"));
  const output = execFileSync(
    "docker",
    [
      "compose",
      "-p",
      project,
      "-f",
      compose,
      "exec",
      "-T",
      "-e",
      `B2_STAGE=${stage}`,
      "-e",
      `B2_EMAIL=${email}`,
      "-e",
      `B2_PORTFOLIO_RETURNS=${JSON.stringify(returns.portfolio_returns)}`,
      "-e",
      `B2_BENCHMARK_RETURNS=${JSON.stringify(returns.benchmark_returns)}`,
      "backend",
      "python",
      "-",
    ],
    { cwd: repoRoot, input: script, encoding: "utf8", timeout: 120_000 },
  );
  const lastLine = output.trim().split("\n").filter(Boolean).at(-1) ?? "{}";
  return JSON.parse(lastLine) as B2ProvisionSummary;
}
