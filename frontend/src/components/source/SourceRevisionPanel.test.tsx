import React from "react";
import "@testing-library/jest-dom";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import SourceRevisionPanel from "./SourceRevisionPanel";
import { ApiError } from "../../utils/apiError";
import { DocumentRef, SourceView } from "../../api/sourceRevisions";

let mockFetchJSON = jest.fn();
jest.mock("../../auth/AuthContext", () => ({ useAuth: () => ({ fetchJSON: mockFetchJSON }) }));
jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string, vars?: Record<string, unknown>) =>
  key + (vars?.revision ? ` ${vars.revision}` : "") + (vars?.number ? ` ${vars.number}` : "") }) }));

const ref = (revision: string): DocumentRef => ({ project_id: "p", corpus_id: "c", document_id: "a/b",
  revision, text_sha256: revision.padEnd(64, "0") });
const view = (revision: string, sections: string[], options: { current?: string; canEdit?: boolean } = {}): SourceView => ({
  revision: { document: ref(revision), sections, parent: revision === "r1" ? null : ref("r1"),
    author_id: "editor", reason: "OCR correction", created_at: "2026-09-24T00:00:00Z", origin: "manual" },
  current: ref(options.current ?? revision), original: ref("r1"), can_edit: options.canEdit ?? true, activated: true,
  derivative_recipes: [],
});

beforeEach(() => {
  let current = view("r1", ["Petcr\r\nnext", "second"]);
  mockFetchJSON = jest.fn(async (url: string, init?: RequestInit) => {
    if (url.includes("/api/corpus/source?")) return current;
    if (url.includes("/api/corpus/history?")) return { items: [], next_before: null };
    if (url.includes("/api/corpus/preview")) return { diff: "-Petcr\n+Peter", current: ref("r1") };
    if (url.includes("/api/corpus/revisions") && init?.method === "POST") {
      current = view("r2", ["Peter\r\nnext", "second"]);
      return current;
    }
    throw new Error(url);
  });
  Object.defineProperty(global, "crypto", { configurable: true, value: { randomUUID: () => "test-operation" } });
});

test("standalone Sources can show source text initially while the Regest default stays collapsed", async () => {
  const utils = render(<SourceRevisionPanel documentId="a/b" initiallyOpen showDerivatives />);
  expect(await screen.findByLabelText("sourceRevisions.section 1")).toBeInTheDocument();
  expect(screen.getByText("sourceDerivatives.title")).toBeInTheDocument();
  // The requested initially-open state is a native <details> disclosure contract.
  // eslint-disable-next-line testing-library/no-container, testing-library/no-node-access -- Select the native disclosure element to verify its open attribute.
  expect(utils.container.querySelector(".source-revisions > details")).toHaveAttribute("open");
  utils.unmount();
  render(<SourceRevisionPanel documentId="a/b" />);
  await screen.findByText(/sourceRevisions.title/);
  // The default Regest section's native <details> disclosure must start collapsed.
  // eslint-disable-next-line testing-library/no-node-access -- Inspect the native disclosure state because it has no role distinguishing the two sections.
  expect(screen.getByText(/sourceRevisions.title/).closest("details")).not.toHaveAttribute("open");
  expect(screen.queryByText("sourceDerivatives.title")).not.toBeInTheDocument();
});

async function startEdit() {
  render(<SourceRevisionPanel documentId="a/b" />);
  fireEvent.click(await screen.findByText(/sourceRevisions.title/));
  const first = await screen.findByLabelText("sourceRevisions.section 1") as HTMLTextAreaElement;
  fireEvent.change(first, { target: { value: "Peter\nnext" } });
  fireEvent.change(screen.getByLabelText("sourceRevisions.reason"), { target: { value: "Fix OCR" } });
  fireEvent.click(screen.getByText("sourceRevisions.preview"));
  await screen.findByText(/-Petcr/);
  return first;
}

test("previews and saves ordered sections with the original CRLF convention", async () => {
  await startEdit();
  fireEvent.click(screen.getByText("sourceRevisions.save"));
  await screen.findByText("sourceRevisions.saved");
  const previewCall = mockFetchJSON.mock.calls.find(([url]) => String(url).includes("/api/corpus/preview"));
  const saveCall = mockFetchJSON.mock.calls.find(([url]) => String(url).includes("/api/corpus/revisions"));
  expect(JSON.parse(previewCall[1].body)).toMatchObject({ document_id: "a/b", expected_revision: "r1",
    sections: ["Peter\r\nnext", "second"], reason: "Fix OCR" });
  expect(JSON.parse(saveCall[1].body).operation_id).toBe("test-operation");
  expect(screen.getByText("sourceRevisions.currentShort")).toBeInTheDocument();
});

