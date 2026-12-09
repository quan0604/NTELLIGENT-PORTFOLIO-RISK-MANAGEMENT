/**
 * Trợ giúp B3 chạy trên stack thật: SQL, worker một lượt và tệp quan sát trong container.
 *
 * Chỉ hoạt động khi Playwright chạy trên máy có Docker của stack (`IPRM_E2E_PROVISION_VIA=host`)
 * và biết project compose. Không lưu hay in mật khẩu/cookie.
 *
 * Biến môi trường:
 * - IPRM_E2E_COMPOSE_PROJECT: project compose của stack thử nghiệm (ví dụ iprm-tv1-b3).
 * - IPRM_E2E_REPO_ROOT: thư mục gốc repo trên máy chạy Playwright (mặc định: cha của frontend/).
 * - IPRM_E2E_COMPOSE_FILE: tệp compose (mặc định deploy/compose.yaml).
 */
import { execFileSync } from "node:child_process";
import { resolve } from "node:path";

export interface StackConfig {
  project: string;
  repoRoot: string;
  composeFile: string;
}

export function stackConfig(): StackConfig | null {
  if (process.env.IPRM_E2E_PROVISION_VIA !== "host") return null;
  const project = process.env.IPRM_E2E_COMPOSE_PROJECT;
  if (!project || !/^iprm-[a-z0-9-]+$/.test(project)) return null;
  const repoRoot = process.env.IPRM_E2E_REPO_ROOT ?? resolve(process.cwd(), "..");
  const composeFile = process.env.IPRM_E2E_COMPOSE_FILE ?? "deploy/compose.yaml";
  return { project, repoRoot, composeFile };
}

function compose(cfg: StackConfig, args: string[], input?: string): string {
  return execFileSync(
    "docker",
    ["compose", "-p", cfg.project, "-f", cfg.composeFile, ...args],
    { cwd: cfg.repoRoot, input, encoding: "utf8", timeout: 180_000, maxBuffer: 16 * 1024 * 1024 },
  );
}

function execute(cfg: StackConfig, args: string[], input?: string): string {
  try {
    return compose(cfg, args, input);
  } catch (error) {
    const e = error as { stdout?: unknown; stderr?: unknown; message?: string };
    const out = String(e.stdout ?? "");
    const err = String(e.stderr ?? e.message ?? "");
    throw new Error(`docker compose ${args.slice(0, 3).join(" ")} lỗi: ${(err || out).slice(0, 800)}`);
  }
}

/** Chạy một câu SQL, trả về các dòng `|`-tách. */
export function psql(cfg: StackConfig, statement: string): string[] {
  const out = execute(cfg, [
    "exec", "-T", "postgres", "psql", "-U", "iprm", "-d", "iprm", "-v", "ON_ERROR_STOP=1",
    "-At", "-F", "|", "-c", statement,
  ]);
  return out.split(/\r?\n/).filter((line) => line.length > 0);
}

/** Chạy một tệp SQL qua stdin (an toàn với chuỗi dài). */
export function psqlScript(cfg: StackConfig, script: string): void {
  execute(cfg, [
    "exec", "-T", "postgres", "psql", "-U", "iprm", "-d", "iprm", "-v", "ON_ERROR_STOP=1", "-f", "-",
  ], script);
}

/** Dòng giá của một mã trong khoảng ngày, chụp trước khi ca ghi đè (ON CONFLICT DO UPDATE). */
export interface PriceSnapshot {
  assetId: string;
  from: string;
  to: string;
  rows: string;
}

/**
 * Chụp id và giá hiện có của mã trong [from, to]. Dùng trước khi fixture ghi đè: khôi phục đúng dòng đã có
 * (giữ id) và chỉ xóa dòng do ca này tạo, không xóa giá của lượt khác trong cùng stack.
 */
export function snapshotPrices(cfg: StackConfig, assetId: string, from: string, to: string): PriceSnapshot {
  const [rows] = psql(cfg, [
    "SELECT COALESCE(json_agg(json_build_object(",
    "'id', id, 'close', close, 'source', source, 'is_simulated', is_simulated, 'currency', currency",
    ") ORDER BY id), '[]'::json)::text",
    `FROM price_history WHERE asset_id=${Number(assetId)} AND session_date BETWEEN DATE '${from}' AND DATE '${to}'`,
  ].join(" "));
  return { assetId, from, to, rows: rows ?? "[]" };
}

/**
 * Khôi phục giá về trước ca: xóa dòng trong khoảng do ca tạo (id không có trong ảnh chụp), rồi trả giá gốc
 * cho dòng đã tồn tại. Không đụng dòng ngoài khoảng hoặc của mã khác.
 */
export function restorePrices(cfg: StackConfig, snapshot: PriceSnapshot): void {
  const json = `$snap$${snapshot.rows}$snap$::json`;
  const record = `json_to_recordset(${json}) AS x(id bigint, close numeric, source text, is_simulated boolean, currency text)`;
  psqlScript(cfg, [
    "BEGIN;",
    `DELETE FROM price_history WHERE asset_id=${Number(snapshot.assetId)} AND session_date BETWEEN DATE '${snapshot.from}' AND DATE '${snapshot.to}'`,
    `  AND id NOT IN (SELECT x.id FROM ${record});`,
    `UPDATE price_history p SET close=x.close, source=x.source, is_simulated=x.is_simulated, currency=x.currency`,
    `  FROM ${record} WHERE p.id=x.id;`,
    "COMMIT;",
  ].join("\n"));
}

/** Ghi tệp vào container backend (dùng cho tệp quan sát FX-7). */
export function writeBackendFile(cfg: StackConfig, path: string, content: string): void {
  execute(cfg, ["exec", "-T", "backend", "sh", "-c", `cat > ${path}`], content);
}

/** Chạy worker một lượt đúng module `app.worker` với cùng biến môi trường của stack. */
export function workerOnce(cfg: StackConfig, job: string, asOf: string, observations?: string): Record<string, unknown> {
  const args = ["exec", "-T", "backend", "python", "-m", "app.worker", "--once", "--job", job, "--as-of", asOf];
  if (observations) args.push("--observations", observations);
  const out = execute(cfg, args);
  const last = out.trim().split(/\r?\n/).filter(Boolean).at(-1) ?? "{}";
  return JSON.parse(last) as Record<string, unknown>;
}

/** Tạo tài khoản quản trị trong stack (vd. chủ 15 quy tắc FX-7, vì `sync_failed` chỉ admin được đặt). */
export function createAdmin(cfg: StackConfig, email: string, password: string): void {
  execute(cfg, ["exec", "-T", "-e", `ADMIN_PASSWORD=${password}`, "backend", "python", "-m", "app.cli", "create-admin", "--email", email]);
}

/** Bỏ các dòng chờ còn sót của lượt thử trước trên stack dùng chung. */
export function paperTransactionCount(cfg: StackConfig, portfolioId: string): number {
  const rows = psql(cfg, `SELECT count(*) FROM transactions WHERE portfolio_id='${portfolioId}' AND source='paper' AND type IN ('buy','sell')`);
  return Number(rows[0] ?? "0");
}
