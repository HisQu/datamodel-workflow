import React from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import DrawerTopBar from "./DrawerTopBar";

jest.mock("react-router-dom", () => ({ useLocation: () => ({ pathname: "/app", search: "?rid=RG-1" }) }));
jest.mock("../../ontologyBranch/BranchSelector", () => () => <button type="button">Branch</button>);
jest.mock("../ui/LanguageThemeControls", () => () => <div>Language and theme</div>);
jest.mock("../ui/TopbarControl", () => (props: { children: React.ReactNode }) => <a href="/app/profile">{props.children}</a>);

const t = (key: string) => ({
  "app.regestView": "Regest", "app.ontologyView": "Ontology", "app.splitView": "Split",
  "threads.view": "Threads", "app.title": "Regest Viewer", "drawer.openAria": "Open records",
  "app.profile": "Profile", "app.branch": "Branch",
}[key] ?? key);

test("all four views share the topbar switch and report the active view", () => {
  const change = jest.fn();
  render(<DrawerTopBar open={false} onOpenDrawer={jest.fn()} appView="threads" onAppViewChange={change} t={t} />);
  expect(screen.getByRole("button", { name: "Threads" }).getAttribute("aria-pressed")).toBe("true");
  fireEvent.click(screen.getByRole("button", { name: "Ontology" }));
  expect(change).toHaveBeenCalledWith("ontology");
  fireEvent.change(screen.getByRole("combobox", { name: "Regest Viewer" }), { target: { value: "split" } });
  expect(change).toHaveBeenLastCalledWith("split");
});

test("Threads layout hides the record drawer opener while retaining branch and profile", () => {
  render(<DrawerTopBar open={false} onOpenDrawer={jest.fn()} appView="threads" showRecordNavigation={false} t={t} />);
  expect(screen.queryByRole("button", { name: "Open records" })).toBeNull();
  expect(screen.getByRole("button", { name: "Branch" })).toBeTruthy();
  expect(screen.getByRole("link", { name: "Profile" })).toBeTruthy();
});
