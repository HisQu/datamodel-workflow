// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import type { ThreadEntry } from "../../../api/threads/liveMessages";
import EntryFrame from "./EntryFrame";
import { entry } from "./logFixtures";

const NAMES: Record<string, string> = { "ada-1": "Ada Curator", "bo-2": "Bo Reader" };
vi.mock("../page/threadPageContext", () => ({
  useThreadContext: () => ({
    threadId: "fork",
    highlightedEntry: null,
    onForkAt: null,
    currentUserId: "ada-1",
    nameOf: (userId: string) => NAMES[userId] ?? userId,
  }),
}));
vi.mock("../../../ui/avatars/avatarVersions", () => ({ useAvatarVersion: () => null }));

const WORDS = { kind: "message", text: "Fictional words.", mentions: [] } as const;

function message(number: number, userId: string): ThreadEntry {
  return { ...entry(number, { ...WORDS, mentions: [] }), author: { kind: "user", user_id: userId } };
}

const frame = (shown: ThreadEntry, tone: "person" | "agent") =>
  createElement(EntryFrame, { entry: shown, authorLabel: "Someone", layout: "card", tone, children: "body" });
const render = (shown: ThreadEntry, tone: "person" | "agent") => renderToStaticMarkup(frame(shown, tone));

// Spec: threads.md T-13: a reader of the open Run may use the reference it copies.
it("copies an entry a fork inherited by the open Run, not by the Run that stores it", async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const write = vi.spyOn(navigator.clipboard, "writeText").mockResolvedValue();
  const host = document.createElement("div");
  const root = createRoot(host);
  await act(async () => {
    root.render(frame({ ...message(2, "bo-2"), thread_id: "origin" }, "person"));
    await Promise.resolve();
  });
  await act(async () => {
    host.querySelector<HTMLButtonElement>("button")?.click();
    await Promise.resolve();
  });
  expect(write).toHaveBeenCalledExactlyOnceWith("fork#2");
  act(() => {
    root.unmount();
  });
  vi.unstubAllGlobals();
});

describe("avatars beside a Thread's messages (F14)", () => {
  it("puts the viewer's own on the right and another person's on the left", () => {
    const avatarOf = (markup: string) =>
      /<span aria-hidden="true" class="app-avatar[^"]*">(.*?)<\/span>/.exec(markup)?.[1];
    const own = render(message(1, "ada-1"), "person");
    expect(own).toContain("flex-row-reverse");
    const other = render(message(2, "bo-2"), "person");
    expect(other).not.toContain("flex-row-reverse");
    expect(avatarOf(own)).toContain("<svg");
    expect(avatarOf(other)).toContain("<svg");
    expect(avatarOf(own)).not.toBe(avatarOf(other));
  });

  it("gives an agent's card no person's avatar", () => {
    const answer: ThreadEntry = {
      ...entry(3, { ...WORDS, mentions: [] }),
      author: { kind: "agent", turn_id: "turn-1" },
    };
    expect(render(answer, "agent")).not.toContain("app-avatar");
  });
});
