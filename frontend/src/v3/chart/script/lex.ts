/**
 * Lexer theo dòng cho tập con Pine v5 của IPRM: tách một dòng nguồn thành token
 * kèm số dòng. Chú thích `//` kết thúc dòng (ngoài chuỗi); chuỗi dùng ngoặc kép.
 * Các toán tử cấm dùng trong tập con (`:=`, `=>`, `?:`) vẫn được token hóa để
 * parser báo lỗi đúng dòng bằng thông điệp tiếng Việt rõ ràng.
 */

export type Token =
  | { kind: "number"; value: number; text: string; line: number }
  | { kind: "string"; value: string; line: number }
  | { kind: "ident"; name: string; line: number }
  | { kind: "symbol"; symbol: string; line: number };

export class LexicalError extends Error {
  readonly line: number;

  constructor(line: number, message: string) {
    super(message);
    this.line = line;
  }
}

const MULTI_CHAR_SYMBOLS = [":=", "=>", "==", "!=", "<=", ">="] as const;

function isDigit(ch: string): boolean {
  return ch >= "0" && ch <= "9";
}

function isIdentStart(ch: string): boolean {
  return (ch >= "A" && ch <= "Z") || (ch >= "a" && ch <= "z") || ch === "_";
}

function isIdentPart(ch: string): boolean {
  return isIdentStart(ch) || isDigit(ch);
}

export function tokenizeLine(line: string, lineNumber: number): Token[] {
  const tokens: Token[] = [];
  let i = 0;

  while (i < line.length) {
    const ch = line[i];

    if (ch === " " || ch === "\t" || ch === "\r") {
      i += 1;
      continue;
    }

    // Chú thích hết dòng (ngoài chuỗi).
    if (ch === "/" && line[i + 1] === "/") break;

    if (ch === '"') {
      let value = "";
      i += 1;
      let closed = false;
      while (i < line.length) {
        const c = line[i];
        if (c === "\\" && i + 1 < line.length) {
          const next = line[i + 1];
          value += next === "n" ? "\n" : next;
          i += 2;
          continue;
        }
        if (c === '"') {
          closed = true;
          i += 1;
          break;
        }
        value += c;
        i += 1;
      }
      if (!closed) {
        throw new LexicalError(lineNumber, "Chuỗi chưa đóng ngoặc kép. Hãy đóng chuỗi bằng \" ở cuối dòng.");
      }
      tokens.push({ kind: "string", value, line: lineNumber });
      continue;
    }

    if (isDigit(ch) || (ch === "." && isDigit(line[i + 1] ?? ""))) {
      const start = i;
      let seenDot = false;
      while (i < line.length) {
        const c = line[i];
        if (isDigit(c)) {
          i += 1;
        } else if (c === "." && !seenDot && isDigit(line[i + 1] ?? "")) {
          seenDot = true;
          i += 1;
        } else {
          break;
        }
      }
      // Phần mũ tùy chọn, ví dụ 1e3 hoặc 2.5e-2.
      if (line[i] === "e" || line[i] === "E") {
        let j = i + 1;
        if (line[j] === "+" || line[j] === "-") j += 1;
        if (isDigit(line[j] ?? "")) {
          while (j < line.length && isDigit(line[j])) j += 1;
          i = j;
        }
      }
      const text = line.slice(start, i);
      tokens.push({ kind: "number", value: Number(text), text, line: lineNumber });
      continue;
    }

    if (isIdentStart(ch)) {
      const start = i;
      while (i < line.length && isIdentPart(line[i])) i += 1;
      tokens.push({ kind: "ident", name: line.slice(start, i), line: lineNumber });
      continue;
    }

    const two = line.slice(i, i + 2);
    if ((MULTI_CHAR_SYMBOLS as readonly string[]).includes(two)) {
      tokens.push({ kind: "symbol", symbol: two, line: lineNumber });
      i += 2;
      continue;
    }

    tokens.push({ kind: "symbol", symbol: ch, line: lineNumber });
    i += 1;
  }

  return tokens;
}

