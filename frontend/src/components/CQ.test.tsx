import React from "react";
import { render, screen } from "@testing-library/react";
import CQ from "./CQ";

jest.mock("react-i18next", () => ({
  useTranslation: () => ({ t: (key: string) => key }),
}));

test("saved questions appear from props and update when the record changes", () => {
  const fetchSpy = jest.spyOn(global, "fetch");
  const view = render(<CQ competency_questions={["Who is named?"]} />);

  expect(screen.getByText("Who is named?")).toBeTruthy();
  expect(screen.queryByRole("button")).toBeNull();

  view.rerender(<CQ competency_questions={["Where did it happen?"]} />);
  expect(screen.queryByText("Who is named?")).toBeNull();
  expect(screen.getByText("Where did it happen?")).toBeTruthy();
  expect(fetchSpy).not.toHaveBeenCalled();
  fetchSpy.mockRestore();
});

test("an empty saved question list has a clear read-only state", () => {
  render(<CQ competency_questions={[]} />);
  expect(screen.getByText("cq.empty")).toBeTruthy();
  expect(screen.queryByRole("button")).toBeNull();
});
