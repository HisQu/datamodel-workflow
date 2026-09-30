import React from "react";
import { fireEvent, render, screen, within } from "@testing-library/react";
import DrawerTopBar from "./DrawerTopBar";

let mockPath = "/app";
let mockAccount: { username: string; portrait_data_url: string | null } | null = null;
jest.mock("react-router-dom", () => ({ useLocation: () => ({ pathname: mockPath, search: "?rid=RG-1" }) }));
jest.mock("../../ontologyBranch/BranchSelector", () => () => <button type="button">Branch</button>);
jest.mock("../ui/LanguageThemeControls", () => () => <div>Language and theme</div>);
jest.mock("../ui/TopbarControl", () => (props: { children: React.ReactNode;
  to: { pathname: string; search: string } }) =>
  <a href={`${props.to.pathname}${props.to.search}`}>{props.children}</a>);
jest.mock("../../auth/AuthContext", () => ({ useAuth: () => ({ account: mockAccount }) }));

function renderTopBar(props: Partial<React.ComponentProps<typeof DrawerTopBar>> = {}) {
  return render(<DrawerTopBar open={false} onOpenDrawer={jest.fn()} appView="threads" t={t} {...props} />);
}

const t = (key: string) => ({
  "app.regestView": "Regest", "app.ontologyView": "Ontology", "app.splitView": "Split",
  "threads.view": "Threads", "app.title": "Regest Viewer", "drawer.openAria": "Open records",
  "app.profile": "Profile", "app.branch": "Branch", "pipelines.title": "Pipelines",
}[key] ?? key);

test("all four views share the topbar switch and report the active view", () => {
  const change = jest.fn();
  renderTopBar({ onAppViewChange: change });
  expect(screen.getByRole("button", { name: "Threads" }).getAttribute("aria-pressed")).toBe("true");
  fireEvent.click(screen.getByRole("button", { name: "Ontology" }));
  expect(change).toHaveBeenCalledWith("ontology");
  fireEvent.change(screen.getByRole("combobox", { name: "Regest Viewer" }), { target: { value: "split" } });
  expect(change).toHaveBeenLastCalledWith("split");
});

test("Threads layout hides the record drawer opener while retaining branch and profile", () => {
  renderTopBar({ showRecordNavigation: false });
  expect(screen.queryByRole("button", { name: "Open records" })).toBeNull();
  expect(screen.getByRole("button", { name: "Branch" })).toBeTruthy();
  expect(screen.getByRole("link", { name: "Profile" })).toBeTruthy();
});

test("the top-right Profile link opens and closes Profile while keeping the current query", () => {
  mockPath = "/app";
  const view = renderTopBar();
  expect(screen.getByRole("link", { name: "Profile" }).getAttribute("href"))
    .toBe("/app/profile?rid=RG-1");
  mockPath = "/app/profile";
  view.rerender(<DrawerTopBar open={false} onOpenDrawer={jest.fn()} appView="threads" t={t} />);
  expect(screen.getByRole("link", { name: "Profile" }).getAttribute("href"))
    .toBe("/app?rid=RG-1");
  mockPath = "/app";
});

test("the Profile link displays the shared portrait without changing its accessible name", () => {
  mockAccount = { username: "Ada", portrait_data_url: "data:image/jpeg;base64,AAA" };
  renderTopBar();
  const link = screen.getByRole("link", { name: "Profile" });
  expect(within(link).getByAltText("").getAttribute("src")).toBe("data:image/jpeg;base64,AAA");
  mockAccount = null;
});


test("Pipelines is the last desktop and mobile destination", () => {
  const change = jest.fn();
  renderTopBar({ appView: "pipelines", showRecordNavigation: false, onAppViewChange: change });
  const buttons = within(screen.getByRole("group", { name: "Regest Viewer" })).getAllByRole("button");
  expect(buttons[buttons.length - 1].textContent).toBe("Pipelines");
  expect(buttons[buttons.length - 1].getAttribute("aria-pressed")).toBe("true");
  const select = screen.getByRole("combobox", { name: "Regest Viewer" });
  const options = within(select).getAllByRole("option");
  expect(options[options.length - 1].getAttribute("value")).toBe("pipelines");
  fireEvent.change(select, { target: { value: "pipelines" } });
  expect(change).toHaveBeenCalledWith("pipelines");
});
