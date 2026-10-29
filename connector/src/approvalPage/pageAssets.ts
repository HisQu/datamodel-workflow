import { pageScript } from "./pageScript.js";
import { pageStyles } from "./pageStyles.js";

/** The page shell: no data and no secret, so anyone who reaches it sees only the locked page. */
const pageHtml = `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="no-referrer">
<title>DMW on this PC</title>
<link rel="stylesheet" href="/page.css">
<script src="/page.js" defer></script>
</head>
<body>
<main id="app"><noscript><p lang="en">This page needs JavaScript. Use <code>dmw-connector tools approve</code> in a terminal instead.</p><p lang="de">Diese Seite braucht JavaScript. Verwenden Sie stattdessen <code>dmw-connector tools approve</code> in einem Terminal.</p></noscript></main>
</body>
</html>
`;

export interface PageAsset {
  readonly contentType: string;
  readonly body: string;
}

export const pageAssets: Readonly<Record<string, PageAsset | undefined>> = {
  "/": { contentType: "text/html; charset=utf-8", body: pageHtml },
  "/page.css": { contentType: "text/css; charset=utf-8", body: pageStyles },
  "/page.js": { contentType: "text/javascript; charset=utf-8", body: pageScript },
};
