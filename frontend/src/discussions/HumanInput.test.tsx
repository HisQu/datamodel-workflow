import React from "react";
import "@testing-library/jest-dom";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import useBackendClient from "../api/useBackendClient";
import HumanInput from "./HumanInput";
import { owner as ownerId, run, node, reviewStep as step, result as target, recording } from "./fixtures.testSupport";

jest.mock("../api/useBackendClient", () => ({ __esModule: true, default: jest.fn(), requireData: jest.requireActual("../api/useBackendClient").requireData }));
jest.mock("openapi-fetch", () => ({ __esModule: true, default: jest.fn() }));
let queries: QueryClient;
let post: jest.Mock;
beforeEach(() => {
  Object.defineProperty(globalThis, "crypto", { configurable: true, value: { randomUUID: () => "fictional-operation" } });
  queries = new QueryClient({ defaultOptions: { mutations: { retry: false } } });
  post = jest.fn(async () => ({ data: run, response: { ok: true, status: 202 } }));
  (useBackendClient as jest.Mock).mockReturnValue({ POST: post });
});
afterEach(() => queries.clear());

test("the assigned actor and the frozen target are required", () => {
  const view = render(<QueryClientProvider client={queries}><HumanInput ownerId={ownerId} run={run}
    node={{ ...node, awaiting_actor_id: "fictional-other" }} step={step} target={target} recording={recording} onSaved={jest.fn()} /></QueryClientProvider>);
  expect(screen.getByLabelText("Reason")).toBeDisabled();
  expect(screen.getByText("Mark reviewed")).toBeDisabled();
  view.rerender(<QueryClientProvider client={queries}><HumanInput ownerId={ownerId} run={run}
    node={node} step={step} recording={recording} onSaved={jest.fn()} /></QueryClientProvider>);
  fireEvent.change(screen.getByLabelText("Reason"), { target: { value: "Checked fictional evidence" } });
  expect(screen.getByText("Mark reviewed")).toBeDisabled();
  expect(post).not.toHaveBeenCalled();
});

test("a late human-input response cannot refresh a different thread", async () => {
  let resolvePost!: (value: unknown) => void;
  post.mockImplementation(() => new Promise(resolve => { resolvePost = resolve; }));
  const onSaved = jest.fn();
  const view = render(<QueryClientProvider client={queries}><HumanInput key="first" ownerId={ownerId} run={run}
    node={node} step={step} target={target} recording={recording} onSaved={onSaved} /></QueryClientProvider>);
  fireEvent.change(screen.getByLabelText("Reason"), { target: { value: "Checked fictional evidence" } });
  fireEvent.click(screen.getByText("Mark reviewed"));
  await waitFor(() => expect(post).toHaveBeenCalled());
  view.rerender(<QueryClientProvider client={queries}><HumanInput key="second" ownerId={ownerId}
    run={{ ...run, thread_id: "fictional-next" }} node={node} step={step} target={target} recording={recording} onSaved={onSaved} /></QueryClientProvider>);
  await act(async () => { resolvePost({ data: run, response: { ok: true, status: 202 } }); });
  expect(screen.getByLabelText("Reason")).toHaveValue("");
  expect(onSaved).not.toHaveBeenCalled();
});