test("a conflict keeps the typed draft and shows the latest text", async () => {
  let current = view("r1", ["Petcr"]);
  mockFetchJSON = jest.fn(async (url: string, init?: RequestInit) => {
    if (url.includes("/api/corpus/source?")) return current;
    if (url.includes("/api/corpus/history?")) return { items: [], next_before: null };
    if (url.includes("/api/corpus/preview")) return { diff: "-Petcr\n+Peter", current: ref("r1") };
    if (url.includes("/api/corpus/revisions") && init?.method === "POST") {
      current = view("r2", ["Petra"]);
      throw new ApiError("conflict", 409, JSON.stringify({ detail: { message: "conflict", current: ref("r2"), candidate: null } }), "application/json");
    }
    throw new Error(url);
  });
  render(<SourceRevisionPanel documentId="a/b" />);
  fireEvent.click(await screen.findByText(/sourceRevisions.title/));
  fireEvent.change(await screen.findByLabelText("sourceRevisions.section 1"), { target: { value: "Peter" } });
  fireEvent.change(screen.getByLabelText("sourceRevisions.reason"), { target: { value: "Fix OCR" } });
  fireEvent.click(screen.getByText("sourceRevisions.preview"));
  await screen.findByText(/-Petcr/);
  fireEvent.click(screen.getByText("sourceRevisions.save"));
  await screen.findByText("sourceRevisions.conflict");
  expect((screen.getByLabelText("sourceRevisions.section 1") as HTMLTextAreaElement).value).toBe("Peter");
  fireEvent.click(screen.getByText("sourceRevisions.latestText"));
  expect(await screen.findByText("Petra")).toBeInTheDocument();
});

test("retry after a lost response uses the same operation id", async () => {
  let saves = 0;
  const original = mockFetchJSON;
  mockFetchJSON = jest.fn(async (url: string, init?: RequestInit) => {
    if (url.includes("/api/corpus/revisions") && init?.method === "POST") {
      if (++saves === 1) throw new Error("connection lost");
      return view("r2", ["Peter\r\nnext", "second"]);
    }
    if (url.includes("/api/corpus/source?") && saves > 1)
      return view("r2", ["Peter\r\nnext", "second"]);
    return original(url, init);
  });
  await startEdit();
  fireEvent.click(screen.getByText("sourceRevisions.save"));
  await screen.findByText("connection lost");
  fireEvent.click(screen.getByText("sourceRevisions.save"));
  await screen.findByText("sourceRevisions.saved");
  const bodies = mockFetchJSON.mock.calls.filter(([url]) => String(url).includes("/api/corpus/revisions"))
    .map(([, init]) => JSON.parse(init.body));
  expect(bodies).toHaveLength(2);
  expect(bodies[0].operation_id).toBe(bodies[1].operation_id);
});

test("read-only sources cannot preview or save", async () => {
  mockFetchJSON.mockImplementation(async (url: string) => {
    if (url.includes("/api/corpus/source?")) return view("r1", ["Petcr"], { canEdit: false });
    if (url.includes("/api/corpus/history?")) return { items: [], next_before: null };
    throw new Error(url);
  });
  render(<SourceRevisionPanel documentId="a/b" />);
  fireEvent.click(await screen.findByText(/sourceRevisions.title/));
  expect(await screen.findByText("sourceRevisions.readOnly")).toBeInTheDocument();
  expect(screen.queryByText("sourceRevisions.save")).not.toBeInTheDocument();
});

test("current correction shows the original for comparison", async () => {
  mockFetchJSON.mockImplementation(async (url: string) => {
    if (url.includes("revision=r1")) return view("r1", ["Petcr"]);
    if (url.includes("/api/corpus/source?")) return view("r2", ["Peter"], { current: "r2" });
    if (url.includes("/api/corpus/history?")) return { items: [], next_before: null };
    throw new Error(url);
  });
  render(<SourceRevisionPanel documentId="a/b" />);
  fireEvent.click(await screen.findByText(/sourceRevisions.title/));
  fireEvent.click(await screen.findByText("sourceRevisions.compareOriginal"));
  expect(screen.getByText("Petcr")).toBeInTheDocument();
  expect(screen.getByText("sourceRevisions.correctionNotice")).toBeInTheDocument();
});

