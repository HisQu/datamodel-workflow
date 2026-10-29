import { afterEach, expect, it, vi } from "vitest";
import { reportIssue } from "./issueReportsApi";

afterEach(() => { vi.unstubAllGlobals(); });

it("files a problem report with the server, which opens the issue on the DMW project (W-08)", async () => {
  const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({ issue_id: "fictional-issue" }), { status: 201, headers: { "Content-Type": "application/json" } }));
  vi.stubGlobal("fetch", fetchMock);
  await reportIssue({ title: "Start stays grey", body: "Reference fictional-request-1." });
  const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
  expect(url).toMatch(/\/api\/problem-reports$/);
  expect(init.method).toBe("POST");
  expect(JSON.parse(init.body as string)).toEqual({ title: "Start stays grey", body: "Reference fictional-request-1." });
});
