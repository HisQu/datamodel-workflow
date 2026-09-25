import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { ApiClient } from "../../api/client";
import GenerationModelPicker from "./GenerationModelPicker";

jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));

const model = (connection_id: string) => ({ input_name: "same-model", provider: "openai",
  provider_model_id: "same-model", connection_id, connection_label: connection_id,
  display_name: "Same model", context_window_tokens: null, max_output_tokens: null,
  supports_tools: null, capability_source: "test", is_available: true });

test("personal model discovery is selected, paged and carries exact identity", async () => {
  const get = jest.fn().mockImplementation(async (url: string) => {
    if (url.startsWith("/api/connections?")) {
      const after = new URLSearchParams(url.split("?")[1]).get("after");
      return after ? { items: [{ id: "personal-b", label: "Research B", provider: "openai", status: "active" }], next_cursor: null }
        : { items: [{ id: "personal-a", label: "Research A", provider: "openai", status: "active" }], next_cursor: "personal-a" };
    }
    const id = new URLSearchParams(url.split("?")[1]).get("connection_id");
    return { success: true, models: [model(id || "installation")],
      default_provider: "openai", default_model: "same-model" };
  });
  const api: ApiClient = { get, post: jest.fn(), put: jest.fn() };
  const onGenerate = jest.fn(async () => {});
  render(<GenerationModelPicker api={api} useCase="ontology" allowPersonal ownerId="owner"
    selectId="picker" buttonLabel="Run" busy={false} onGenerate={onGenerate} />);
  await waitFor(() => expect(screen.getByRole("option", { name: /Research A/ })).toBeTruthy());
  expect(get).not.toHaveBeenCalledWith(expect.stringContaining("connection_id=personal-a"));
  fireEvent.click(screen.getByRole("button", { name: "threads.loadMoreConnections" }));
  await waitFor(() => expect(screen.getByRole("option", { name: /Research B/ })).toBeTruthy());
  fireEvent.change(screen.getByLabelText("threads.connection"), { target: { value: "personal-b" } });
  await waitFor(() => expect(get).toHaveBeenCalledWith(
    "/api/models/catalog?use_case=ontology&connection_id=personal-b"));
  await waitFor(() => expect(screen.getByRole("option", { name: "Same model (openai)" })).toBeTruthy());
  fireEvent.change(screen.getByLabelText("threads.model"), {
    target: { value: JSON.stringify(["personal-b", "openai", "same-model"]) },
  });
  fireEvent.click(screen.getByRole("button", { name: "Run" }));
  expect(onGenerate).toHaveBeenCalledWith({ provider: "openai", model: "same-model", connection_id: "personal-b" });
});

test("legacy picker only requests installation catalogue", async () => {
  const get = jest.fn(async () => ({ success: true, models: [model("installation")] }));
  render(<GenerationModelPicker api={{ get, post: jest.fn(), put: jest.fn() } as unknown as ApiClient} useCase="ner"
    selectId="legacy" buttonLabel="Run" busy={false} onGenerate={async () => {}} />);
  await waitFor(() => expect(get).toHaveBeenCalledWith(
    "/api/models/catalog?use_case=ner&connection_id=installation"));
  expect(get).toHaveBeenCalledTimes(1);
  expect(screen.queryByLabelText("threads.connection")).toBeNull();
});

test("owner switch hides old connection choices and discards a late metadata page", async () => {
  let finishOld!: (value: { items: Array<{ id: string; label: string; provider: string; status: string }>; next_cursor: null }) => void;
  const oldPage = new Promise(resolve => { finishOld = resolve; });
  const get = jest.fn().mockImplementation((url: string) => url.startsWith("/api/connections?")
    ? get.mock.calls.filter(([path]) => String(path).startsWith("/api/connections?")).length === 1
      ? oldPage : Promise.resolve({ items: [{ id: "new-owner", label: "New owner", provider: "openai", status: "active" }], next_cursor: null })
    : Promise.resolve({ success: true, models: [model("installation")] }));
  const api = { get, post: jest.fn(), put: jest.fn() } as unknown as ApiClient;
  const view = render(<GenerationModelPicker api={api} useCase="ner" allowPersonal ownerId="old"
    selectId="owner-picker" buttonLabel="Run" busy={false} onGenerate={async () => {}} />);
  view.rerender(<GenerationModelPicker api={api} useCase="ner" allowPersonal ownerId="new"
    selectId="owner-picker" buttonLabel="Run" busy={false} onGenerate={async () => {}} />);
  await waitFor(() => expect(screen.getByRole("option", { name: /New owner/ })).toBeTruthy());
  finishOld({ items: [{ id: "old-owner", label: "Old owner", provider: "openai", status: "active" }], next_cursor: null });
  await waitFor(() => expect(screen.queryByRole("option", { name: /Old owner/ })).toBeNull());
});
