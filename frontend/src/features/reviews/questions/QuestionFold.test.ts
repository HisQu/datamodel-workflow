// @vitest-environment happy-dom
// Spec: D6 fold (Johannes, 3 Nov: "Consolidate in DMWs review for now"). While the review step waits, a curator folds
// the question in focus with others at the head: they pick the question kept, the ones folded into it, and optionally
// new words; the fold goes to the Thread route and the review reads the new head. No fold is offered where the
// server would refuse it. Fictional data only.
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { ItemChange, Review } from "../../../api/content/reviewDecoders";
import i18n from "../../../i18n";
import { fictionalReview } from "../state/reviewFixtures";
import QuestionFold from "./QuestionFold";

const api = vi.hoisted(() => ({ foldQuestions: vi.fn(), questionsAt: vi.fn() }));
vi.mock("../../../api/content/questionFoldsApi", () => api);

const DRAFT: ItemChange = {
  kind: "competency_question",
  itemId: "q-draft",
  change: "added",
  name: "Who were Cloudvale's monks?",
  oldReference: null,
  newReference: "q-draft@b",
  triples: null,
  changedFields: null,
  librarySource: null,
};
const REMOVED: ItemChange = { ...DRAFT, change: "removed", newReference: null };
const QUESTIONS = [
  { itemId: "q-base", question: "Which fictional monks lived in Cloudvale?" },
  { itemId: "q-draft", question: "Who were Cloudvale's monks?" },
  { itemId: "q-other", question: "Name the monks of Cloudvale." },
];

function waitingReview(overrides: Partial<Review> = {}): Review {
  const review = fictionalReview({ reviewSubject: { threadId: "thread-1", stepKey: "review" }, items: [DRAFT] });
  return {
    ...review,
    summary: { ...review.summary, callerCurates: [{ kind: "competency_question", itemId: "q-draft" }] },
    ...overrides,
  };
}

let container: HTMLDivElement;
let root: Root;
const changed = vi.fn();

beforeEach(async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.clearAllMocks();
  api.questionsAt.mockResolvedValue(QUESTIONS);
  api.foldQuestions.mockResolvedValue({ head: "h2" });
  await i18n.changeLanguage("en");
  container = document.createElement("div");
  root = createRoot(container);
});

afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  vi.unstubAllGlobals();
});

async function show(review: Review, item: ItemChange = DRAFT): Promise<void> {
  await act(async () => {
    root.render(createElement(QuestionFold, { item, review, onChanged: changed }));
    await Promise.resolve();
  });
}

function button(label: string): HTMLButtonElement {
  const found = [...container.querySelectorAll("button")].find((candidate) => candidate.textContent === label);
  if (found === undefined) throw new Error(`no button ${label}`);
  return found;
}

async function click(target: HTMLElement): Promise<void> {
  await act(async () => {
    target.click();
    await Promise.resolve();
    await Promise.resolve();
  });
}

async function keep(itemId: string): Promise<void> {
  const select = container.querySelector("select");
  if (select === null) throw new Error("no kept question");
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "value")?.set?.call(select, itemId);
    select.dispatchEvent(new Event("change", { bubbles: true }));
    await Promise.resolve();
  });
}

async function words(text: string): Promise<void> {
  const input = container.querySelector<HTMLTextAreaElement>("textarea");
  if (input === null) throw new Error("no question words");
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")?.set?.call(input, text);
    input.dispatchEvent(new Event("input", { bubbles: true }));
    await Promise.resolve();
  });
}

function folded(itemId: string): HTMLInputElement {
  const box = container.querySelector<HTMLInputElement>(`input[type=checkbox][value="${itemId}"]`);
  if (box === null) throw new Error(`no checkbox for ${itemId}`);
  return box;
}

it("folds the question in focus into the one kept, with new words, and reads the new head", async () => {
  await show(waitingReview());
  await click(button(i18n.t("reviews.fold.open")));
  expect(api.questionsAt).toHaveBeenCalledWith("p", "h1", expect.anything());

  await keep("q-base");
  expect(folded("q-draft").checked).toBe(true);
  expect(container.querySelector<HTMLInputElement>('input[type=checkbox][value="q-base"]')).toBeNull();
  await click(folded("q-other"));
  await words("Which fictional monks lived in Cloudvale, by name?");
  await click(button(i18n.t("reviews.fold.submit")));

  expect(api.foldQuestions).toHaveBeenCalledWith("cs", {
    reviewedHead: "h1",
    keep: "q-base",
    fold: ["q-draft", "q-other"],
    question: "Which fictional monks lived in Cloudvale, by name?",
    clientKey: expect.any(String) as string,
  });
  expect(changed).toHaveBeenCalledOnce();
});

it("sends no new words when the kept question's own stay", async () => {
  await show(waitingReview());
  await click(button(i18n.t("reviews.fold.open")));
  await click(folded("q-other"));
  await click(button(i18n.t("reviews.fold.submit")));

  expect(api.foldQuestions).toHaveBeenCalledWith(
    "cs",
    expect.objectContaining({ keep: "q-draft", fold: ["q-other"], question: null }),
  );
});

it("folds nothing until a question is chosen to fold", async () => {
  await show(waitingReview());
  await click(button(i18n.t("reviews.fold.open")));
  const submit = button(i18n.t("reviews.fold.submit"));
  expect(submit.disabled || submit.getAttribute("aria-disabled") === "true").toBe(true);
});

it.each([
  ["no review step waits on it", waitingReview({ reviewSubject: null }), DRAFT],
  ["it was sent back", waitingReview({ changeSet: { ...waitingReview().changeSet, state: "sent_back" } }), DRAFT],
  [
    "the viewer doesn't curate it",
    waitingReview({ summary: { ...waitingReview().summary, callerCurates: [] } }),
    DRAFT,
  ],
  ["the question is removed", waitingReview(), REMOVED],
])("offers no fold where %s", async (_reason, review, item) => {
  await show(review, item);
  expect(container.textContent).toBe("");
});
