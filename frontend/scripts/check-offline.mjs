// Kiểm tài nguyên mạng ngoài trong đầu ra build (G-UI1-IMP-1, L1).
// Quy tắc: HTML và CSS không được tham chiếu URL http(s) ngoài danh sách cho phép (xmlns của SVG).
// Chuỗi URL nằm trong JS (ví dụ liên kết tài liệu trong thông báo lỗi của thư viện) được liệt kê để xem,
// không tính là yêu cầu mạng lúc chạy. Yêu cầu mạng thật được kiểm riêng bằng trình duyệt.
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, extname } from "node:path";

const ALLOWED = new Set(["http://www.w3.org/2000/svg", "http://www.w3.org/1998/Math/MathML", "http://www.w3.org/1999/xhtml"]);
const URL_PATTERN = /https?:\/\/[^\s"'`)<>\\]+/g;
const dirs = process.argv.slice(2);
if (dirs.length === 0) {
  console.error("Cách dùng: node scripts/check-offline.mjs <thư-mục-build>...");
  process.exit(2);
}

function walk(dir) {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    return statSync(path).isDirectory() ? walk(path) : [path];
  });
}

const blocking = [];
const comments = [];
const literalsInJs = new Map();
let files = 0;
for (const dir of dirs) {
  for (const path of walk(dir)) {
    const ext = extname(path);
    if (![".html", ".css", ".js"].includes(ext)) continue;
    files += 1;
    // Chú thích (ví dụ dòng bản quyền của Tailwind trong CSS) không được tải lúc chạy: chỉ đếm riêng.
    const raw = readFileSync(path, "utf8");
    const commentPattern = ext === ".css" ? /\/\*[\s\S]*?\*\//g : ext === ".html" ? /<!--[\s\S]*?-->/g : null;
    const text = commentPattern
      ? raw.replace(commentPattern, (comment) => {
          for (const match of comment.matchAll(URL_PATTERN)) comments.push(`${path}: ${match[0]}`);
          return "";
        })
      : raw;
    for (const match of text.matchAll(URL_PATTERN)) {
      const url = match[0];
      if (ext === ".js") {
        literalsInJs.set(url, (literalsInJs.get(url) ?? 0) + 1);
        continue;
      }
      if (!ALLOWED.has(url)) blocking.push(`${path}: ${url}`);
    }
  }
}

console.log(`Đã quét ${files} tệp HTML/CSS/JS trong: ${dirs.join(", ")}`);
console.log(`Tham chiếu URL ngoài trong HTML/CSS (cấm): ${blocking.length}`);
blocking.forEach((line) => console.log(`  - ${line}`));
console.log(`URL trong chú thích HTML/CSS (không tải lúc chạy): ${comments.length}`);
comments.forEach((line) => console.log(`  · ${line}`));
console.log(`Chuỗi URL trong JS (không phải yêu cầu lúc chạy): ${literalsInJs.size} giá trị khác nhau`);
[...literalsInJs.keys()].forEach((url) => console.log(`  · ${url}`));
process.exit(blocking.length === 0 ? 0 : 1);
