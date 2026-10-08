import React from "react";
import "@testing-library/jest-dom";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import useBackendClient from "../api/useBackendClient";
import ModelMergeEditor from "./ModelMergeEditor";
import { result, modelReview as review, mergePreview as preview } from "./fixtures.testSupport";

jest.mock("../api/useBackendClient", () => ({ __esModule: true, default: jest.fn(), requireData: jest.requireActual("../api/useBackendClient").requireData }));
jest.mock("openapi-fetch", () => ({ __esModule: true, default: jest.fn() }));
jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
jest.mock("../components/ontology/review/OntologyMergeEntityCard", () => ({
  __esModule: true, default: ({ onDecisionChange }: { onDecisionChange: (value: unknown) => void }) =>
    <button onClick={() => onDecisionChange({ operation: "reject", target_iri: "", target_document: "", fields: {} })}>Change fixture decision</button>,
}));

const reference = result.reference;
const response = (data: unknown) => ({ data, response: { ok: true, status: 200 } });
let queries: QueryClient;
let post: jest.Mock;

beforeEach(() => {
  queries = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
  post = jest.fn(async (path: string) => response(path === "/api/results/model-review" ? review : preview));
  (useBackendClient as jest.Mock).mockReturnValue({ POST: post });
});
afterEach(() => queries.clear());

test("changed decisions discard an in-flight merge preview", async () => {
  let resolvePreview!: (value: unknown) => void;
  post.mockImplementation((path: string) => path === "/api/results/model-review" ? Promise.resolve(response(review))
    : new Promise(resolve => { resolvePreview = resolve; }));
  const onUseProposal = jest.fn();
  render(<QueryClientProvider client={queries}><ModelMergeEditor ownerId="fictional-owner" reference={reference}
    disabled={false} onUseProposal={onUseProposal} /></QueryClientProvider>);
  fireEvent.click(await screen.findByText("Preview merge"));
  await waitFor(() => expect(post).toHaveBeenCalledWith("/api/results/model-review/preview", { body: {
    reference, expected_review_sha256: review.review_sha256, decisions: [{ operation: "reject", source_iri: "urn:fictional:term" }],
  } }));
  fireEvent.click(screen.getByText("Change fixture decision"));
  await act(async () => { resolvePreview(response(preview)); });
  expect(screen.queryByText("Use proposal")).not.toBeInTheDocument();
  expect(onUseProposal).not.toHaveBeenCalled();
});

test("wrong result hashes cannot author a proposal", async () => {
  post.mockImplementation(async (path: string) => response(path === "/api/results/model-review" ? review
    : { ...preview, reference: { ...reference, sha256: "foreign-hash" } }));
  render(<QueryClientProvider client={queries}><ModelMergeEditor ownerId="fictional-owner" reference={reference}
    disabled={false} onUseProposal={jest.fn()} /></QueryClientProvider>);
  fireEvent.click(await screen.findByText("Preview merge"));
  await screen.findByText("The merge preview does not match this review.");
  expect(screen.queryByText("Use proposal")).not.toBeInTheDocument();
});

test("disabling human editing invalidates an already prepared proposal", async () => {
  const onUseProposal = jest.fn();
  const view = render(<QueryClientProvider client={queries}><ModelMergeEditor ownerId="fictional-owner" reference={reference}
    disabled={false} onUseProposal={onUseProposal} /></QueryClientProvider>);
  fireEvent.click(await screen.findByText("Preview merge"));
  await screen.findByText("Use proposal");
  view.rerender(<QueryClientProvider client={queries}><ModelMergeEditor ownerId="fictional-owner" reference={reference}
    disabled onUseProposal={onUseProposal} /></QueryClientProvider>);
  expect(screen.queryByText("Use proposal")).not.toBeInTheDocument();
  expect(onUseProposal).not.toHaveBeenCalled();
});
