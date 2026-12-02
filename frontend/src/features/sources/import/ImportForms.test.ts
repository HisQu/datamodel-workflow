// @vitest-environment happy-dom
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import * as corporaApi from "../../../api/content/corporaApi";
import * as hostingApi from "../../../api/content/hostingApi";
import * as workflowsApi from "../../../api/content/workflowsApi";
import * as projectsApi from "../../../api/projectsApi";
import * as connectionsApi from "../connections/sourceConnectionsApi";
import { UiErrorException } from "../../../errors/uiError";
import i18n from "../../../i18n";
import CloudImportForm from "./CloudImportForm";
import ImportForms from "./ImportForms";
import LocalImportForm from "./LocalImportForm";

const corpus = { corpusId: "corpus", name: "Fictional plays", latestVersion: { collectionId: "corpus", commit: "v1" }, segmentation: {} };
const fixture = vi.hoisted(() => ({ permissions: new Set<string>(), repository: "public", importRoute: "direct" }));
vi.mock("../../../projects/projectContext", () => ({
  useProjects: () => ({ selectedProjectId: "project" }),
  // Module A's decision as the project overview serves it: refused for a missing permission, with its remedy.
  chosenProjectDecision: (_projects: unknown, action: string) => (fixture.permissions.has(action)
    ? { refusal: null, concern: null, remedy: null, projectId: "project" }
    : { refusal: "missing_permission", concern: "viewer", remedy: { needs: "propose", holders: [{ name: "Contributors", system: "contributors" }], deciders: [], canRequest: false }, projectId: "project" }),
}));
// The field's help link opens help as Personal preferences say; their defaults will do.
vi.mock("../../profile/preferences/userPreferences", async () => {
  const { DEFAULT_USER_PREFERENCES } = await import("../../../api/userPreferencesApi");
  return { useUserPreferences: () => ({ preferences: DEFAULT_USER_PREFERENCES }) };
});
vi.mock("../corpus/corpusSelectionContext", () => ({
  useCorpusSelection: () => ({ corpora: { status: "loaded", value: [corpus] }, selectedCorpus: corpus, selectCorpus: vi.fn(), reloadCorpora: vi.fn() }),
}));
// The listing is fictional; whether a project has content yet is the API's own check.
vi.mock("../../../api/content/workflowsApi", async (importOriginal) => ({
  ...await importOriginal<typeof workflowsApi>(),
  listWorkflows: vi.fn(() => Promise.resolve({ version: "content@v", workflows: [
    { reference: "annotate@pinned", name: "Annotate a document", description: "", stepCount: 2, readsSourceVersion: false, runsInProject: true, startsNewWork: true },
    // Listed first, as an older library converter is; the project's bindings don't name it.
    { reference: "converter-update@pinned", name: "Update the source", description: "", stepCount: 1, readsSourceVersion: true, runsInProject: false, startsNewWork: true },
    { reference: "ingest@pinned", name: "Ingest text documents", description: "", stepCount: 2, readsSourceVersion: true, runsInProject: true, startsNewWork: true, fromBasis: true },
  ] })),
}));
// The server's DMW library, installed unless a test says otherwise (#215).
vi.mock("../../../api/projectsApi", async (importOriginal) => ({
  ...await importOriginal<typeof projectsApi>(),
  readDmwLibraryState: vi.fn(() => Promise.resolve("installed")),
}));
vi.mock("../../workflows/data/processCatalogue", () => ({
  loadProcess: vi.fn((reference: string) => Promise.resolve({
    workflow: { reference, name: reference === "ingest@pinned" ? "Ingest text documents" : "Ingest letters", description: "", exports: {}, steps: [{ kind: "step", key: "convert", role: "main", step: "convert@pinned", start: "automatic", inputBindings: {} }] },
    catalogue: {
      workflows: new Map(), artifacts: new Map(), namedItems: new Map(), itemCounts: null, declaredProducers: new Map(),
      steps: new Map([["convert@pinned", { reference: "convert@pinned", name: "Convert the documents", kind: "tool", tool: "converter@pinned" }]]),
      tools: new Map([["converter@pinned", { reference: "converter@pinned", name: "convert_text_documents", outputs: {}, modelUse: null }]]),
    },
  })),
}));
vi.mock("../connections/sourceConnectionsApi", () => ({
  listSourceConnections: vi.fn(() => Promise.resolve([{
    connection: { connectionId: "connection", sourceId: "source", sourceName: "Fictional plays", sourceRemote: null, corpusId: "corpus", branch: "main", host: "user", policy: "automatic", upstream: "c".repeat(40), upstreamAt: null, imported: null, importedAt: null,
      requests: [{ newCommit: "c".repeat(40), state: "started", thread: "thread-1" }], state: "update_running" },
    thread: { status: "working", connectorOnline: true },
  }])),
  requestSourceUpdate: vi.fn(() => Promise.resolve()),
}));
vi.mock("../../../api/content/hostingApi", () => ({
  readUploadWorkflow: vi.fn(() => Promise.resolve(null)),
  uploadDocuments: vi.fn(() => Promise.resolve({ sourceId: "source", sourceName: "Fictional plays", connectionId: "connection", createdSource: true, commit: "c".repeat(40), importState: null, fileCount: 2 })),
  importFromCloud: vi.fn(() => Promise.resolve({ sourceId: "source", sourceName: "letters", connectionId: "connection" })),
}));
vi.mock("../../../api/externalConnectionsApi", () => ({
  beginConnect: vi.fn(() => Promise.resolve("https://github.example.invalid/login/oauth/authorize")),
  checkRepository: vi.fn(() => Promise.resolve({
    outcome: fixture.repository, provider: "github", providerName: "GitHub",
    connectionId: fixture.repository === "ready" ? "connection-gh" : null, repository: "team/letters",
    installationUrl: fixture.repository === "not_visible" ? "https://github.example.invalid/apps/dmw/installations/new" : null,
  })),
}));
vi.mock("../../../api/content/corporaApi", () => ({
  createCorpus: vi.fn(),
  importJsonLines: vi.fn(() => Promise.resolve({ version: { collectionId: "corpus", commit: "v2" }, createdVersion: true, addedCount: 1, modifiedCount: 0, removedCount: 0, unchangedCount: 0, segmentationChanged: false })),
  // Module B's answer for the person and the corpus's version: direct, or a proposal its curators decide (Q-30).
  readImportRoute: vi.fn(() => Promise.resolve(fixture.importRoute)),
  proposeJsonLines: vi.fn(() => Promise.resolve("proposal-1")),
}));

