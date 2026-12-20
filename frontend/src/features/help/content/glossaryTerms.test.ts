import fs from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { processVocabulary, type ProcessTerm } from "../../../api/generated/processVocabulary";
import { SUPPORTED_LANGUAGES } from "../../../i18n";
import { helpContent } from "./helpContent";

/**
 * Each glossary entry's term in the DMW process ontology (W-05, DR-B-11; V23): the glossary
 * keeps its friendlier prose, and the ontology owns the meaning. A term the file no longer
 * declares fails to compile (`ProcessTerm`); a deprecated one fails below. An entry that names
 * no process term says why.
 */
const GLOSSARY_TERMS: Readonly<Record<string, ProcessTerm | { readonly none: string }>> = {
  agent: { none: "the agent works outside the project's content; its steps are AgentStepDefinition" },
  annotation: "Annotation",
  artifact: "CuratedFile",
  batch: { none: "a way to start many Threads, not content" },
  "change-set": "ChangeSet",
  checks: "CheckReport",
  "competency-question": "CompetencyQuestion",
  conflict: { none: "a finding of the checks, not a term of its own" },
  connector: { none: "a program on a person's PC, not content" },
  "content-version": "ContentVersion",
  corpus: "Corpus",
  curator: "hasCurator",
  "data-model": "OntologyModule",
  document: "Document",
  export: { none: "an action on a release" },
  fork: { none: "an action on a Thread" },
  host: { none: "who runs a Thread's agent, not content" },
  item: "Item",
  "label-list": "LabelList",
  memory: "Memory",
  project: "Project",
  provenance: { none: "recorded in PROV-O's terms, not DMW's own" },
  release: "Release",
  review: { none: "a decision on a change set (ChangeSet)" },
  segment: "Segment",
  shape: "ShapesGraph",
  skill: "Skill",
  step: "StepDefinition",
  "step-agent": "AgentStepDefinition",
  "step-human": "HumanStepDefinition",
  "step-talk": "TalkStepDefinition",
  "step-tool": "ToolStepDefinition",
  thread: { none: "a Thread is work in progress, not process content" },
  tool: "Tool",
  version: "ItemVersion",
  workflow: "Workflow",
};

const REPOSITORY = path.resolve(import.meta.dirname, "..", "..", "..", "..", "..");
const ONTOLOGY = path.join(REPOSITORY, "server", "src", "dmw", "content", "process", "graph", "dmw-process.ttl");
/** The project glossary, whose rows name their term as `dmwp:X`. */
const DOCS_GLOSSARY = path.join(REPOSITORY, "docs", "glossary.md");

/** The local names the ontology marks `owl:deprecated true` (VR-9). */
function deprecatedTerms(): ReadonlySet<string> {
  const turtle = fs.readFileSync(ONTOLOGY, "utf8");
  const blocks = turtle.split(/\n(?=dmwp:)/);
  return new Set(
    blocks
      .filter((block) => /^\s+owl:deprecated\s+true\s*[;.,]/m.test(block))
      .flatMap((block) => /^dmwp:(\w+)/.exec(block)?.[1] ?? []),
  );
}

describe("the glossary is tied to the ontology (DR-B-11)", () => {
  it("names a process term, or why it has none, for every entry in every language", () => {
    for (const language of SUPPORTED_LANGUAGES) {
      const entries =
        helpContent(language)
          .get("glossary")
          ?.sections.map((section) => section.id) ?? [];
      expect(entries.length, language).toBeGreaterThan(0);
      expect([...entries].sort(), language).toEqual(Object.keys(GLOSSARY_TERMS).sort());
    }
  });

  it("names no deprecated term", () => {
    const deprecated = deprecatedTerms();
    const named = Object.values(GLOSSARY_TERMS).filter((term): term is ProcessTerm => typeof term === "string");
    expect(named.filter((term) => deprecated.has(term))).toEqual([]);
  });

  it("names, in the project glossary too, only terms the ontology declares and hasn't deprecated", () => {
    const named = [...fs.readFileSync(DOCS_GLOSSARY, "utf8").matchAll(/`dmwp:(\w+)`/g)].map((match) => match[1] ?? "");
    const declared = new Set<string>(processVocabulary.terms);
    const deprecated = deprecatedTerms();
    expect(named.length).toBeGreaterThan(0);
    expect(named.filter((term) => !declared.has(term) || deprecated.has(term))).toEqual([]);
  });
});
