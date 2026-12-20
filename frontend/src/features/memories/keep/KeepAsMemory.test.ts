// @vitest-environment happy-dom
import { act, createElement, useMemo, useState } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { ThreadEntry } from "../../../api/threads/liveMessages";
import i18n from "../../../i18n";
import KeepAsMemory from "./KeepAsMemory";
import { ENTRY_BODY_ATTRIBUTE } from "./selectionPassages";

const prepare = vi.hoisted(() => vi.fn());
vi.mock("../../threads/prepare", () => ({ useThreadPreparation: () => ({ prepare }) }));

const message = (threadId: string, number: number, text: string): ThreadEntry =>
  ({
    thread_id: threadId,
    number,
    at: "2026-10-28T20:00:00Z",
    author: { kind: "user", user_id: "fictional-user" },
    payload: { kind: "message", text, mentions: [] },
  }) as unknown as ThreadEntry;

/** One Thread as its view mounts it: its log, and Keep as memory reading that log. */
function Thread({ threadId, entries }: { threadId: string; entries: readonly ThreadEntry[] }) {
  const [element, setElement] = useState<HTMLDivElement | null>(null);
  const log = useMemo(() => ({ current: element }), [element]);
  return createElement(
    "section",
    { "data-thread": threadId },
    createElement(
      "div",
      { ref: setElement },
      entries.map((entry) =>
        createElement(
          "div",
          { key: entry.number, [ENTRY_BODY_ATTRIBUTE]: entry.number },
          (entry.payload as { text: string }).text,
        ),
      ),
    ),
    createElement(KeepAsMemory, { projectId: "fictional-project", threadId, entries, log }),
  );
}

let host: HTMLDivElement;
let root: Root;

async function show(...threads: { threadId: string; entries: readonly ThreadEntry[] }[]) {
  await act(async () => {
    root.render(threads.map((thread) => createElement(Thread, { key: thread.threadId, ...thread })));
    await Promise.resolve();
  });
}

/** Select `text` in the given Thread's log, as a mouse drag does. */
async function select(threadId: string, text: string) {
  const root = host.querySelector(`[data-thread="${threadId}"]`);
  const walker = document.createTreeWalker(root ?? host, NodeFilter.SHOW_TEXT);
  for (let node = walker.nextNode(); node !== null; node = walker.nextNode()) {
    const at = node.textContent?.indexOf(text) ?? -1;
    if (at < 0) continue;
    const range = document.createRange();
    range.setStart(node, at);
    range.setEnd(node, at + text.length);
    window.getSelection()?.removeAllRanges();
    window.getSelection()?.addRange(range);
    await act(async () => {
      document.dispatchEvent(new Event("selectionchange"));
      await Promise.resolve();
    });
    return;
  }
  throw new Error(`No text ${text}`);
}

const keepButtons = () =>
  [...host.querySelectorAll("button")].filter((button) => button.textContent === i18n.t("memories.keepAction"));

beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
});
afterEach(async () => {
  window.getSelection()?.removeAllRanges();
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  host.remove();
  prepare.mockReset();
});

describe("keeping a selection as a memory (memory.md MEM-2, BA16-01)", () => {
  it("cites the Thread it was selected in, with another Thread beside it showing the same entry number and text", async () => {
    const shared = "Use the shared glossary.";
    await show(
      { threadId: "thread-a", entries: [message("thread-a", 4, shared)] },
      { threadId: "thread-b", entries: [message("thread-b", 4, shared)] },
    );
    await select("thread-a", shared);
    expect(keepButtons()).toHaveLength(1);
    await act(async () => {
      keepButtons()[0]?.click();
      await Promise.resolve();
    });
    expect(prepare).toHaveBeenCalledOnce();
    expect(prepare.mock.calls[0]?.[0]).toMatchObject({
      threadId: "thread-a",
      passages: [{ entry: "thread-a#4", quote: shared }],
    });
  });

  it("cites an entry a fork inherited by the Thread that holds it, the fork staying the memory's origin", async () => {
    await show({
      threadId: "fork",
      entries: [message("origin", 2, "Witness lists follow the dating clause."), message("fork", 3, "Agreed.")],
    });
    await select("fork", "Witness lists follow the dating clause.");
    await act(async () => {
      keepButtons()[0]?.click();
      await Promise.resolve();
    });
    expect(prepare.mock.calls[0]?.[0]).toMatchObject({ threadId: "fork", passages: [{ entry: "origin#2" }] });
  });
});