let host: HTMLDivElement;
let root: Root;

async function render(element: ReturnType<typeof createElement>) {
  await act(async () => { root.render(withWorkspace(createElement(MemoryRouter, null, element))); await Promise.resolve(); });
  await act(async () => { await Promise.resolve(); });
}
function file(path: string, text: string): File {
  const made = new File([text], path.split("/").pop() ?? path);
  Object.defineProperty(made, "webkitRelativePath", { value: path.includes("/") ? path : "" });
  return made;
}
async function pick(files: readonly File[], folder: boolean) {
  const inputs = [...document.body.querySelectorAll<HTMLInputElement>("input[type=file]")];
  const input = inputs.find((candidate) => candidate.hasAttribute("webkitdirectory") === folder);
  if (input === undefined) throw new Error("Missing file input");
  Object.defineProperty(input, "files", { value: files, configurable: true });
  await act(async () => { input.dispatchEvent(new Event("change", { bubbles: true })); await Promise.resolve(); });
}
async function type(label: string, value: string) {
  const field = [...document.body.querySelectorAll("label")].find((element) => element.textContent === label);
  const input = field === undefined ? null : document.getElementById(field.htmlFor);
  if (!(input instanceof HTMLInputElement)) throw new Error(`Missing ${label}`);
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(input, value);
    input.dispatchEvent(new Event("input", { bubbles: true }));
    await Promise.resolve();
  });
}
async function click(label: string) {
  const button = [...document.body.querySelectorAll("button")].find((element) => element.textContent === label);
  if (button === undefined) throw new Error(`Missing ${label}`);
  await act(async () => { button.click(); await Promise.resolve(); });
  await act(async () => { await new Promise((resolve) => setTimeout(resolve, 0)); });
}
function tarNames(archive: Blob): Promise<string[]> {
  return archive.arrayBuffer().then((buffer) => {
    const bytes = new Uint8Array(buffer);
    const names: string[] = [];
    for (let offset = 0; offset + 512 <= bytes.length && bytes[offset] !== 0; ) {
      const size = Number.parseInt(new TextDecoder().decode(bytes.subarray(offset + 124, offset + 135)), 8);
      names.push(new TextDecoder().decode(bytes.subarray(offset, offset + 100)).replace(/\0.*$/s, ""));
      offset += 512 + Math.ceil(size / 512) * 512;
    }
    return names;
  });
}

beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  fixture.permissions = new Set(["propose_change", "manage_curators"]);
  fixture.repository = "public";
  fixture.importRoute = "direct";
  vi.clearAllMocks();
  await i18n.changeLanguage("en");
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
});
afterEach(async () => {
  await act(async () => { root.unmount(); await Promise.resolve(); });
  host.remove();
});

/** The reason beside the Local form's greyed-out button, in a project without content. */
async function reasonWithoutContent(): Promise<string | undefined> {
  vi.mocked(workflowsApi.listWorkflows).mockRejectedValueOnce(new UiErrorException({
    kind: "problem",
    problem: { type: "urn:dmw:error:resource_not_found", title: "Not found", status: 404, detail: "", instance: "", code: "resource_not_found", requestId: "r", details: { resource_kind: "project_content" } },
  }));
  await render(createElement(LocalImportForm, { projectId: "project", corpusId: null, onStarted: vi.fn() }));
  await pick([file("a.txt", "a")], false);
  const button = [...document.body.querySelectorAll("button")].find((element) => element.textContent === "Upload and run the import");
  expect(button?.disabled).toBe(true);
  return document.getElementById(button?.getAttribute("aria-describedby") ?? "")?.textContent ?? undefined;
}

describe("Lokal", () => {
  // Spec: web-app.md WA-9 and WA-12, content.md D-18.
  // Spec: F16: the form names the import Workflow and its tool, and the run is a Thread.
  // Spec: WA-12: Start turns the preparation into the update Thread the server made, never a second one.
  it("uploads a folder's files, without the folder's own name, and turns into the import Workflow's Thread", async () => {
    const onStarted = vi.fn();
    await render(createElement(LocalImportForm, { projectId: "project", corpusId: null, onStarted }));
    expect(document.body.textContent).toContain("Ingest text documents");
    expect(document.body.textContent).toContain("Tool: convert_text_documents");
    expect([...document.body.querySelectorAll("a")].find((link) => link.textContent === "Open the tool")?.getAttribute("href")).toBe("/items/converter@pinned");
    expect(document.body.textContent).toContain("Choose a file or a folder first.");
    await pick([file("Plays/b/c.md", "# c"), file("Plays/a.txt", "a")], true);
    expect(document.body.textContent).toContain("Plays · 2 files");
    expect(document.body.querySelector("textarea")).toBeNull();

    await click("Upload and run the import");

    expect(hostingApi.uploadDocuments).toHaveBeenCalledOnce();
    const [corpusId, archive, workflow] = vi.mocked(hostingApi.uploadDocuments).mock.calls[0] ?? [];
    expect([corpusId, workflow]).toEqual(["corpus", "ingest@pinned"]);
    expect(await tarNames(archive as Blob)).toEqual(["a.txt", "b/c.md"]);
    expect(corporaApi.importJsonLines).not.toHaveBeenCalled();
    expect(onStarted.mock.calls).toEqual([["thread-1"]]);
  });

  // Spec: content.md D-18: the same files again aren't "nothing new" while the corpus lacks them (#224);
  // the form says so in place and links to the Run already there, which it doesn't turn into (#224 walk, 19 Nov).
  it("says in place that the corpus lacks files the source holds already, with a link to their import's Run", async () => {
    vi.mocked(hostingApi.uploadDocuments).mockResolvedValueOnce({ sourceId: "source", sourceName: "Fictional plays", connectionId: "connection", createdSource: false, commit: null, importState: "update_running", fileCount: 1 });
    const onStarted = vi.fn();
    await render(createElement(LocalImportForm, { projectId: "project", corpusId: null, onStarted }));
    await pick([file("a.txt", "a")], false);

    await click("Upload and run the import");

    expect(document.body.textContent).toContain("These files were uploaded before, but they aren’t in “Fictional plays” yet.");
    expect(document.body.textContent).not.toContain("nothing new to import");
    expect([...document.body.querySelectorAll("a")].find((link) => link.textContent === "Open the Run")?.getAttribute("href")).toBe("/threads/thread-1");
    expect(onStarted).not.toHaveBeenCalled();
  });

  // Spec: content.md D-18: "nothing new to import" once the corpus holds the import of these files.
  it("says there is nothing new to import once the corpus holds the files the source holds already", async () => {
    vi.mocked(hostingApi.uploadDocuments).mockResolvedValueOnce({ sourceId: "source", sourceName: "Fictional plays", connectionId: "connection", createdSource: false, commit: null, importState: "up_to_date", fileCount: 1 });
    const onStarted = vi.fn();
    await render(createElement(LocalImportForm, { projectId: "project", corpusId: null, onStarted }));
    await pick([file("a.txt", "a")], false);

    await click("Upload and run the import");

    expect(document.body.textContent).toContain("“Fictional plays” already holds these files; there is nothing new to import.");
    expect(onStarted).not.toHaveBeenCalled();
  });

  // Spec: content.md D-18: a failed import asked again starts a new Run; the preparation waits for it, not the old one.
  it("doesn't hand an upload's import over to the failed Run its request was asked again after", async () => {
    vi.mocked(hostingApi.uploadDocuments).mockResolvedValueOnce({ sourceId: "source", sourceName: "Fictional plays", connectionId: "connection", createdSource: false, commit: null, importState: "update_pending", fileCount: 1 });
    vi.mocked(connectionsApi.listSourceConnections).mockResolvedValueOnce([{
      connection: { connectionId: "connection", sourceId: "source", sourceName: "Fictional plays", sourceRemote: null, corpusId: "corpus", branch: "main", host: "user", policy: "automatic", upstream: "c".repeat(40), upstreamAt: null, imported: null, importedAt: null,
        requests: [{ newCommit: "c".repeat(40), state: "pending", thread: "thread-failed" }], state: "update_pending" },
      thread: null,
    }]);
    const onStarted = vi.fn();
    await render(createElement(LocalImportForm, { projectId: "project", corpusId: null, onStarted }));
    await pick([file("a.txt", "a")], false);

    await click("Upload and run the import");

    expect(document.body.textContent).toContain("Starting the import Run");
    expect(onStarted).not.toHaveBeenCalled();
  });

  // Spec: F16: the form shows the Workflow that runs; a corpus's later uploads run the one its first upload pinned.
  it("shows the Workflow a corpus's uploads run, not a choice the upload would ignore", async () => {
    vi.mocked(hostingApi.readUploadWorkflow).mockResolvedValueOnce("letters@pinned");
    vi.mocked(workflowsApi.listWorkflows).mockRejectedValueOnce(new Error("The Workflow listing is down."));
    await render(createElement(LocalImportForm, { projectId: "project", corpusId: null, onStarted: vi.fn() }));
    await act(async () => { await Promise.resolve(); });

    expect(document.body.textContent).toContain("Ingest letters");
    expect(document.body.textContent).toContain("Uploads into this corpus run the process schema its first upload chose");
    expect(document.body.querySelector("select option[value='ingest@pinned']")).toBeNull();
    await pick([file("a.txt", "a")], false);
    await click("Upload and run the import");
    expect(vi.mocked(hostingApi.uploadDocuments).mock.calls[0]?.[2]).toBe("letters@pinned");
  });

  // Spec: the 27 Oct defect: a project without content has no import Workflow, and the form says so beside the
  // button. The server gives every project the DMW library (ADR-0037 D2); nothing here adds it.
  it("says why it can't import documents into a project without content", async () => {
    expect(await reasonWithoutContent()).toContain("This project has no content yet");
    expect(document.body.textContent).not.toContain("Add the DMW library");
  });

  // Spec: #215: while the server still installs the DMW library, the form says so, not that the
  // project lacks content, and asks for no restart: it goes on by itself.
  it("says the DMW library is still being installed, with nothing to restart", async () => {
    vi.mocked(projectsApi.readDmwLibraryState).mockResolvedValueOnce("loading");

    const reason = await reasonWithoutContent();

    expect(reason).toContain("still installing the DMW library");
    expect(reason).not.toMatch(/restart|next start/);
  });

  // Spec: content.md D-18 (live, 30 Nov): a folder copied from a Git checkout goes up without Git's
  // own folder, which the page counts; what is left decides the route, so a lone JSON Lines file
  // beside `.git` is imported as one.
  it("leaves a checkout's .git folder out, says so, and routes what is left", async () => {
    await render(createElement(LocalImportForm, { projectId: "project", corpusId: null, onStarted: vi.fn() }));
    await pick([file("Plays/a.txt", "a"), file("Plays/.git/HEAD", "ref"), file("Plays/.git/config", "c")], true);
    expect(document.body.textContent).toContain("2 files in the .git folder are not uploaded");

    await click("Upload and run the import");

    const archive = vi.mocked(hostingApi.uploadDocuments).mock.calls[0]?.[1];
    expect(await tarNames(archive as Blob)).toEqual(["a.txt"]);

    await render(createElement(LocalImportForm, { projectId: "project", corpusId: null, onStarted: vi.fn() }));
    const records = file("Data/records.jsonl", "{\"key\": \"a\", \"text\": \"A\"}\n");
    await pick([records, file("Data/.git/HEAD", "ref")], true);
    await click("Import");

    expect(corporaApi.importJsonLines).toHaveBeenCalledWith("corpus", records, "upsert", corpus.latestVersion, null);
  });

  it("uploads nothing from a picked .git folder itself, and says why", async () => {
    await render(createElement(LocalImportForm, { projectId: "project", corpusId: null, onStarted: vi.fn() }));
    await pick([file(".git/HEAD", "ref"), file(".git/config", "c")], true);

    expect(document.body.textContent).toContain("2 files in the .git folder are not uploaded");
    const button = [...document.body.querySelectorAll("button")].find((element) => element.textContent === "Upload and run the import");
    expect(button?.disabled).toBe(true);
  });

  it("imports one JSON Lines file directly into the chosen corpus", async () => {
    await render(createElement(LocalImportForm, { projectId: "project", corpusId: null, onStarted: vi.fn() }));
    const records = file("records.jsonl", "{\"key\": \"a\", \"text\": \"A\"}\n");
    await pick([records], false);

    await click("Import");

    expect(corporaApi.importJsonLines).toHaveBeenCalledWith("corpus", records, "upsert", corpus.latestVersion, null);
    expect(hostingApi.uploadDocuments).not.toHaveBeenCalled();
  });

  // Spec: Q-30 and audit E4: a corpus that holds documents takes someone else's file as a proposal its
  // curators decide; the form says so before the person submits, and never overwrites directly.
  it("proposes a JSON Lines file for review where the person may not overwrite the corpus", async () => {
    fixture.importRoute = "proposal";
    await render(createElement(LocalImportForm, { projectId: "project", corpusId: null, onStarted: vi.fn() }));
    const records = file("records.jsonl", "{\"key\": \"a\", \"text\": \"A\"}\n");
    await pick([records], false);
    expect(document.body.textContent).toContain(i18n.t("sources.import.asProposal"));

    await click("Propose for review");

    expect(corporaApi.proposeJsonLines).toHaveBeenCalledWith("corpus", records, "upsert", "Import records.jsonl", null);
    expect(corporaApi.importJsonLines).not.toHaveBeenCalled();
    expect(document.body.textContent).toContain(i18n.t("sources.import.proposed"));
    expect([...document.body.querySelectorAll("a")].find((link) => link.textContent === "Open the proposal")?.getAttribute("href")).toBe("/import-proposals/proposal-1");
  });

  // Spec: audit E4: a first upload with a Workflow DMW doesn't ship binds a custom import, so it needs
  // Manage people; the form says so, and who can open it, before the person uploads anything.
  it("states up front that a first upload with a Workflow DMW doesn't ship needs Manage people", async () => {
    fixture.permissions = new Set(["propose_change"]);
    await render(createElement(LocalImportForm, { projectId: "project", corpusId: null, onStarted: vi.fn() }));
    expect(document.body.textContent).not.toContain(i18n.t("sources.import.customImport"));
    const select = document.body.querySelector<HTMLSelectElement>("select option[value='converter-update@pinned']")?.parentElement;
    if (!(select instanceof HTMLSelectElement)) throw new Error("Missing the Workflow choice");
    await act(async () => { select.value = "converter-update@pinned"; select.dispatchEvent(new Event("change", { bubbles: true })); await Promise.resolve(); });

    expect(document.body.textContent).toContain(i18n.t("sources.import.customImport"));
    const submit = [...document.body.querySelectorAll("button")].find((button) => button.textContent === "Upload and run the import");
    expect(submit === undefined || submit.disabled || submit.getAttribute("aria-disabled") === "true").toBe(true);
    expect(hostingApi.uploadDocuments).not.toHaveBeenCalled();
  });
});

