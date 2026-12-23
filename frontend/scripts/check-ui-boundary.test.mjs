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
// form reaches a feature and the server. The way is named once, where ui/ hands over and where it
// arrives, with the path; a ui/ module on the way back is a start of its own.
it("names where reusable UI leads to a feature or the server, once per way, with its path", () => {
  const ways = withSource(
    {
      "ui/Button.tsx":
        'import Notice from "../errors/Notice";\nexport default function Button() { return Notice(); }\n',
      "errors/Notice.tsx": 'import Words from "../ui/Words";\nexport default function Notice() { return Words(); }\n',
      "ui/Words.tsx":
        'import { ask } from "../features/access/ask";\nexport default function Words() { return ask(); }\n',
      "features/access/ask.ts":
        'import { request } from "../../api/http/httpClient";\nexport const ask = () => request();\n',
      "api/http/httpClient.ts": "export const request = () => 1;\n",
    },
    (root) => uiCrossings(root),
  );
  expect(ways).toEqual([
    {
      from: "ui/Words.tsx",
      to: "features/access/ask.ts",
      importer: "ui/Words.tsx",
      target: "features/access/ask.ts",
      path: ["ui/Words.tsx", "features/access/ask.ts"],
    },
  ]);
});

// Spec: Sol round 1 on 232854e4d, P1 2 (the audit counts literal lazy imports): what reusable UI
// loads later, and a ".js" re-export TypeScript resolves to a .ts module, lead there too.
it("counts lazy imports and .js re-exports as ways", () => {
  const ways = withSource(
    {
      "ui/Panel.tsx":
        'export const later = () => import("../features/access/ask");\nexport { words } from "../errors/words.js";\n',
      "errors/words.ts": 'import { request } from "../api/http/httpClient";\nexport const words = () => request();\n',
      "features/access/ask.ts": "export const ask = () => 1;\n",
      "api/http/httpClient.ts": "export const request = () => 1;\n",
    },
    (root) => uiCrossings(root),
  );
  expect(ways.map((way) => `${way.to} ${way.target}`).sort()).toEqual([
    "errors/words.ts api/http/httpClient.ts",
    "features/access/ask.ts features/access/ask.ts",
  ]);
});

// Spec: what is not a flow: a type, and a pure decoder beside a module that calls the server.
it("lets reusable UI load types and pure modules", () => {
  const ways = withSource(
    {
      "ui/Panel.tsx": [
        'import type { Decision } from "../api/access/decisions";',
        'import { readDecision } from "../api/access/read";',
        "export default function Panel(decision: Decision) { return readDecision(decision); }",
      ].join("\n"),
      "api/access/decisions.ts":
        'import { request } from "../http/httpClient";\nexport type Decision = string;\nexport const load = () => request();\n',
      "api/access/read.ts": "export const readDecision = (value: unknown) => value;\n",
      "api/http/httpClient.ts": "export const request = () => 1;\n",
    },
    (root) => uiCrossings(root),
  );
  expect(ways).toEqual([]);
});

// Spec: Sol round 1 on 232854e4d, P1 3: an allowed way covers only its own arrival; a new
// dependency behind the same ui/ edge is a new way.
it("keeps an allowed way from covering a new arrival behind it", () => {
  const files = {
    "ui/Words.tsx": 'import { words } from "../api/words";\nexport default function Words() { return words(); }\n',
    "api/words.ts":
      'import { request } from "./http/httpClient";\nimport { ask } from "./access/requests";\nexport const words = () => [request(), ask()];\n',
    "api/access/requests.ts": 'import { send } from "../http/send";\nexport const ask = () => send();\n',
    "api/http/send.ts": 'import { request } from "./httpClient";\nexport const send = () => request();\n',
    "api/http/httpClient.ts": "export const request = () => 1;\n",
  };
  const allowed = [
    {
      from: "ui/Words.tsx",
      to: "api/words.ts",
      importer: "api/words.ts",
      target: "api/http/httpClient.ts",
      reason: "fictional",
    },
  ];
  const { unlisted, stale } = compareWithBaseline(
    withSource(files, (root) => uiCrossings(root)),
    allowed,
  );
  expect(stale).toEqual([]);
  expect(unlisted.map((way) => way.importer)).toEqual(["api/http/send.ts"]);
});

// Spec: AGENTS.md ratchet-baselines: a way not listed fails, a listed one that is gone fails
// too, and every entry says why it is allowed.
it("fails a way the baseline doesn't list, and an entry no way matches", () => {
  const found = [
    {
      from: "ui/Words.tsx",
      to: "features/access/ask.ts",
      importer: "ui/Words.tsx",
      target: "features/access/ask.ts",
      path: [],
    },
  ];
  const baseline = [
    {
      from: "ui/avatars/PersonAvatar.tsx",
      to: "api/avatarsApi.ts",
      importer: "api/avatarsApi.ts",
      target: "api/http/httpClient.ts",
      reason: "fictional",
    },
  ];
  expect(compareWithBaseline(found, baseline)).toEqual({ unlisted: found, stale: baseline });
  expect(compareWithBaseline(found, [{ ...found[0], reason: "fictional" }])).toEqual({ unlisted: [], stale: [] });
  expect(
    withoutReason([{ ...found[0], reason: " " }, { ...found[0] }, { ...found[0], reason: "fictional" }]),
  ).toHaveLength(2);
});
