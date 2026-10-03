import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import ReviewedQuestionInput from "./ReviewedQuestionInput";
import type { SelectDecision } from "./reviewDecisions";

vi.mock("../i18n/useUiTranslation", () => ({ useUiTranslation: () => ({ t: (key: string) => key }) }));
afterEach(cleanup);

test.each(["ASK", "SELECT"] as const)("%s label associations remain within their instance when an identical question is mounted hidden", kind => {
  const hiddenAsk = vi.fn(), visibleAsk = vi.fn(), hiddenSelect = vi.fn(), visibleSelect = vi.fn();
  const select: SelectDecision = { mode: "rows", revision: "reviewed", variables: ["person"], rows: [{ person: { kind: "uri", value: "urn:person" } }] };
  render(<>
    <section data-testid="hidden" hidden><ReviewedQuestionInput inputId="same-question" kind={kind} variables={["person"]}
      ask={{ answer: "true", revision: "reviewed" }} select={select} onAsk={hiddenAsk} onSelect={hiddenSelect} /></section>
    <section data-testid="visible"><ReviewedQuestionInput inputId="same-question" kind={kind} variables={["person"]}
      ask={{ answer: "true", revision: "reviewed" }} select={select} onAsk={visibleAsk} onSelect={visibleSelect} /></section>
  </>);
  const visible = screen.getByTestId("visible");
  const ids = [...document.querySelectorAll("[id]")].map(element => element.id);
  expect(new Set(ids).size).toBe(ids.length);
  for (const label of visible.querySelectorAll<HTMLLabelElement>("label[for]")) {
    expect(label.control).not.toBeNull();
    expect(visible.contains(label.control)).toBe(true);
  }
  if (kind === "ASK") {
    fireEvent.change(within(visible).getByLabelText("threads.reviewedAnswer"), { target: { value: "false" } });
    expect(visibleAsk).toHaveBeenCalledWith({ answer: "false", revision: "" });
    expect(hiddenAsk).not.toHaveBeenCalled();
  } else {
    fireEvent.change(within(visible).getByLabelText("person"), { target: { value: "urn:changed" } });
    expect(visibleSelect).toHaveBeenCalledWith({ ...select, revision: "", rows: [{ person: { kind: "uri", value: "urn:changed" } }] });
    expect(hiddenSelect).not.toHaveBeenCalled();
  }
});