describe("Cloud", () => {
  // Spec: web-app.md WA-9: one form, one action, the advanced fields at their defaults; then one fetch.
  it("creates the source, mirror and connection in one call, then fetches once", async () => {
    await render(createElement(CloudImportForm, { projectId: "project", corpusId: null, onStarted: vi.fn() }));
    await type("Repository address", "https://example.invalid/team/letters.git");

    await click("Connect and run the import");

    expect(hostingApi.importFromCloud).toHaveBeenCalledWith("project", {
      remote: "https://example.invalid/team/letters.git", corpusId: "corpus", policy: "automatic", branch: "main", intervalSeconds: 86_400, workflow: "ingest@pinned", externalConnectionId: null,
    });
    expect(connectionsApi.requestSourceUpdate).toHaveBeenCalledWith(expect.objectContaining({ sourceId: "source", connectionId: "connection" }));
    expect(document.body.textContent).toContain("“letters” now updates “Fictional plays”.");
  });

  // Spec: F16: "Connect and run the import" runs it, also when later commits wait to be asked for: one update request.
  it("asks for the first import of an On request connection", async () => {
    await render(createElement(CloudImportForm, { projectId: "project", corpusId: null, onStarted: vi.fn() }));
    await type("Repository address", "https://example.invalid/team/letters.git");
    const onRequest = [...document.body.querySelectorAll("input[type=radio]")].find((input) => input.closest("label")?.textContent.includes("On request"));
    if (!(onRequest instanceof HTMLInputElement)) throw new Error("Missing On request");
    await act(async () => { onRequest.click(); await Promise.resolve(); });

    await click("Connect and run the import");

    expect(connectionsApi.requestSourceUpdate).toHaveBeenCalledWith(expect.objectContaining({ sourceId: "source", connectionId: "connection" }));
  });

  // Spec: a proxy that stops waiting (504) or a broken connection is no answer: the fetch may still run, so the form
  // never calls it failed and goes on to the Run once the connection reports one.
  it("waits for a fetch whose answer did not arrive and hands over to its Run", async () => {
    vi.mocked(connectionsApi.requestSourceUpdate).mockRejectedValueOnce(new UiErrorException({ kind: "serverUnreachable" }));
    const onStarted = vi.fn();
    await render(createElement(CloudImportForm, { projectId: "project", corpusId: null, onStarted }));
    await type("Repository address", "https://example.invalid/team/letters.git");

    await click("Connect and run the import");

    expect(document.body.textContent).not.toContain("The first fetch failed");
    expect(document.body.textContent).toContain("can take several minutes");
    expect(onStarted).toHaveBeenCalledWith("thread-1");
  });

  // Spec: a refusal the server gave is shown with its own reason, and no other reason is guessed.
  it("shows the server's own reason when it refuses the first fetch", async () => {
    vi.mocked(connectionsApi.requestSourceUpdate).mockRejectedValueOnce(new UiErrorException({ kind: "problem", problem: {
      type: "urn:dmw:error:permission_denied", title: "Permission denied", status: 403, detail: "The connection of this source no longer grants access.",
      instance: "/api/sources/source/connections/connection/update", code: "permission_denied", requestId: "request", details: { rule: "revoked_during_fetch" } } }));
    await render(createElement(CloudImportForm, { projectId: "project", corpusId: null, onStarted: vi.fn() }));
    await type("Repository address", "https://example.invalid/team/letters.git");

    await click("Connect and run the import");

    expect(document.body.textContent).toContain("The first fetch failed");
    expect(document.body.querySelector("[role=alert]")?.textContent).toContain("The connection of this source no longer grants access.");
    expect(document.body.textContent).not.toContain("Your permissions do not allow this");
    expect(document.body.textContent).not.toContain("can't be fetched yet");
  });
});

