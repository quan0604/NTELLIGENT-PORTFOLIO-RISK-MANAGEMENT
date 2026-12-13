import { mkdir, readFile, writeFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { dirname, resolve } from "node:path";
import postcss from "postcss";

const scriptDir = dirname(fileURLToPath(import.meta.url));
const sourcePath = resolve(scriptDir, "../../docs/superpowers/thiet-ke/iprm-v3-prototype.html");
const outputPath = resolve(scriptDir, "../src/v3/design/prototype.css");
const GENERATED_HEADER = "/* AUTO-GENERATED from the approved IPRM v3 prototype. Do not edit by hand. */\n";

function splitSelectors(selectorList) {
  const selectors = [];
  let start = 0;
  let squareDepth = 0;
  let parenDepth = 0;
  let quote = "";
  let escaped = false;

  for (let index = 0; index < selectorList.length; index += 1) {
    const char = selectorList[index];
    if (escaped) {
      escaped = false;
      continue;
    }
    if (char === "\\") {
      escaped = true;
      continue;
    }
    if (quote) {
      if (char === quote) quote = "";
      continue;
    }
    if (char === "\"" || char === "'") {
      quote = char;
    } else if (char === "[") {
      squareDepth += 1;
    } else if (char === "]") {
      squareDepth = Math.max(0, squareDepth - 1);
    } else if (char === "(") {
      parenDepth += 1;
    } else if (char === ")") {
      parenDepth = Math.max(0, parenDepth - 1);
    } else if (char === "," && squareDepth === 0 && parenDepth === 0) {
      selectors.push(selectorList.slice(start, index).trim());
      start = index + 1;
    }
  }
  selectors.push(selectorList.slice(start).trim());
  return selectors.filter(Boolean);
}

export function extractPrototypeCss(html) {
  const match = html.match(/<style\b[^>]*>([\s\S]*?)<\/style>/i);
  if (!match) throw new Error(`No <style> block found in ${sourcePath}`);

  const root = postcss.parse(match[1], { from: sourcePath });
  root.walkRules((rule) => {
    const kept = splitSelectors(rule.selector).filter((selector) => !/\.proto(?![-\w])/.test(selector));
    if (kept.length === 0) {
      rule.remove();
    } else if (kept.length !== splitSelectors(rule.selector).length) {
      rule.selector = kept.join(",");
    }
  });

  return root.toString()
    .replaceAll("'Inter'", "'Inter Variable'")
    .replaceAll("'JetBrains Mono'", "'JetBrains Mono Variable'");
}

async function main() {
  const html = await readFile(sourcePath, "utf8");
  const css = `${GENERATED_HEADER}${extractPrototypeCss(html)}`;
  await mkdir(dirname(outputPath), { recursive: true });
  await writeFile(outputPath, css, "utf8");
  process.stdout.write(`Extracted prototype CSS to ${outputPath}\n`);
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  await main();
}
