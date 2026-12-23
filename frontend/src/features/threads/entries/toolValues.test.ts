import { describe, expect, it } from "vitest";
import { appPaths } from "../../../shared/routing/appPaths";
import i18n from "../../../i18n";
import { parseDocumentAddress } from "../../../shared/references/contentReferences";
import {
  formatDuration,
  PREVIEW_ITEMS,
  RANKED_PREVIEW_ITEMS,
  runDurationMilliseconds,
  valuePreview,
} from "./toolValues";

describe("valuePreview", () => {
  it("summarizes a frozen source version with its reference, short commit and selected size", async () => {
    await i18n.changeLanguage("en");
    const commit = "0123456789abcdef0123456789abcdef01234567";
    const value = {
      format: "dmw-source-version/1",
      source: `source-1@${commit}`,
      commit,
      tree: "tree-1",
      commit_object: "",
      paths: ["rg_json/rg1.json"],
      entry_count: 10,
      selected_count: 2,
      selected_bytes: 1234,
      listing_digest: "digest-1",
    };
    expect(valuePreview("source_version", value)).toEqual({
      kind: "text",
      text: `source-1@${commit} · 0123456 · 2 files, 1234 bytes`,
    });
    expect(valuePreview("source_version", { source: value.source })).toEqual({ kind: "none" });
  });

  it("lists the first text units with their references and counts the rest", () => {
    const units = Array.from({ length: PREVIEW_ITEMS + 2 }, (_, index) => ({
      unit: `doc@v#s${String(index)}`,
      text: `Fictional text ${String(index)}`,
      source_map: [],
    }));
    const preview = valuePreview("text_units", units);
    expect(preview).toMatchObject({ kind: "units", more: 2 });
    expect(preview.kind === "units" ? preview.units[0] : null).toEqual({
      reference: "doc@v#s0",
      text: "Fictional text 0",
    });
  });

  it("lists a ranking best first with scores, labels, snippets and links to the sources", () => {
    const document = "0192f0d2-7b1e-7c4d-9b1a-3f5e6d7c8b9a@0123456789abcdef0123456789abcdef01234567";
    const address = parseDocumentAddress(document);
    if (address === null) throw new Error("The fictional reference is no document address.");
    const preview = valuePreview("item_refs", [
      {
        ref: `${document}#subentry.2`,
        score: 0.91,
        label: "Entry 12, sub-entry 2",
        snippet: "Gerold Erdacht, a fictional cleric",
      },
      { ref: document, score: 0.8 },
      { ref: "0192f0d2-7b1e-7c4d-9b1a-3f5e6d7c8b9b@v2", score: 0.7, refers_to: "item" },
      { ref: "https://example.org/fictional#Benefice", score: 0.6 },
      { ref: "no score" },
    ]);
    expect(preview.kind === "ranked" ? preview.results : null).toEqual([
      {
        reference: `${document}#subentry.2`,
        score: 0.91,
        label: "Entry 12, sub-entry 2",
        snippet: "Gerold Erdacht, a fictional cleric",
        href: appPaths.sourceDocument(address, "subentry.2"),
      },
      { reference: document, score: 0.8, label: null, snippet: null, href: appPaths.sourceDocument(address) },
      {
        reference: "0192f0d2-7b1e-7c4d-9b1a-3f5e6d7c8b9b@v2",
        score: 0.7,
        label: null,
        snippet: null,
        href: appPaths.item("0192f0d2-7b1e-7c4d-9b1a-3f5e6d7c8b9b@v2"),
      },
      { reference: "https://example.org/fictional#Benefice", score: 0.6, label: null, snippet: null, href: null },
    ]);
    const many = Array.from({ length: RANKED_PREVIEW_ITEMS + 3 }, (_, index) => ({
      ref: `doc${String(index)}@v1`,
      score: 1 - index / 100,
    }));
    expect(valuePreview("item_refs", many)).toMatchObject({ kind: "ranked", more: 3 });
  });

  it("reads a check report as the review's check run, with the change set to open", () => {
    const report = {
      status: "fail",
      change_set_id: "change-set-1",
      check_run_id: "check-run-1",
      results: [
        {
          check_id: "shapes-1",
          kind: "shapes",
          status: "fail",
          summary: "1 violation",
          findings: [
            { message: "A fictional benefice names no diocese.", severity: "violation", focus: null, rule: null },
          ],
          finding_count: 1,
        },
      ],
    };
    const preview = valuePreview("check_report", report);
    expect(preview).toMatchObject({ kind: "checks", run: { status: "fail" } });
    expect(preview.kind === "checks" ? preview.run.results[0]?.findings : null).toEqual([
      { message: "A fictional benefice names no diocese.", severity: "violation", focus: null },
    ]);
    // Spec: #236 review round 1 (S1, S3): a merged version's checks name no check run (check_tool.py's
    // version_check_report_value), and a tool's report may list findings without a severity; both read as checks.
    // reads a check report without a check run, keeping a finding that states no severity.
    {
      const report = {
        status: "pass",
        version: "fictional-model@1",
        results: [
          {
            check_id: "shapes-1",
            kind: "shapes",
            status: "pass",
            summary: "Conforms.",
            findings: [{ message: "A fictional note." }],
            finding_count: 1,
          },
        ],
        process_results: [],
      };
      const preview = valuePreview("check_report", report);
      expect(preview.kind === "checks" ? preview.run.results[0]?.findings : null).toEqual([
        { message: "A fictional note.", severity: null },
      ]);
    }
  });

  // Spec: a Run's check of its extraction gives each question its answer (K-9, 30 Nov); a report stored before has
  // none, and still reads.
  it("reads a question's answer, and a report stored before answers as having none", () => {
    const question = {
      check_id: "cq@v1",
      kind: "competency_question",
      status: "not_checked",
      summary: "This data gives 2 answers.",
      findings: [],
      finding_count: 0,
    };
    const answers = (report: object) => {
      const preview = valuePreview("check_report", report);
      return preview.kind === "checks" ? preview.run.results.map((result) => result.answer) : null;
    };

    expect(answers({ status: "pass", results: [{ ...question, answer: "answered" }] })).toEqual(["answered"]);
    expect(answers({ status: "pass", results: [question] })).toEqual([null]);
  });

  it("shows text as it is and leaves other kinds to their JSON", () => {
    expect(valuePreview("text", "Fictional")).toEqual({ kind: "text", text: "Fictional" });
    expect(valuePreview("check_report", { status: "pass" })).toEqual({ kind: "none" });
    expect(valuePreview("text_units", "not a list")).toEqual({ kind: "none" });
  });
});

describe("run duration", () => {
  it("is the time between start and finish, or null when unknown", () => {
    expect(runDurationMilliseconds("2026-10-20T09:00:00.080Z", "2026-10-20T09:00:01.200Z")).toBe(1120);
    expect(runDurationMilliseconds(null, "2026-10-20T09:00:01.200Z")).toBeNull();
    expect(runDurationMilliseconds("2026-10-20T09:00:02Z", "2026-10-20T09:00:01Z")).toBeNull();
  });

  it("reads in milliseconds, seconds or minutes", () => {
    expect(formatDuration(850, "en")).toBe("850 ms");
    expect(formatDuration(1120, "en")).toBe("1.1 sec");
    expect(formatDuration(125_000, "en")).toBe("2 min 5 sec");
  });
});
