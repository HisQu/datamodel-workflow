import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { FetchJSON } from "../../api/client";
import ConnectionsPanel from "./ConnectionsPanel";

const mockT = (key: string) => key;
jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: mockT }) }));
afterEach(() => jest.restoreAllMocks());
const connection = (id: string, status: "active" | "revoked" = "active") => ({
  id, provider: "openai", label: id, status, created_at: "2026-09-25T00:00:00Z", revoked_at: null,
});

test("the key is input-only, cleared on submission, and absent from returned metadata", async () => {
  const storageWrite = jest.spyOn(Storage.prototype, "setItem");
  const fetchJSON = jest.fn((url: string, init?: RequestInit) => {
    if (url.endsWith("/api/connections") && init?.method === "POST") return Promise.resolve(connection("Research A"));
    return Promise.resolve({ items: [] });
  }) as unknown as FetchJSON;
  render(<ConnectionsPanel fetchJSON={fetchJSON} ownerId="owner-a" />);
  await screen.findByLabelText("profile.connectionKey");
  fireEvent.change(screen.getByLabelText("profile.connectionLabel"), { target: { value: "Research A" } });
  fireEvent.change(screen.getByLabelText("profile.connectionKey"), { target: { value: "test-only-placeholder" } });
  fireEvent.click(screen.getByRole("button", { name: "profile.connectionCreate" }));
  expect((screen.getByLabelText("profile.connectionKey") as HTMLInputElement).value).toBe("");
  await waitFor(() => expect(fetchJSON).toHaveBeenCalledTimes(3));
  const request = (fetchJSON as jest.Mock).mock.calls.find(([, init]) => init?.method === "POST");
  expect(JSON.parse(request[1].body)).toEqual({ provider: "openai", label: "Research A", api_key: "test-only-placeholder" });
  expect(document.body.textContent).not.toContain("test-only-placeholder");
  expect(storageWrite).not.toHaveBeenCalled();
  storageWrite.mockRestore();
});

test("owner switch immediately clears connection metadata and key, ignoring late old-owner reads", async () => {
  let finishOld!: (value: unknown) => void;
  const oldList = new Promise(resolve => { finishOld = resolve; });
  const fetchJSON = jest.fn().mockReturnValueOnce(oldList).mockResolvedValue({ items: [connection("Owner B")] }) as FetchJSON;
  const view = render(<ConnectionsPanel fetchJSON={fetchJSON} ownerId="owner-a" />);
  fireEvent.change(screen.getByLabelText("profile.connectionKey"), { target: { value: "discard-me" } });
  view.rerender(<ConnectionsPanel fetchJSON={fetchJSON} ownerId="owner-b" />);
  await screen.findByText("Owner B");
  expect((screen.getByLabelText("profile.connectionKey") as HTMLInputElement).value).toBe("");
  finishOld({ items: [connection("Owner A")] });
  await waitFor(() => expect(screen.queryByText("Owner A")).toBeNull());
  expect(document.body.textContent).not.toContain("discard-me");
});

test("a failed revoke stays actionable and retry reloads revoked metadata", async () => {
  let reads = 0;
  let deletes = 0;
  const fetchJSON = jest.fn((url: string, init?: RequestInit) => {
    if (init?.method === "DELETE") return ++deletes === 1 ? Promise.reject(new Error("offline")) : Promise.resolve({});
    if (url.includes("/api/connections?")) return Promise.resolve({ items: [connection("Research A", ++reads > 1 ? "revoked" : "active")] });
    return Promise.resolve({ status: "available", model_count: 0, checked_at: "2026-09-25T00:00:00Z" });
  }) as unknown as FetchJSON;
  render(<ConnectionsPanel fetchJSON={fetchJSON} ownerId="owner-a" />);
  expect(await screen.findByRole("button", { name: "profile.connectionRevoke" })).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "profile.connectionRevoke" }));
  expect((await screen.findByRole("alert")).textContent).toContain("profile.connectionRevokeFailed");
  fireEvent.click(screen.getByRole("button", { name: "profile.connectionRevoke" }));
  await screen.findByText(/profile.connectionStatus.revoked/);
  expect(screen.queryByRole("button", { name: "profile.connectionRevoke" })).toBeNull();
  expect(deletes).toBe(2);
});

test("paginated connection metadata remains reachable", async () => {
  const fetchJSON = jest.fn().mockResolvedValueOnce({ items: [connection("First")], next_cursor: "cursor/1" })
    .mockResolvedValueOnce({ items: [connection("Second")], next_cursor: null }) as FetchJSON;
  render(<ConnectionsPanel fetchJSON={fetchJSON} ownerId="owner-a" />);
  expect(await screen.findByText("First")).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "profile.connectionsLoadMore" }));
  expect(await screen.findByText("Second")).toBeTruthy();
  expect((fetchJSON as jest.Mock).mock.calls[1][0]).toContain("/api/connections?after=cursor%2F1");
});

test("test discovery calls the connection check without sending a key or completion request", async () => {
  const fetchJSON = jest.fn((url: string) => url.includes("/api/connections?") ?
    Promise.resolve({ items: [connection("Research A")], next_cursor: null }) :
    Promise.resolve({ status: "available", model_count: 1, checked_at: "2026-09-25T00:00:00Z" })) as unknown as FetchJSON;
  render(<ConnectionsPanel fetchJSON={fetchJSON} ownerId="owner-a" />);
  fireEvent.click(await screen.findByRole("button", { name: "profile.connectionTest" }));
  expect(await screen.findByText("profile.connectionDiscovery.available")).toBeTruthy();
  const request = (fetchJSON as jest.Mock).mock.calls[1];
  expect(request[0]).toContain("/api/connections/Research%20A/test");
  expect(request[1]).toEqual({ method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
});
