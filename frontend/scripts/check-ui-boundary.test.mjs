import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { expect, it } from "vitest";
import { compareWithBaseline, uiCrossings } from "./check-ui-boundary.mjs";
import { withoutReason } from "./importGraph.mjs";

/** A fictional source root with `files` (path -> text), handed to `use` and removed after. */
function withSource(files, use) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "dmw-ui-boundary-"));
  try {
    for (const [file, text] of Object.entries(files)) {
      fs.mkdirSync(path.dirname(path.join(root, file)), { recursive: true });
      fs.writeFileSync(path.join(root, file), text);
    }
    return use(root);
  } finally {
    fs.rmSync(root, { recursive: true, force: true });
  }
}

// Spec: B1 (3 Dec audit, F1 and F2): a button that loads a notice that loads the access-request
// form reaches a feature and the server. The crossing is named once, where ui/ hands over, with
// the path; a ui/ module on the way back is named at its own edge.
it("names where reusable UI leads to a feature or the server, once per crossing, with its path", () => {
  const crossings = withSource({
    "ui/Button.tsx": 'import Notice from "../errors/Notice";\nexport default function Button() { return Notice(); }\n',
    "errors/Notice.tsx": 'import Words from "../ui/Words";\nexport default function Notice() { return Words(); }\n',
    "ui/Words.tsx": 'import { ask } from "../features/access/ask";\nexport default function Words() { return ask(); }\n',
    "features/access/ask.ts": 'import { request } from "../../api/http/httpClient";\nexport const ask = () => request();\n',
    "api/http/httpClient.ts": "export const request = () => 1;\n",
  }, (root) => uiCrossings(root));
  expect(crossings).toEqual([{ from: "ui/Words.tsx", to: "features/access/ask.ts", path: ["ui/Words.tsx", "features/access/ask.ts"] }]);
});

// Spec: what is not a flow: a type, a pure decoder, a lazy import, and data a feature's own view loads.
it("lets reusable UI load types, pure modules and lazy imports", () => {
  const crossings = withSource({
    "ui/Panel.tsx": [
      'import type { Decision } from "../api/access/decisions";',
      'import { readDecision } from "../api/access/read";',
      'export const later = () => import("../features/access/ask");',
      "export default function Panel(decision: Decision) { return readDecision(decision); }",
    ].join("\n"),
    "api/access/decisions.ts": 'import { request } from "../http/httpClient";\nexport type Decision = string;\nexport const load = () => request();\n',
    "api/access/read.ts": "export const readDecision = (value: unknown) => value;\n",
    "features/access/ask.ts": "export const ask = () => 1;\n",
    "api/http/httpClient.ts": "export const request = () => 1;\n",
  }, (root) => uiCrossings(root));
  expect(crossings).toEqual([]);
});

// Spec: AGENTS.md ratchet-baselines: a crossing not listed fails, a listed one that is gone fails
// too, and every entry says why it is allowed.
it("fails a crossing the baseline doesn't list, and an entry no crossing matches", () => {
  const found = [{ from: "ui/Words.tsx", to: "features/access/ask.ts", path: [] }];
  const baseline = [{ from: "ui/avatars/PersonAvatar.tsx", to: "api/avatarsApi.ts", reason: "fictional" }];
  expect(compareWithBaseline(found, baseline)).toEqual({ unlisted: found, stale: baseline });
  expect(compareWithBaseline(found, [{ ...found[0], reason: "fictional" }])).toEqual({ unlisted: [], stale: [] });
  expect(withoutReason([{ ...found[0], reason: " " }, { ...found[0] }, { ...found[0], reason: "fictional" }])).toHaveLength(2);
});
