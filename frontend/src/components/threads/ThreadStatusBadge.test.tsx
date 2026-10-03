import React from "react";
import { render, screen } from "@testing-library/react";
import ThreadStatusBadge from "./ThreadStatusBadge";
import { ThreadStatus } from "../../threads/types";

jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));

test.each<[ThreadStatus, string, string]>([
  ["needs_input", "info", "needs_input"],
  ["needs_review", "info", "needs_review"],
  ["accepted", "success", "accepted"],
  ["completed", "neutral", "completed"],
  ["rejected", "danger", "rejected"],
  ["failed", "danger", "failed"],
  ["discarded", "danger", "discarded"],
  ["running", "working", "running"],
  ["queued", "working", "queued"],
  ["cancelled", "neutral", "cancelled"],
])("%s has a text label, recognizable icon and %s tone", (status, tone, label) => {
  render(<ThreadStatusBadge status={status} task="annotation" />);
  // The badge is a visual status token; its classes and decorative SVG have no accessible role.
  // eslint-disable-next-line testing-library/no-node-access -- Inspect the rendered status token's visual class contract.
  const badge = screen.getByText(`threads.status.${label}`).parentElement!;
  expect(badge.classList.contains("thread-status-badge")).toBe(true);
  expect(badge.classList.contains(tone === "neutral" ? "app-chip" : `app-chip-${tone}`)).toBe(true);
  // eslint-disable-next-line testing-library/no-node-access -- Verify the status icon remains decorative to assistive technology.
  expect(badge.querySelector("svg")?.getAttribute("aria-hidden")).toBe("true");
});

test.each(["datamodel", "extraction"] as const)("completed %s shows completion without acceptance", task => {
  render(<ThreadStatusBadge status="completed" task={task} />);
  expect(screen.getByText("threads.status.completed")).toBeTruthy();
  expect(screen.queryByText("threads.status.reviewed")).toBeNull();
  expect(screen.queryByText("threads.status.accepted")).toBeNull();
});

test("completed modelling and extraction work retains the Reviewed label", () => {
  const view = render(<ThreadStatusBadge status="accepted" task="datamodel" compact />);
  expect(screen.getByText("threads.status.reviewed")).toBeTruthy();
  // eslint-disable-next-line testing-library/no-node-access -- The compact visual variant is represented by this CSS class.
  expect(screen.getByText("threads.status.reviewed").parentElement?.classList.contains("thread-status-badge-compact")).toBe(true);
  view.rerender(<ThreadStatusBadge status="accepted" task="extraction" />);
  expect(screen.getByText("threads.status.reviewed")).toBeTruthy();
});
