// The sandbox's walk driver (scripts/sandbox_runner/README.md): each segment of a walk, signed in
// as its person, in headless Chromium against a sandbox's origin. Shots go to <out>/shots as
// <shot>.png, the walk's verdict to <out>/walk.json, and TEXT, CONTROLS, URL, PAGE ERROR and
// CONSOLE ERROR lines to stdout. Moved from wf-sandbox's drive.mjs. Never headed, never the
// default browser, never prints a password. Its origin is a DMW on this PC and a goto stays on
// it; any other target is refused before a browser starts (F144, ../disposableTarget.mjs).
//
//   node scripts/sandbox/drive.ts <walk.json> --origin <origin> --accounts <accounts.json> --out <folder>
//                                 [--pages <pages.json>]
//
// A segment's person ("as": a name in the seed's accounts; none runs signed out), locale (default
// de-DE), window (width default 1280, height 1000) and theme (an app theme such as "dark", as the
// app keeps it in the browser; default the app's own) pick its browser context: the first segment
// with a combination opens it and signs in, later ones go on where it left off. "start": "signed
// out" beside "as" opens it without signing in, so the walk signs in on the page; such a context
// is never one an API sign-in touched, nor the other way round. A person the seed
// didn't make is refused before the browser starts. The walk stops at the first action that
// fails, with failed-<segment>.png and
// the page's controls. A shot name used twice in a walk is refused before anything starts.
// Actions, in order, one per object; any may add "wait": ms (a pause after it), "shot": "name"
// ("full": true grows the window to the tallest scrolling pane first, since the app scrolls
// inside its panes) and "dump": true:
//   {"goto": "/path" or "@page", a page the seed names}  {"press": "Enter"; "Back", "Reload": the browser's}  {"wait": ms}
//   {"click": "text or /regex/i", "role"?: "button|link|tab|option|menuitem|checkbox|radio",
//    "nth"?: 0, "exact"?: false, "optional"?: false}, or {"click": true, "selector": "css", ...}
//   {"hover": "text or /regex/i", "nth"?}, or {"hover": true, "selector": "css", "nth"?}
//   {"place": "text or /regex/i", "role"?, "exact"?, "nth"?}, or {"place": true, "selector": "css", "nth"?}: a PLACE
//    line with where it stands, in px from the window's top, as a layout check measures it; it asserts nothing
//   {"mark": "words", "nth"?}, or {"mark": true, "selector": "css", "nth"?}: selects the words (or the
//    element's first line of text) by dragging the mouse over them, as a reader marks a passage
//   {"fill": "value", "label" | "selector", "nth"?}: in a segment with "as", "@email" types the person's
//    email and "@password" their password, only into an <input type="password"> (else the action fails, naming
//    the field, and types nothing); no line, dump, verdict or error shows a password of the seed's accounts
//   {"select": "an option's text", "label" | "selector", "nth"?}: picks it in a <select>
//   {"attach": "file" or ["file", ...], "label" | "selector", "nth"?, "optional"?: false}: sets
//    a file input's files (a hidden one too), named beside the walk file; `just sandbox walk`
//    reads them from the walk's folder and carries them in "files" (scripts/sandbox_runner/walks.py)
//   {"until": "text or /regex/i", "role"?, "exact"?, "nth"?, "within": ms, "gone"?: false,
//    "clicking"?: "button text"}: waits until it shows ("gone": until it no longer shows), for a
//    real agent's turn; meanwhile clicks each "clicking" button that shows (a tool's approval,
//    each one logged), and fails after "within" ms
//   {"drop": "text or /regex/i", "method"?: "POST", "first"?: "@call"}: the next request whose
//    address (and method) matches reaches the server, and its answer is lost on the way back, as a
//    dropped connection loses it (a retry's walk). "first": just before it reaches the server, an
//    API call as the segment's person, which the seed names as JSON text {"method", "path",
//    "body"}: what someone else did meanwhile; the walk fails unless that call succeeds
//   {"respond": "text or /regex/i", "with": "file", "method"?: "GET", "status"?: 200}: from now on,
//    every matching request is answered with that JSON file (beside the walk; `just sandbox walk`
//    carries its text in "answer"), never reaching the server; a later respond to the same address wins. A
//    staged answer shows the web app, never the server: the log says STAGED, walk.json "staged"
//   {"whole": "row css", "items": "css", "view": "css", "next": "css", "gap"?: 24, "nth"?: 0}: in the row, every
//    item drawn is wholly in its view or wholly out (none cut) and "next" starts within "gap" px after the last in view,
//    inside the window, as a tab strip's buttons do (rowLayout.ts); else the walk fails, naming what is wrong
// Only what walks use is here; README.md says how to add an action.
import { parseArgs } from "node:util";
import { originOrExit } from "../disposableTarget.mjs";
import { walk } from "./walk.ts";
import { firstLine, staged } from "./walkActions.ts";
import { type SegmentResult } from "./walkFormat.ts";
import { complain, say, writeVerdict } from "./walkOutput.ts";

const { values, positionals } = parseArgs({
  allowPositionals: true,
  options: {
    origin: { type: "string" },
    accounts: { type: "string" },
    out: { type: "string" },
    pages: { type: "string" },
  },
});
const [walkFile] = positionals;
if (
  walkFile === undefined ||
  values.origin === undefined ||
  values.accounts === undefined ||
  values.out === undefined
) {
  complain(
    "usage: node scripts/sandbox/drive.ts <walk.json> --origin <origin> --accounts <accounts.json> --out <folder> [--pages <pages.json>]",
  );
  process.exit(2);
}
const origin = originOrExit(values.origin);
// The verdict is written whatever ends the walk: a walk that couldn't go on says why.
const results: SegmentResult[] = [];
let walkFailure: string | undefined;
try {
  await walk({ file: walkFile, origin, accounts: values.accounts, pages: values.pages, out: values.out }, results);
} catch (error) {
  walkFailure = firstLine(error);
  say(`WALK FAILED: ${walkFailure}`);
}
writeVerdict(values.out, {
  segments: results,
  ...(staged.size === 0 ? {} : { staged: [...staged] }),
  ...(walkFailure === undefined ? {} : { failed: walkFailure }),
});
const passed =
  walkFailure === undefined && results.length > 0 && results.every((result) => result.failed === undefined);
process.exit(passed ? 0 : 1);
