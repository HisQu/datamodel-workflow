import { useState } from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import ReviewedSelectTable from "./ReviewedSelectTable";
import { type SelectDecision, validSelectDecision } from "./reviewDecisions";
import { test, expect, vi } from "vitest";

vi.mock("../i18n/useUiTranslation", () => ({ useUiTranslation: () => ({ t: (key: string) => key }) }));

test("reviewer enters a typed SELECT row without JSON authoring", () => {
  let latest: SelectDecision = { mode: "unset", revision: "", variables: ["person"], rows: [] };
  function Harness() {
    const [decision, setDecision] = useState(latest);
    return <ReviewedSelectTable questionId="q1" suggestedVariables={["person"]} decision={decision}
      onChange={value => { latest = value; setDecision(value); }} />;
  }
  render(<Harness />);
  fireEvent.change(screen.getByLabelText("threads.selectOutcome"), { target: { value: "rows" } });
  fireEvent.click(screen.getByRole("button", { name: "threads.addRow" }));
  fireEvent.change(screen.getByLabelText("person threads.termKind"), { target: { value: "uri" } });
  fireEvent.change(screen.getByLabelText("person"), { target: { value: "urn:person:1" } });
  expect(validSelectDecision(latest, ["person"], false)).toBe(true);
  expect(latest.rows).toEqual([{ person: { kind: "uri", value: "urn:person:1" } }]);
});
