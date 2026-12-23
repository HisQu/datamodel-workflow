// @vitest-environment happy-dom
// Spec: the 16:32 list, item 3 (Sol r1 S1 of 4 Nov): a fork onto a newer content version keeps its parent's first
// entry; its start's text still reads as the starter's message under the label of the Workflow version that start
// named, read at the start's own content version. A Run whose start is at its own content version reads nothing more.
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeAll, beforeEach, expect, it, vi } from "vitest";
import { literalType } from "../../../api/content/processTerms";
import type { ThreadEntry } from "../../../api/threads/liveMessages";
import i18n from "../../../i18n";
import { entry } from "./logFixtures";
import ThreadEntryView from "./ThreadEntryView";

const STARTER = "0192f0c6-0000-7000-8000-0000000000a1";
const INTENT = "Which persons requested a dispensation for a defect of birth?";
const WORKFLOW = `0192f0c6-0000-7000-8000-0000000000f1@${"1".repeat(40)}`;
const START_COMMIT = "a".repeat(40);
const FORK_COMMIT = "b".repeat(40);
const CONTENT = "0192f0c6-0000-7000-8000-0000000000c0";

const { listWorkflows, runCommit } = vi.hoisted(() => ({ listWorkflows: vi.fn(), runCommit: { value: "" } }));
vi.mock("../../../api/content/workflowsApi", async (importOriginal) => ({
  ...(await importOriginal<object>()),
  listWorkflows,
}));
vi.mock("../page/threadPageContext", () => ({
  useThreadContext: () => ({
    highlightedEntry: null,
    onForkAt: null,
    currentUserId: STARTER,
    nameOf: () => "Konrad Quellenfeld",
    stepName: (key: string) => key,
    overview: {
      workflow: WORKFLOW,
      waitingForSender: [],
      bindings: { content_version: `${CONTENT}@${runCommit.value}` },
    },
    workflowName: "Model a new regest entry (demo)",
    workflowNameOf: () => "Model a new regest entry (demo)",
    // The Run's own content version doesn't list the start's version.
    workflowInputsOf: () => null,
    stepInputIn: () => null,
  }),
}));
vi.mock("../../../ui/avatars/avatarVersions", () => ({ useAvatarVersion: () => null }));

let host: HTMLDivElement;
let root: Root;

const started = entry(1, {
  kind: "thread_started",
  title: "rv d1 10701617",
  project_id: "0192f0c6-0000-7000-8000-0000000000d0",
  workflow: WORKFLOW,
  bindings: { content_version: `${CONTENT}@${START_COMMIT}`, corpus_version: null, subject: null },
  input_values: { "propose.intent": INTENT },
} as unknown as ThreadEntry["payload"]);

beforeAll(async () => {
  await i18n.changeLanguage("de");
});
beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  listWorkflows.mockReset();
  listWorkflows.mockResolvedValue({
    version: `${CONTENT}@${START_COMMIT}`,
    workflows: [
      {
        reference: WORKFLOW,
        name: "Model",
        inputs: [
          {
            name: "intent",
            destination: "propose.intent",
            label: "Forschungsanliegen",
            accepts: [{ type: literalType("string") }],
            required: true,
          },
        ],
      },
    ],
  });
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
});
afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  host.remove();
});

async function show(): Promise<void> {
  await act(async () => {
    root.render(
      createElement(ThreadEntryView, {
        entry: { ...started, author: { kind: "user", user_id: STARTER } },
        turnStep: null,
      }),
    );
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
}

it("labels a fork's inherited start by the Workflow version it named, read at its own content version", async () => {
  runCommit.value = FORK_COMMIT;

  await show();

  expect(listWorkflows).toHaveBeenCalledWith("0192f0c6-0000-7000-8000-0000000000d0", START_COMMIT, expect.anything());
  expect(host.textContent).toContain("Forschungsanliegen");
  expect(host.textContent).toContain(INTENT);
});

it("reads no other content version for a start at the Run's own", async () => {
  runCommit.value = START_COMMIT;

  await show();

  expect(listWorkflows).not.toHaveBeenCalled();
});
