import { beforeEach, expect, it, vi } from "vitest";
import { requestJson } from "../../../api/http/httpClient";
import { readThread } from "../../../api/threads/threadsApi";
import { UiErrorException } from "../../../errors/uiError";
import { listSourceConnections } from "./sourceConnectionsApi";

/** The connections page loads when an update's Run is gone (its request is withdrawn at the next sweep). Fictional data only. */

vi.mock("../../../api/http/httpClient", () => ({ requestJson: vi.fn() }));
vi.mock("../../../api/threads/threadsApi", () => ({ readThread: vi.fn() }));
vi.mock("../../../api/access/accessApi", () => ({ listProjectPeople: vi.fn().mockResolvedValue([]) }));

const connection = {
  connection_id: "connection",
  corpus_id: "corpus",
  branch: "main",
  host: "fictional-host",
  policy: "automatic",
  upstream: "B",
  upstream_at: null,
  imported: "A",
  imported_at: null,
  imported_selection: null,
  available: null,
  requests: [{ new_commit: "B", old_commit: "A", state: "started", thread: "removed-run", failure: null }],
  state: "update_running",
  fetch_failure: null,
};

beforeEach(() => {
  vi.mocked(requestJson).mockImplementation(({ path, decodeResponse }) =>
    Promise.resolve(
      decodeResponse(
        path.endsWith("/sources")
          ? [{ repository_id: "source", name: "Fictional source", upstream_remote: null }]
          : [connection],
      ),
    ),
  );
});

it("shows a connection whose current update Run was removed instead of failing the page", async () => {
  vi.mocked(readThread).mockRejectedValue(
    new UiErrorException({
      kind: "problem",
      problem: {
        type: "urn:dmw:error:resource_not_found",
        title: "",
        status: 404,
        detail: "",
        instance: "/",
        code: "resource_not_found",
        requestId: "",
        details: { resource_kind: "thread" },
      },
    }),
  );
  const [view] = await listSourceConnections("project", new AbortController().signal);
  expect(view?.connection.connectionId).toBe("connection");
  expect(view?.thread).toBeNull();
});

it("still reports any other failure to read the Run", async () => {
  vi.mocked(readThread).mockRejectedValue(new UiErrorException({ kind: "serverUnreachable" }));
  await expect(listSourceConnections("project", new AbortController().signal)).rejects.toBeInstanceOf(UiErrorException);
});