describe("Cloud, private repository (ADR-0035)", () => {
  it("imports through the person's connection only once they consent to sharing it", async () => {
    fixture.repository = "ready";
    await render(createElement(CloudImportForm, { projectId: "project", corpusId: null, onStarted: vi.fn() }));
    await type("Repository address", "https://github.com/team/letters.git");

    await click("Connect and run the import");
    expect(hostingApi.importFromCloud).not.toHaveBeenCalled();
    expect(document.body.textContent).toContain("Confirm that you may share the private repository first.");

    const consent = [...document.body.querySelectorAll("input[type=checkbox]")].find((input) => input.closest("label")?.textContent.includes("I may share it with them."));
    if (!(consent instanceof HTMLInputElement)) throw new Error("Missing the consent");
    await act(async () => { consent.click(); await Promise.resolve(); });
    await click("Connect and run the import");

    expect(hostingApi.importFromCloud).toHaveBeenCalledWith("project", expect.objectContaining({ remote: "https://github.com/team/letters.git", externalConnectionId: "connection-gh" }));
  });

  it("says where DMW is allowed to read a repository it cannot see, and asks the server again afterwards", async () => {
    fixture.repository = "not_visible";
    await render(createElement(CloudImportForm, { projectId: "project", corpusId: null, onStarted: vi.fn() }));
    await type("Repository address", "https://github.com/team/letters.git");
    await click("Connect and run the import");
    // Johannes, 19 Nov: "this is not clear to the user!": the step says what is missing, that it
    // may not be possible, and where it is allowed, in plain words.
    expect(document.body.textContent).toContain("First allow DMW to read the repository.");
    // #227: the same words as the refusal every import form gets.
    expect(document.body.textContent).toContain("DMW cannot read team/letters. A private repository needs your GitHub connection");
    const allow = [...document.body.querySelectorAll("a")].find((link) => link.textContent === "Allow access on GitHub");
    expect(allow?.getAttribute("href")).toBe("https://github.example.invalid/apps/dmw/installations/new");

    fixture.repository = "ready";
    await click("Check again");

    expect(document.body.textContent).toContain("I may share it with them.");
  });

  it("offers to connect GitHub, and imports nothing, while the person has no connection", async () => {
    fixture.repository = "connect";
    await render(createElement(CloudImportForm, { projectId: "project", corpusId: null, onStarted: vi.fn() }));
    await type("Repository address", "https://github.com/team/letters.git");

    await click("Connect and run the import");

    expect(hostingApi.importFromCloud).not.toHaveBeenCalled();
    // #227 (Sol r1 2): the same words as the refusal of every import form, beside the Connect action.
    expect(document.body.textContent).toContain("DMW cannot read team/letters. A private repository needs your GitHub connection");
    expect([...document.body.querySelectorAll("button")].some((button) => button.textContent === "Connect GitHub")).toBe(true);
  });
});

describe("the import's input view", () => {
  // Spec: P-B and GS-8: a reader is told what is missing and who has it, from the served decision.
  it("offers Cloud only to those who may connect a source, and tells a reader what importing needs", async () => {
    fixture.permissions = new Set(["propose_change"]);
    await render(createElement(ImportForms, { projectId: "project", corpusId: null, onStarted: vi.fn() }));
    const cloud = [...document.body.querySelectorAll("button")].find((button) => button.textContent === "Cloud");
    expect(cloud?.disabled).toBe(true);

    fixture.permissions = new Set();
    await render(createElement(ImportForms, { key: "reader", projectId: "project", corpusId: null, onStarted: vi.fn() }));
    expect(document.body.textContent).toContain("You need “Propose changes”");
    expect(document.body.textContent).toContain("Contributors have it.");
    expect(document.body.querySelectorAll("input[type=file]")).toHaveLength(0);
  });
});
