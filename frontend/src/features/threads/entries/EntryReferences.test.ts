// @vitest-environment happy-dom
// Spec: Johannes, 4 Nov 16:32 ("The whole list seems like small simple changes, i wouldnprefer if they were integrated"),
// item 1: a Run's bare "#n" references say what they point to, as P2-3's input headings do ("aus Eintrag 43", a link up
// the page): "Antwortet auf Eintrag 68", a tool turn's outputs, a tool call's output entry. No text of the Run view
// names an entry by a bare "#n".
import { readFileSync } from "node:fs";
import path from "node:path";
import { createElement, type ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router";
import { beforeAll, describe, expect, it } from "vitest";
import type { HumanInputPayload } from "../../../api/threads/liveMessages";
import { appPaths } from "../../../shared/routing/appPaths";
import i18n from "../../../i18n";
import { ThreadContext, type ThreadContextValue } from "../page/threadPageContext";
import { HumanInputBody } from "./HumanStepEntries";
import { THREAD, toolFinished } from "./logFixtures";
import { toolCall } from "./toolCallFixtures";
import { toolCallLinks } from "./toolCallLinks";
import { ToolTurnFinishedBody } from "./ToolTurnEntries";

const context = { threadId: THREAD, stepName: (key: string) => key, overview: { projectId: "fictional-project" } } as unknown as ThreadContextValue;
const inRun = (element: ReactNode) => renderToStaticMarkup(createElement(MemoryRouter, null, createElement(ThreadContext.Provider, { value: context }, element)));
/** What a reader sees: the markup's text, without its attributes. */
const textOf = (markup: string) => markup.replace(/<[^>]*>/gu, "");

beforeAll(async () => {
  await i18n.changeLanguage("de");
});

describe("references to entries of this Run", () => {
  it("says which entry an answer answers, as a link up to it", () => {
    const answer = { kind: "human_input", answers_entry: 68, comment: null, choice: null, result: null } as unknown as HumanInputPayload;
    const markup = inRun(createElement(HumanInputBody, { payload: answer }));

    expect(textOf(markup)).toContain("Antwortet auf Eintrag 68");
    expect(textOf(markup)).not.toContain("#68");
    expect(markup).toContain(`href="${appPaths.thread(THREAD, 68)}"`);
  });

  it("names a tool turn's outputs as entries, each a link up to it", () => {
    const finished = toolFinished(9, "turn-1", "completed", [7, 8]);
    if (finished.payload.kind !== "tool_turn_finished") throw new Error("fixture");
    const markup = inRun(createElement(ToolTurnFinishedBody, { payload: finished.payload }));

    expect(textOf(markup)).toContain("Eintrag 7");
    expect(textOf(markup)).toContain("Eintrag 8");
    expect(textOf(markup)).not.toMatch(/#\d/u);
    expect(markup).toContain(`href="${appPaths.thread(THREAD, 8)}"`);
  });

  it("names a tool call's output entry in words", () => {
    const { payload } = toolCall(1, { result_summary: { output_entry: 12 } });
    const words = (entry: number) => i18n.t("threads.log.entry", { entry });
    expect(toolCallLinks(payload, words, THREAD, THREAD).map((link) => link.label)).toEqual(["Eintrag 12"]);
  });
});

describe("the Run view's texts", () => {
  it("name no entry by a bare #n, in English or German", () => {
    const bare = ["en", "de"].flatMap((language) =>
      ["threads", "chatReferences"].flatMap((namespace) => {
        const texts = readFileSync(path.resolve(import.meta.dirname, `../../../i18n/locales/${language}/${namespace}.json`), "utf8");
        // "#{{n}}" says what it points to only right after "entry" / "Eintrag".
        return [...texts.matchAll(/"([^"]+)": "([^"]*?)(\S*) #\{\{/gu)].filter((match) => !/(entry|eintrag)$/iu.test(match[3] ?? "")).map((match) => `${language}/${namespace}: ${match[1] ?? ""}`);
      }),
    );
    expect(bare).toEqual([]);
  });
});
