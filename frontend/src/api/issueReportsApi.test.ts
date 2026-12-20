import { afterEach, expect, it, vi } from "vitest";
import { addReportImage, reportIssue } from "./issueReportsApi";

afterEach(() => {
  vi.unstubAllGlobals();
});

it("files a problem report with the server, which opens the issue on the DMW project (W-08)", async () => {
  const fetchMock = vi.fn().mockResolvedValue(
    new Response(JSON.stringify({ issue_id: "fictional-issue" }), {
      status: 201,
      headers: { "Content-Type": "application/json" },
    }),
  );
  vi.stubGlobal("fetch", fetchMock);
  expect(await reportIssue({ title: "Start stays grey", body: "Reference fictional-request-1." })).toBe(
    "fictional-issue",
  );
  const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
  expect(url).toMatch(/\/api\/problem-reports$/);
  expect(init.method).toBe("POST");
  expect(JSON.parse(init.body as string)).toEqual({
    title: "Start stays grey",
    body: "Reference fictional-request-1.",
  });
});

it("adds a picture as its own bytes, with their type, to the report it was taken for (F13)", async () => {
  const fetchMock = vi.fn().mockResolvedValue(
    new Response(JSON.stringify({ image_id: "fictional-image" }), {
      status: 201,
      headers: { "Content-Type": "application/json" },
    }),
  );
  vi.stubGlobal("fetch", fetchMock);
  const picture = new Blob(["fictional bytes"], { type: "image/webp" });
  await addReportImage("fictional-issue", picture);
  const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
  expect(url).toMatch(/\/api\/problem-reports\/fictional-issue\/images$/);
  expect(init.method).toBe("POST");
  expect(init.body).toBe(picture);
  expect(new Headers(init.headers).get("Content-Type")).toBe("image/webp");
});
