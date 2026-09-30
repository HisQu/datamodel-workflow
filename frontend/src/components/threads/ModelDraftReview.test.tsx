import React from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { DatamodelDraft } from "../../threads/types";
import ModelDraftReview from "./ModelDraftReview";

jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));

test("review shows the plan and model selected by the frozen terminal binding", async () => {
  const content: DatamodelDraft = {
    kind: "datamodel", schema_version: 1,
    selected_plan_stage_id: "plan", selected_model_stage_id: "model_b",
    stages: [
      { stage_id: "plan", proposal_kind: "plan", proposal: { questions: [
        { id: "q1", question: "Who petitioned?", rationale: "Question supported by the fixture source." },
      ] } },
      { stage_id: "model_a", proposal_kind: "model", proposal: { tbox: "first model" } },
      { stage_id: "replan", proposal_kind: "plan", proposal: { questions: [
        { id: "q2", question: "When did it happen?", rationale: "Question supported by the fixture source." },
      ] } },
      { stage_id: "model_b", proposal_kind: "model", proposal: { tbox: "terminal model" } },
    ],
  };
  render(<ModelDraftReview content={content} />);
  expect(screen.getByText("Who petitioned?")).toBeTruthy();
  expect(screen.queryByText("When did it happen?")).toBeNull();
  fireEvent.click(screen.getByText("threads.proposedTbox"));
  expect(await screen.findByText("terminal model")).toBeTruthy();
  expect(screen.queryByText("first model")).toBeNull();
});

test("a successful CQ stage remains visible while its plan awaits validation", () => {
  const content: DatamodelDraft = {
    kind: "datamodel", schema_version: 1, selected_plan_stage_id: "plan",
    selected_model_stage_id: "model", stages: [
      { stage_id: "questions", proposal_kind: "cq", report: { valid: true, issues: [] },
        proposal: { questions: [{ id: "q1", question: "Who petitioned?", rationale: "Question supported by the fixture source." }], unresolved: ["Identity remains uncertain."] } },
      { stage_id: "plan", proposal_kind: "plan", report: { valid: false, issues: [] },
        proposal: { questions: [{ id: "q2", question: "Changed question?", rationale: "Question supported by the fixture source." }] } },
    ],
  };
  render(<ModelDraftReview content={content} />);
  expect(screen.getByText("Who petitioned?")).toBeTruthy();
  expect(screen.queryByText("Changed question?")).toBeNull();
  expect(screen.getByText("threads.cqProposalPendingPlan")).toBeTruthy();
  expect(screen.getByText("Identity remains uncertain.")).toBeTruthy();
});
