import { afterEach, expect, it, vi } from "vitest";
import { UiErrorException } from "../../errors/uiError";
import { previewFork, readForkPoint } from "./forkReads";

afterEach(() => {
  vi.unstubAllGlobals();
});

it("reads the bindings and Workflow at the chosen entry, not the Thread's latest", async () => {
  // Spec: RF-04, a fork dialog opened at an earlier entry defaults to what a fork there inherits.
  const bindings = {
    content_version: "0192f0e2-cccc-7000-8000-000000000001@c0ffee1",
    corpus_version: "0192f0e2-dddd-7000-8000-000000000001@d0c0001",
    subject: "0192f0e2-eeee-7000-8000-000000000001@e0e0001",
  };
  const fetch = vi
    .fn<typeof globalThis.fetch>()
    .mockResolvedValueOnce(
      Response.json({ at_entry: 4, bindings, workflow: "0192f0e2-aaaa-7000-8000-000000000001@0001" }),
    );
  vi.stubGlobal("fetch", fetch);

  const point = await readForkPoint("0192f0e2-ffff-7000-8000-000000000001", 4);

  expect(fetch.mock.calls[0]?.[0]).toBe("/api/threads/0192f0e2-ffff-7000-8000-000000000001/fork-point?at_entry=4");
  expect(point).toMatchObject({
    atEntry: 4,
    bindings: { corpus_version: bindings.corpus_version, subject: bindings.subject },
    workflow: "0192f0e2-aaaa-7000-8000-000000000001@0001",
  });
});

it("previews a fork with the same request the fork sends, and reads what it keeps", async () => {
  // Spec: D37, the dialog's preview and the fork take one request.
  const fetch = vi.fn<typeof globalThis.fetch>().mockResolvedValueOnce(
    Response.json({
      at_entry: 4,
      workflow: null,
      bindings: {
        content_version: "0192f0e2-cccc-7000-8000-000000000001@c0ffee1",
        corpus_version: null,
        subject: null,
      },
      continue_with_step: "confirm",
      steps: [
        { step_key: "describe", step: "describe-step@v1", state: "done", kept: true },
        { step_key: "confirm", step: "confirm-step@v2", state: "due", kept: false },
      ],
      kept_input_changes: [
        {
          step_key: "describe",
          input: "labels",
          read: "0192f0e2-aaaa-7000-8000-000000000001@1111111",
          now: "0192f0e2-aaaa-7000-8000-000000000001@2222222",
        },
      ],
      decision: {
        action: "make_release",
        target: null,
        allowed: false,
        refusal: "missing_permission",
        concern: "viewer",
        remedy: { needs: "release", holders: ["Administrators"], deciders: [], can_request: false },
      },
      permission_source: "process_schema",
    }),
  );
  vi.stubGlobal("fetch", fetch);

  const preview = await previewFork("0192f0e2-ffff-7000-8000-000000000001", "fictional-project", {
    atEntry: 4,
    corpusVersion: "0192f0e2-dddd-7000-8000-000000000001@d0c0002",
  });

  const [url, options] = fetch.mock.calls[0] ?? [];
  expect(url).toBe("/api/threads/0192f0e2-ffff-7000-8000-000000000001/fork-preview");
  expect(options?.method).toBe("POST");
  expect(typeof options?.body === "string" ? (JSON.parse(options.body) as unknown) : null).toEqual({
    at_entry: 4,
    corpus_version: "0192f0e2-dddd-7000-8000-000000000001@d0c0002",
  });
  expect(preview.continueWithStep).toBe("confirm");
  expect(preview.steps.map((step) => step.kept)).toEqual([true, false]);
  expect(preview.notes).toEqual([
    {
      stepKey: "describe",
      input: "labels",
      read: "0192f0e2-aaaa-7000-8000-000000000001@1111111",
      now: "0192f0e2-aaaa-7000-8000-000000000001@2222222",
    },
  ]);
  // Sol's round on 2912df2bd, P2 1: and whether this fork may start, by its own plan, asked in the Run's project.
  expect(preview.decision).toMatchObject({
    refusal: "missing_permission",
    remedy: { needs: "release" },
    projectId: "fictional-project",
  });
  // The walk on d0763d1ea, fault 3, and Sol's round on 07cdaf562, P2 2: whose need the refusal is, as the server's fork
  // rule says, which the preparation then says.
  expect(preview.permissionSource).toBe("process_schema");
});

it("refuses a step state the API doesn't know instead of previewing it as later (C2-08)", async () => {
  // Spec: audit C2-08: a preview step's state is one of StepProgressState; anything else breaks the contract and
  // shows as a load error, never as a step that runs later.
  const answer = {
    at_entry: 4,
    workflow: null,
    continue_with_step: "confirm",
    steps: [{ step_key: "describe", step: "describe-step@v1", state: "future_state", kept: false }],
    kept_input_changes: [],
    decision: { action: "propose_change", refusal: null },
  };
  vi.stubGlobal(
    "fetch",
    vi.fn<typeof globalThis.fetch>().mockImplementation(() => Promise.resolve(Response.json(answer))),
  );

  await expect(
    previewFork("0192f0e2-ffff-7000-8000-000000000001", "fictional-project", { atEntry: 4 }),
  ).rejects.toBeInstanceOf(UiErrorException);
});
