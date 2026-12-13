const TOKEN_RE =
  /(\/\/.*$)|("(?:[^"\\]|\\.)*")|(\b\d+(?:\.\d+)?\b)|(\b(?:if|and|or|not|true|false)\b)|(\b(?:ta|strategy|input|color)\.\w+|\b(?:indicator|strategy|plot)(?=\())|(\b(?:close|open|high|low|overlay)\b)/gm;

export function highlightScript(code: string): string {
  const escaped = code
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");

  const highlighted = escaped.replace(
    TOKEN_RE,
    (
      match,
      cComment?: string,
      cString?: string,
      cNumber?: string,
      cKeyword?: string,
      cFunc?: string,
    ) => {
      if (cComment) return `<span class="tk-c">${match}</span>`;
      if (cString) return `<span class="tk-s">${match}</span>`;
      if (cNumber) return `<span class="tk-n">${match}</span>`;
      if (cKeyword) return `<span class="tk-k">${match}</span>`;
      if (cFunc) return `<span class="tk-f">${match}</span>`;
      return `<span class="tk-v">${match}</span>`;
    },
  );
  return `${highlighted}\n`;
}