test("original comparison read failure is visible and retry preserves the edit", async () => {
  let originalReads = 0;
  mockFetchJSON.mockImplementation(async (url: string) => {
    if (url.includes("revision=r1")) {
      if (++originalReads === 1) throw new Error("comparison offline");
      return view("r1", ["Petcr"]);
    }
    if (url.includes("/api/corpus/source?")) return view("r2", ["Peter"], { current: "r2" });
    if (url.includes("/api/corpus/history?")) return { items: [], next_before: null };
    throw new Error(url);
  });
  render(<SourceRevisionPanel documentId="a/b" initiallyOpen />);
  expect(await screen.findByRole("alert")).toHaveTextContent("comparison offline");
  fireEvent.change(screen.getByLabelText("sourceRevisions.section 1"), { target: { value: "Petr" } });
  fireEvent.click(screen.getByText("sourceRevisions.retry"));
  fireEvent.click(await screen.findByText("sourceRevisions.compareOriginal"));
  expect(screen.getByText("Petcr")).toBeInTheDocument();
  expect((screen.getByLabelText("sourceRevisions.section 1") as HTMLTextAreaElement).value).toBe("Petr");
});

test("latest conflict read failure has its own retry without clearing the draft", async () => {
  let currentReads = 0;
  mockFetchJSON.mockImplementation(async (url: string, init?: RequestInit) => {
    if (url.includes("/api/corpus/source?")) {
      if (++currentReads === 2) throw new Error("latest offline");
      return currentReads > 1 ? view("r2", ["Petra"], { current: "r2" }) : view("r1", ["Petcr"]);
    }
    if (url.includes("/api/corpus/history?")) return { items: [], next_before: null };
    if (url.includes("/api/corpus/preview"))
      throw new ApiError("conflict", 409, JSON.stringify({ detail: { message: "conflict", current: ref("r2"), candidate: null } }), "application/json");
    throw new Error(`${url} ${init?.method}`);
  });
  render(<SourceRevisionPanel documentId="a/b" initiallyOpen />);
  const edit = await screen.findByLabelText("sourceRevisions.section 1") as HTMLTextAreaElement;
  fireEvent.change(edit, { target: { value: "Peter" } });
  fireEvent.change(screen.getByLabelText("sourceRevisions.reason"), { target: { value: "Fix OCR" } });
  fireEvent.click(screen.getByText("sourceRevisions.preview"));
  expect(await screen.findByText("latest offline")).toHaveAttribute("role", "alert");
  fireEvent.click(screen.getByText("sourceRevisions.retry"));
  fireEvent.click(await screen.findByText("sourceRevisions.latestText"));
  expect(screen.getByText("Petra")).toBeInTheDocument();
  expect(edit.value).toBe("Peter");
});

test("a late response for a previous document does not replace the new document", async () => {
  let finishOld!: (view: SourceView) => void;
  mockFetchJSON.mockImplementation(async (url: string) => {
    if (url.includes("document_id=a%2Fb")) return new Promise(resolve => { finishOld = resolve; });
    if (url.includes("document_id=next")) return view("r3", ["New document"], { current: "r3" });
    throw new Error(url);
  });
  const utils = render(<SourceRevisionPanel key="a/b" documentId="a/b" />);
  utils.rerender(<SourceRevisionPanel key="next" documentId="next" />);
  await waitFor(() => expect((screen.getByLabelText("sourceRevisions.section 1") as HTMLTextAreaElement).value).toBe("New document"));
  finishOld(view("r1", ["Old document"]));
  expect(screen.getByText("sourceRevisions.currentShort")).toBeInTheDocument();
});

test("late preview from another document cannot show a diff or clear new state", async () => {
  let finishPreview!: (value: { diff: string; current: DocumentRef }) => void;
  mockFetchJSON.mockImplementation(async (url: string) => {
    if (url.includes("/api/corpus/source?")) return url.includes("document_id=next")
      ? view("r3", ["New document"], { current: "r3" }) : view("r1", ["Petcr"]);
    if (url.includes("/api/corpus/history?")) return { items: [], next_before: null };
    if (url.includes("/api/corpus/preview")) return new Promise(resolve => { finishPreview = resolve; });
    throw new Error(url);
  });
  const utils = render(<SourceRevisionPanel documentId="a/b" />);
  fireEvent.click(await screen.findByText(/sourceRevisions.title/));
  fireEvent.change(await screen.findByLabelText("sourceRevisions.section 1"), { target: { value: "Peter" } });
  fireEvent.change(screen.getByLabelText("sourceRevisions.reason"), { target: { value: "OCR" } });
  fireEvent.click(screen.getByText("sourceRevisions.preview"));
  utils.rerender(<SourceRevisionPanel documentId="next" />);
  await waitFor(() => expect((screen.getByLabelText("sourceRevisions.section 1") as HTMLTextAreaElement).value).toBe("New document"));
  finishPreview({ diff: "old diff", current: ref("r1") });
  expect(screen.queryByText("old diff")).not.toBeInTheDocument();
  expect((screen.getByLabelText("sourceRevisions.section 1") as HTMLTextAreaElement).value).toBe("New document");
  expect(screen.getByText("sourceRevisions.refresh")).toBeEnabled();
});

