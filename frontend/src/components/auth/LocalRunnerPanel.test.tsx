import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { FetchJSON } from "../../api/client";
import LocalRunnerPanel from "./LocalRunnerPanel";

jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));

const device = (status: "active" | "revoked" = "active") => ({
  id: "device one", label: "Laptop", status, online: false, ready: false,
  created_at: "2026-09-25T00:00:00Z", last_seen_at: null, revoked_at: null,
  reported_providers: [],
});

test("pairing code is shown once and installation or provider sign-in are not offered as browser actions", async () => {
  const fetchJSON = jest.fn((url: string, init?: RequestInit) =>
    init?.method === "POST" ? Promise.resolve({ code: "ONE-TIME", expires_at: "2026-09-26T00:00:00Z" }) :
      Promise.resolve({ items: [] })) as unknown as FetchJSON;
  render(<LocalRunnerPanel fetchJSON={fetchJSON} ownerId="owner-a" />);
  fireEvent.click(await screen.findByRole("button", { name: "profile.runnerPair" }));
  expect(await screen.findByText("ONE-TIME")).toBeTruthy();
  expect(screen.queryByRole("button", { name: /install|sign in|update/i })).toBeNull();
  expect((fetchJSON as jest.Mock).mock.calls.find(([, init]) => init?.method === "POST")[0])
    .toContain("/api/runners/pairings");
});

test("owner switch clears pairing code and ignores old device responses", async () => {
  let finishOld!: (value: unknown) => void;
  const oldList = new Promise(resolve => { finishOld = resolve; });
  const fetchJSON = jest.fn()
    .mockReturnValueOnce(oldList)
    .mockResolvedValueOnce({ code: "ONE-TIME", expires_at: "2026-09-26T00:00:00Z" })
    .mockResolvedValueOnce({ items: [device()] }) as FetchJSON;
  const view = render(<LocalRunnerPanel fetchJSON={fetchJSON} ownerId="owner-a" />);
  fireEvent.click(screen.getByRole("button", { name: "profile.runnerPair" }));
  expect(await screen.findByText("ONE-TIME")).toBeTruthy();
  view.rerender(<LocalRunnerPanel fetchJSON={fetchJSON} ownerId="owner-b" />);
  await screen.findByText("Laptop");
  expect(screen.queryByText("ONE-TIME")).toBeNull();
  finishOld({ items: [{ ...device(), label: "Old laptop" }] });
  await waitFor(() => expect(screen.queryByText("Old laptop")).toBeNull());
});

test("revoke updates the server-observed device status", async () => {
  let reads = 0;
  const fetchJSON = jest.fn((_url: string, init?: RequestInit) => {
    if (init?.method === "DELETE") return Promise.resolve(undefined);
    return Promise.resolve({ items: [device(++reads > 1 ? "revoked" : "active")] });
  }) as unknown as FetchJSON;
  render(<LocalRunnerPanel fetchJSON={fetchJSON} ownerId="owner-a" />);
  fireEvent.click(await screen.findByRole("button", { name: "profile.runnerRevoke" }));
  expect(await screen.findByText(/profile.runnerStatus.revoked/)).toBeTruthy();
  expect(screen.queryByRole("button", { name: "profile.runnerRevoke" })).toBeNull();
  expect((fetchJSON as jest.Mock).mock.calls.find(([, init]) => init?.method === "DELETE")[0])
    .toContain("/api/runners/device%20one");
});

test("paired computers remain reachable across pages", async () => {
  const fetchJSON = jest.fn()
    .mockResolvedValueOnce({ items: [device()], next_cursor: "page/1" })
    .mockResolvedValueOnce({ items: [{ ...device(), id: "two", label: "Desktop" }], next_cursor: null }) as FetchJSON;
  render(<LocalRunnerPanel fetchJSON={fetchJSON} ownerId="owner-a" />);
  fireEvent.click(await screen.findByRole("button", { name: "profile.runnerLoadMore" }));
  expect(await screen.findByText("Desktop")).toBeTruthy();
  expect((fetchJSON as jest.Mock).mock.calls[1][0]).toContain("after=page%2F1");
});
