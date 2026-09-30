import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { FetchJSON } from "../../api/client";
import { createConnectionApi, ConnectionUsageSummary, PersonalConnection } from "../../connections/api";
import ConnectionUsagePanel from "./ConnectionUsagePanel";

jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));

const connection: PersonalConnection = {
  id: "personal/1", label: "Personal", provider: "openai", status: "active",
  created_at: "2026-09-25T00:00:00Z", revoked_at: null,
};
const usage: ConnectionUsageSummary = {
  policy: null, policy_version: 0, reserved_calls: 1, completed_calls: 1,
  pending_calls: 0, unknown_calls: 1, guard_tokens: 120,
  reported_input_tokens: null, reported_output_tokens: null,
  reported_cached_input_tokens: null, reported_input_calls: 0,
  reported_output_calls: 0, reported_cached_input_calls: 0,
  source: "local_provider_response", observed_at: null,
  provider_quota_remaining: null, provider_cost: null,
};

test("unknown provider quota, cost and token totals remain unknown after an on-demand read", async () => {
  const fetchJSON = jest.fn().mockResolvedValue(usage) as FetchJSON;
  render(<ConnectionUsagePanel ownerId="owner-a" connection={connection} api={createConnectionApi(fetchJSON)} />);
  expect(fetchJSON).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: "profile.connectionUsageCheck" }));
  expect(await screen.findByText("profile.connectionUsageNoPolicy")).toBeTruthy();
  expect(screen.getAllByText("profile.connectionUsageUnknown")).toHaveLength(5);
  expect((fetchJSON as jest.Mock).mock.calls[0][0]).toContain("/api/connections/personal%2F1/usage");
});

test("a finite policy sends the observed version and exact limits", async () => {
  const fetchJSON = jest.fn((_url: string, init?: RequestInit) => Promise.resolve(init?.method === "PUT" ? {
    ...usage, policy_version: 1,
    policy: { max_calls: 20, max_estimated_tokens: 30000, max_output_tokens: 1000 },
  } : usage)) as unknown as FetchJSON;
  render(<ConnectionUsagePanel ownerId="owner-a" connection={connection} api={createConnectionApi(fetchJSON)} />);
  fireEvent.click(screen.getByRole("button", { name: "profile.connectionUsageCheck" }));
  fireEvent.click(await screen.findByRole("button", { name: "profile.connectionUsageEdit" }));
  fireEvent.change(screen.getByLabelText("profile.connectionUsageField.max_calls"), { target: { value: "20" } });
  fireEvent.change(screen.getByLabelText("profile.connectionUsageField.max_estimated_tokens"), { target: { value: "30000" } });
  fireEvent.change(screen.getByLabelText("profile.connectionUsageField.max_output_tokens"), { target: { value: "1000" } });
  fireEvent.click(screen.getByRole("button", { name: "profile.connectionUsageSave" }));
  await waitFor(() => expect((fetchJSON as jest.Mock).mock.calls.some(([, init]) => init?.method === "PUT")).toBe(true));
  const request = (fetchJSON as jest.Mock).mock.calls.find(([, init]) => init?.method === "PUT");
  expect(request[0]).toContain("/api/connections/personal%2F1/usage-policy");
  expect(JSON.parse(request[1].body)).toEqual({
    expected_version: 0, max_calls: 20, max_estimated_tokens: 30000, max_output_tokens: 1000,
  });
});

test("revoked connections keep usage readable without offering policy changes", async () => {
  const fetchJSON = jest.fn().mockResolvedValue(usage) as FetchJSON;
  render(<ConnectionUsagePanel ownerId="owner-a" connection={{ ...connection, status: "revoked" }}
    api={createConnectionApi(fetchJSON)} />);
  fireEvent.click(screen.getByRole("button", { name: "profile.connectionUsageCheck" }));
  expect(await screen.findByText("profile.connectionUsageNoPolicy")).toBeTruthy();
  expect(screen.queryByRole("button", { name: "profile.connectionUsageEdit" })).toBeNull();
});


test("provider-managed cap stays null while a user changes the call allowance", async () => {
  const managed = { ...usage, policy: { max_calls: 5, max_estimated_tokens: 10000, max_output_tokens: null } };
  const fetchJSON = jest.fn().mockResolvedValue(managed) as FetchJSON;
  render(<ConnectionUsagePanel ownerId="owner-a" connection={connection} api={createConnectionApi(fetchJSON)} />);
  fireEvent.click(screen.getByRole("button", { name: "profile.connectionUsageCheck" }));
  expect(await screen.findByText("profile.connectionUsageProviderManagedPolicy")).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "profile.connectionUsageEdit" }));
  expect((screen.getByLabelText("profile.connectionUsageField.max_output_tokens") as HTMLInputElement).value).toBe("");
  fireEvent.change(screen.getByLabelText("profile.connectionUsageField.max_calls"), { target: { value: "6" } });
  fireEvent.click(screen.getByRole("button", { name: "profile.connectionUsageSave" }));
  await waitFor(() => expect((fetchJSON as jest.Mock).mock.calls.some(([, init]) => init?.method === "PUT")).toBe(true));
  const request = (fetchJSON as jest.Mock).mock.calls.find(([, init]) => init?.method === "PUT");
  expect(JSON.parse(request[1].body)).toEqual({
    expected_version: 0, max_calls: 6, max_estimated_tokens: 10000, max_output_tokens: null,
  });
});