test("late save from another document cannot show success or replace its text", async () => {
  let finishSave!: (value: SourceView) => void;
  mockFetchJSON.mockImplementation(async (url: string) => {
    if (url.includes("/api/corpus/source?")) return url.includes("document_id=next")
      ? view("r3", ["New document"], { current: "r3" }) : view("r1", ["Petcr"]);
    if (url.includes("/api/corpus/history?")) return { items: [], next_before: null };
    if (url.includes("/api/corpus/preview")) return { diff: "old diff", current: ref("r1") };
    if (url.includes("/api/corpus/revisions")) return new Promise(resolve => { finishSave = resolve; });
    throw new Error(url);
  });
  const utils = render(<SourceRevisionPanel documentId="a/b" />);
  fireEvent.click(await screen.findByText(/sourceRevisions.title/));
  fireEvent.change(await screen.findByLabelText("sourceRevisions.section 1"), { target: { value: "Peter" } });
  fireEvent.change(screen.getByLabelText("sourceRevisions.reason"), { target: { value: "OCR" } });
  fireEvent.click(screen.getByText("sourceRevisions.preview"));
  await screen.findByText("old diff");
  fireEvent.click(screen.getByText("sourceRevisions.save"));
  utils.rerender(<SourceRevisionPanel documentId="next" />);
  await waitFor(() => expect((screen.getByLabelText("sourceRevisions.section 1") as HTMLTextAreaElement).value).toBe("New document"));
  finishSave(view("r2", ["Peter"]));
  expect(screen.queryByText("sourceRevisions.saved")).not.toBeInTheDocument();
  expect((screen.getByLabelText("sourceRevisions.section 1") as HTMLTextAreaElement).value).toBe("New document");
  expect(screen.getByText("sourceRevisions.refresh")).toBeEnabled();
});

test("older history pages stay selectable through the same revision viewer", async () => {
  mockFetchJSON.mockImplementation(async (url: string) => {
    if (url.includes("/api/corpus/history?")) return url.includes("before=cursor%2Fone")
      ? { items: [view("r2", ["Older"], { current: "r4" }).revision], next_before: null }
      : { items: [view("r4", ["Current"], { current: "r4" }).revision,
        view("r3", ["Recent"], { current: "r4" }).revision], next_before: "cursor/one" };
    if (url.includes("revision=r1")) return view("r1", ["Original"], { current: "r4" });
    if (url.includes("revision=r2")) return view("r2", ["Older"], { current: "r4" });
    if (url.includes("/api/corpus/source?")) return view("r4", ["Current"], { current: "r4" });
    throw new Error(url);
  });
  render(<SourceRevisionPanel documentId="a/b" />);
  fireEvent.click(await screen.findByText(/sourceRevisions.title/));
  fireEvent.click(await screen.findByText("sourceRevisions.loadOlder"));
  await waitFor(() => expect(mockFetchJSON.mock.calls.some(([url]) => String(url).includes("before=cursor%2Fone"))).toBe(true));
  fireEvent.change(screen.getByLabelText("sourceRevisions.version"), { target: { value: "r2" } });
  await waitFor(() => expect((screen.getByLabelText("sourceRevisions.section 1") as HTMLTextAreaElement).value).toBe("Older"));
  expect(screen.queryByText("sourceRevisions.loadOlder")).not.toBeInTheDocument();
});

test("initial read failure exposes an error and retry", async () => {
  let reads = 0;
  mockFetchJSON.mockImplementation(async (url: string) => {
    if (url.includes("/api/corpus/source?")) {
      if (++reads === 1) throw new Error("offline");
      return view("r1", ["Recovered"]);
    }
    if (url.includes("/api/corpus/history?")) return { items: [], next_before: null };
    throw new Error(url);
  });
  render(<SourceRevisionPanel documentId="a/b" showDerivatives />);
  expect(await screen.findByText("sourceRevisions.unavailable")).toBeInTheDocument();
  expect(screen.getByText("sourceDerivatives.title")).toBeInTheDocument();
  fireEvent.click(screen.getByText(/sourceRevisions.title/));
  expect(await screen.findByRole("alert")).toHaveTextContent("offline");
  fireEvent.click(screen.getByText("sourceRevisions.retry"));
  expect((await screen.findByLabelText("sourceRevisions.section 1") as HTMLTextAreaElement).value).toBe("Recovered");
});
