import { createElement } from "react";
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

const render = (shown: ThreadEntry, tone: "person" | "agent") =>
  renderToStaticMarkup(
    createElement(EntryFrame, { entry: shown, authorLabel: "Someone", layout: "card", tone, children: "body" }),
  );

// Spec: threads.md T-13: a reader of the open Run may use the reference it copies.
it("offers an entry a fork inherited for copying by the open Run, not by the Run that stores it", () => {
  const inherited = render({ ...message(2, "bo-2"), thread_id: "origin" }, "person");
  expect(inherited).toContain('title="fork#2"');
  expect(inherited).not.toContain("origin#2");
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
