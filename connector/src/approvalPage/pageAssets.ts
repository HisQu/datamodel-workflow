import { pageScript } from "./pageScript.js";
import { pageStyles } from "./pageStyles.js";
import { pageTexts, type PageLanguage } from "./pageTexts.js";

/**
 * The page shell in one language: no data and no secret, so anyone who reaches it sees only the
 * locked page. Its `<html lang>` is the page's language; the script reads it from there.
 */
function pageHtml(language: PageLanguage): string {
  const texts = pageTexts[language];
  return `<!doctype html>
<html lang="${language}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="no-referrer">
<title>${texts.title}</title>
<link rel="stylesheet" href="/page.css">
<script src="/page.js" defer></script>
</head>
<body>
<main id="app"><noscript>${texts.noScript.replace("{command}", "<code>dmw-connector tools approve</code>")}</noscript></main>
</body>
</html>
`;
}

export interface PageAsset {
  readonly contentType: string;
  readonly body: string;
}

const shells: Readonly<Record<PageLanguage, PageAsset>> = {
  en: { contentType: "text/html; charset=utf-8", body: pageHtml("en") },
  de: { contentType: "text/html; charset=utf-8", body: pageHtml("de") },
};

const files: Readonly<Record<string, PageAsset | undefined>> = {
  "/page.css": { contentType: "text/css; charset=utf-8", body: pageStyles },
  "/page.js": { contentType: "text/javascript; charset=utf-8", body: pageScript },
};

/** What the page serves at `path`: the shell in the page's language, or one of its files. */
export function pageAssetOf(path: string, language: PageLanguage): PageAsset | undefined {
  return path === "/" ? shells[language] : files[path];
}
