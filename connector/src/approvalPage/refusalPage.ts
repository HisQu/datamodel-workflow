import type { ToolApprovalPageConfiguration } from "../config/generated/connectorConfiguration.js";

/** Escapes text for HTML element content and quoted attributes. */
function escapeHtml(text: string): string {
  return text.replace(/[&<>"']/g, (character) => `&#${String(character.codePointAt(0))};`);
}

/**
 * What a browser shows instead of the page when a navigation is refused (connector.md TA-1):
 * why, in the connector's words, and the two ways that do work. No script and no data; the
 * style sheet is the page's own.
 */
export function refusalPageHtml(problem: string, webAppOrigin: string, openBrowser: ToolApprovalPageConfiguration["open_browser"]): string {
  const toolsPage = openBrowser === "never"
    ? "It makes the connector print a one-time sign-in link in its window; open that link here."
    : "It opens a signed-in page in your browser.";
  return `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="no-referrer">
<title>DMW on this PC</title>
<link rel="stylesheet" href="/page.css">
</head>
<body>
<main>
<h1>DMW on this PC</h1>
<p class="lock"><strong>This page did not open.</strong> ${escapeHtml(problem)}</p>
<p>The connector shows this page only to you, on this PC. Open it in one of two ways:</p>
<ul>
<li>In DMW at <code>${escapeHtml(webAppOrigin)}</code>, use <strong>Approve on this PC</strong> on the step that waits.</li>
<li>In a terminal on this PC, run <code>dmw-connector tools page --server ${escapeHtml(webAppOrigin)}</code>. ${toolsPage}</li>
</ul>
</main>
</body>
</html>
`;
}
