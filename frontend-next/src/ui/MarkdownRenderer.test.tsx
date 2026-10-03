import { fireEvent, render, screen } from "@testing-library/react";
import { expect, test } from "vitest";
import MarkdownRenderer from "./MarkdownRenderer";

test("folded Markdown headings preserve keyboard navigation and section boundaries", () => {
  render(<MarkdownRenderer content={"# First\nFirst paragraph\n# Second\nSecond paragraph"} collapsibleHeadings collapsibleDefaultOpen={false} />);
  expect(screen.queryByText("First paragraph")).toBeNull();
  fireEvent.keyDown(screen.getByRole("button", { name: "First" }), { key: "Enter" });
  expect(screen.getByText("First paragraph")).toBeVisible();
  expect(screen.queryByText("Second paragraph")).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "First" }));
  expect(screen.queryByText("First paragraph")).toBeNull();
});

test("Markdown does not render untrusted raw HTML elements", () => {
  const { container } = render(<MarkdownRenderer content={'Text\n\n<iframe src="https://example.test" />'} />);
  expect(container.querySelector("iframe")).toBeNull();
  expect(screen.getByText("Text")).toBeVisible();
});
