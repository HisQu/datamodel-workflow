import { renderHook, waitFor } from "@testing-library/react";
import { ApiClient } from "../api/client";
import { useAnnotationLabels } from "./useAnnotationLabels";

test("review labels follow the selected branch and guideline version", async () => {
  const paths: string[] = [];
  const api = {
    get: async (path: string) => {
      paths.push(path);
      return { success: true, labels: [path.includes("branch=other") ? "Other" : "Main"] };
    },
  } as ApiClient;
  const { result, rerender } = renderHook(
    ({ branch, version }) => useAnnotationLabels({ api, branch, version }),
    { initialProps: { branch: "main", version: "9.8.7" } }
  );

  await waitFor(() => expect(result.current.labelOptions.map((option) => option.name)).toEqual(["Main"]));
  rerender({ branch: "other", version: "9.8.7" });
  expect(result.current.labelOptions).toEqual([]);
  await waitFor(() => expect(result.current.labelOptions.map((option) => option.name)).toEqual(["Other"]));
  expect(paths).toEqual([
    "/api/github_annotation/labels?branch=main&version=9.8.7",
    "/api/github_annotation/labels?branch=other&version=9.8.7",
  ]);
});

test("unknown guideline version does not fetch labels from a moving branch", async () => {
  const get = jest.fn();
  const api = { get } as unknown as ApiClient;
  const { result } = renderHook(() => useAnnotationLabels({ api, branch: "main", version: "" }));
  await waitFor(() => expect(result.current.error).toMatch(/Guideline version is unavailable/));
  expect(result.current.labelOptions).toEqual([]);
  expect(get).not.toHaveBeenCalled();
});

test("closed reviews defer label loading", () => {
  const get = jest.fn();
  const api = { get } as unknown as ApiClient;
  const { result } = renderHook(() => useAnnotationLabels({
    api, branch: "main", version: "1.17.1", enabled: false,
  }));
  expect(result.current.labelOptions).toEqual([]);
  expect(result.current.error).toBeNull();
  expect(get).not.toHaveBeenCalled();
});

test("reopening the same release checks the server and exposes a moved tag", async () => {
  const get = jest.fn()
    .mockResolvedValueOnce({ success: true, labels: ["Person"] })
    .mockRejectedValueOnce(new Error("HTTP 409: Release tag moved; select its recorded commit."));
  const api = { get } as unknown as ApiClient;
  const { result, rerender } = renderHook(
    ({ enabled }) => useAnnotationLabels({ api, branch: "main", version: "1.17.1", enabled }),
    { initialProps: { enabled: true } }
  );

  await waitFor(() => expect(result.current.labelOptions.map((option) => option.name)).toEqual(["Person"]));
  rerender({ enabled: false });
  expect(result.current.labelOptions).toEqual([]);
  rerender({ enabled: true });
  await waitFor(() => expect(result.current.error).toMatch(/Release tag moved/));
  expect(result.current.labelOptions).toEqual([]);
  expect(get).toHaveBeenCalledTimes(2);
});
