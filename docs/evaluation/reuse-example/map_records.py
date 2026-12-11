"""Map Harbour Lab's pipeline records to the DMW process ontology's core terms and PROV-O.

Harbour Lab is a fictional team that runs its own LLM pipeline. It keeps plain records: a
registry of prompt, tool and pipeline versions, a run log, and its pull requests and accepted
results (`records/`). This script turns them into RDF with rdflib alone; it uses no DMW code.

    python map_records.py records --output harbour.ttl

`--platform-defaults` adds the four platform-module values the published process shapes
require (see README.md, finding R1). Without it the graph uses only core terms, PROV-O, P-Plan,
DCMI Terms and schema.org, plus the four DMW terms IRIs for approvals and acceptance (R2).
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path
from typing import Any, Final

from rdflib import RDF, Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, PROV, XSD

DMWP = Namespace("https://w3id.org/hisqu/dmw/process#")
DMWT = Namespace("https://w3id.org/hisqu/dmw/terms#")
PPLAN = Namespace("http://purl.org/net/p-plan#")
SCHEMA = Namespace("https://schema.org/")
LAB = Namespace("https://harbour-lab.example.org/")

Records = dict[str, Any]


def read_records(folder: Path) -> Records:
    """The three record files as the team keeps them."""
    runs = (folder / "runs.jsonl").read_text(encoding="utf-8").splitlines()
    return {
        "registry": json.loads((folder / "registry.json").read_text(encoding="utf-8")),
        "runs": [json.loads(line) for line in runs if line.strip()],
        "decisions": json.loads((folder / "decisions.json").read_text(encoding="utf-8")),
    }


def digest(content: object) -> str:
    text = content if isinstance(content, str) else json.dumps(content, sort_keys=True)
    return "sha256:" + hashlib.sha256(text.encode()).hexdigest()


def item(kind: str, name: str) -> URIRef:
    return LAB[f"{kind}/{name}"]


def version(kind: str, reference: str) -> URIRef:
    """`extract-arrivals@v2` of kind `prompts` -> .../prompts/extract-arrivals/v2."""
    name, number = reference.split("@")
    return LAB[f"{kind}/{name}/{number}"]


def person(name: str) -> URIRef:
    return LAB[f"people/{name}"]


def file(path: str) -> URIRef:
    return LAB[f"files/{path}"]


def step_definition(pipeline: str, step: dict[str, str]) -> tuple[URIRef, URIRef, dict[str, str]]:
    """A pipeline step's configuration is what a step definition is: the same configuration in
    two pipeline versions is one definition version, named by its digest."""
    config = {key: value for key, value in step.items() if key in {"uses", "prompt", "tool"}}
    definition = item("pipelines", f"{pipeline}/steps/{step['id']}")
    return definition, URIRef(f"{definition}/{digest(config)[7:19]}"), config


def map_records(records: Records, *, platform_defaults: bool = False) -> Graph:
    graph = Graph()
    for prefix, namespace in {
        "dmwp": DMWP, "dmwt": DMWT, "p-plan": PPLAN, "prov": PROV, "schema": SCHEMA,
        "dcterms": DCTERMS, "lab": LAB,
    }.items():  # fmt: skip
        graph.bind(prefix, namespace)
    add = graph.add
    registry = records["registry"]
    project = LAB["project"]
    add((project, RDF.type, DMWP.Project))
    add((project, SCHEMA.name, Literal(registry["team"])))
    for name in registry["maintainers"]:
        add((person(name), RDF.type, PROV.Person))

    def describe(kind: str, record: dict[str, Any], node: URIRef, cls: URIRef) -> None:
        """An item version, its item, and the item's module, curators and lifecycle."""
        whole = item(kind, record["name"])
        add((whole, RDF.type, DMWP.Item))
        add((whole, DMWP.inModule, project))
        add((whole, DMWP.lifecycle, DMWP.Active))  # every record is in stage "production"
        for name in registry["maintainers"]:
            add((whole, DMWP.hasCurator, person(name)))
        add((node, RDF.type, cls))
        add((node, RDF.type, whole))
        add((node, DMWP.versionOf, whole))
        add((node, SCHEMA.name, Literal(record["name"])))
        add((node, SCHEMA.description, Literal(record["description"])))
        add((node, SCHEMA.version, Literal(record["version"])))
        add((node, DMWP.contentDigest, Literal(digest(record.get("text", record)))))

    for prompt in registry["prompts"]:
        reference = f"{prompt['name']}@{prompt['version']}"
        describe("prompts", prompt, version("prompts", reference), DMWP.Prompt)
    for tool in registry["tools"]:
        node = version("tools", f"{tool['name']}@{tool['version']}")
        describe("tools", tool, node, DMWP.Tool)
        add((node, SCHEMA.runtimePlatform, Literal(tool["language"])))
        if platform_defaults:
            add((node, DMWP.hasModelUse, DMWP.NoneModelUse))
    for pipeline in registry["pipelines"]:
        plan = version("pipelines", f"{pipeline['name']}@{pipeline['version']}")
        describe("pipelines", pipeline, plan, DMWP.Workflow)
        for step in pipeline["steps"]:
            placement = URIRef(f"{plan}/steps/{step['id']}")
            add((placement, RDF.type, DMWP.WorkflowStep))
            add((placement, PPLAN.isStepOfPlan, plan))
            add((placement, DMWP.key, Literal(step["id"])))
            if "after" in step:
                add((placement, PPLAN.isPrecededBy, URIRef(f"{plan}/steps/{step['after']}")))
            if platform_defaults:
                add((placement, DMWP.stepRole, DMWP.MainStep))
                add((placement, DMWP.startMode, DMWP.AutomaticStart))
            definition = _definition(graph, records, pipeline, step)
            add((placement, DMWP.usesDefinition, definition))
            if platform_defaults and step["uses"] == "llm":
                add((definition, DMWP.sessionMode, DMWP.IsolatedSession))
    for run in records["runs"]:
        _run(graph, run)
    _decisions(graph, records)
    return graph


def _definition(
    graph: Graph, records: Records, pipeline: dict[str, Any], step: dict[str, str]
) -> URIRef:
    definition, node, config = step_definition(pipeline["name"], step)
    add = graph.add
    llm = config["uses"] == "llm"
    add((definition, RDF.type, DMWP.Item))
    add((definition, DMWP.inModule, LAB["project"]))
    add((definition, DMWP.lifecycle, DMWP.Active))
    for name in records["registry"]["maintainers"]:
        add((definition, DMWP.hasCurator, person(name)))
    add((node, RDF.type, DMWP.AgentStepDefinition if llm else DMWP.ToolStepDefinition))
    add((node, RDF.type, definition))
    add((node, DMWP.versionOf, definition))
    add((node, SCHEMA.name, Literal(f"Step {step['id']} of {pipeline['name']}")))
    used = config.get("prompt") or config.get("tool")
    add((node, SCHEMA.description, Literal(f"Runs {used}{' with an LLM' if llm else ''}.")))
    add((node, DMWP.contentDigest, Literal(digest(config))))
    add((node, DMWP.involvesLlm, Literal(llm)))
    if llm:
        add((node, DMWP.usesPrompt, version("prompts", config["prompt"])))
        add((node, DMWP.proposes, DMWP.ExtractedStatements))
    else:
        add((node, DMWP.usesTool, version("tools", config["tool"])))
    return node


def _when(text: str) -> Literal:
    return Literal(text, datatype=XSD.dateTime)


def _associate(graph: Graph, activity: URIRef, agent: URIRef, **extra: URIRef) -> None:
    association = URIRef(f"{activity}/association")
    graph.add((activity, PROV.wasAssociatedWith, agent))
    graph.add((activity, PROV.qualifiedAssociation, association))
    graph.add((association, RDF.type, PROV.Association))
    graph.add((association, PROV.agent, agent))
    for key, value in extra.items():
        graph.add((association, PROV[key], value))


def _run(graph: Graph, run: dict[str, Any]) -> None:
    add = graph.add
    activity = LAB[f"runs/{run['run']}"]
    plan = version("pipelines", run["pipeline"])
    add((activity, RDF.type, PROV.Activity))
    add((activity, PROV.startedAtTime, _when(run["started"])))
    add((activity, PROV.endedAtTime, _when(run["ended"])))
    add((activity, PROV.used, file(run["input"])))
    _associate(graph, activity, person(run["operator"]), hadPlan=plan)
    name = run["pipeline"].split("@")[0]
    for step in run["steps"]:
        step_run = URIRef(f"{activity}/steps/{step['id']}")
        recorded = {"uses": "llm" if "prompt" in step else "tool", **step}
        add((step_run, RDF.type, PPLAN.Activity))
        add((step_run, DCTERMS.isPartOf, activity))
        add((step_run, PPLAN.correspondsToStep, URIRef(f"{plan}/steps/{step['id']}")))
        add((step_run, DMWP.ranDefinition, step_definition(name, recorded)[1]))
        if "prompt" in step:
            add((step_run, PROV.used, version("prompts", step["prompt"])))
            llm = LAB[f"llms/{step['llm']}"]
            add((llm, RDF.type, PROV.SoftwareAgent))
            add((step_run, PROV.wasAssociatedWith, llm))
        if "tool" in step:
            add((step_run, PROV.used, version("tools", step["tool"])))
        if "input" in step:
            add((step_run, PROV.used, file(step["input"])))
            add((file(step["output"]), PROV.wasDerivedFrom, file(step["input"])))
        add((file(step["output"]), RDF.type, PROV.Entity))
        add((file(step["output"]), PROV.wasGeneratedBy, step_run))
    final = file(run["steps"][-1]["output"])
    add((final, RDF.type, DMWP.ExtractedStatements))


def _decisions(graph: Graph, records: Records) -> None:
    add = graph.add
    registry, decisions = records["registry"], records["decisions"]
    kinds = {
        f"{record['name']}@{record['version']}": kind
        for kind in ("prompts", "tools", "pipelines")
        for record in registry[kind]
    }
    for pull in decisions["pull_requests"]:
        change_set = LAB[f"pulls/{pull['number']}"]
        head, merged = LAB[f"commits/{pull['head_commit']}"], LAB[f"commits/{pull['merge_commit']}"]
        add((change_set, RDF.type, DMWP.ChangeSet))
        add((change_set, DCTERMS.isPartOf, LAB["project"]))
        add((change_set, DCTERMS.title, Literal(pull["title"])))
        for content in (head, merged):
            add((content, RDF.type, DMWP.ContentVersion))
        for changed in pull["changes"]:
            add((version(kinds[changed], changed), DMWP.touchedIn, head))
        approval, merge = URIRef(f"{change_set}/approval"), URIRef(f"{change_set}/merge")
        add((approval, RDF.type, PROV.Activity))
        add((approval, DCTERMS.type, DMWT.Approval))
        add((approval, PROV.used, head))
        add((approval, PROV.endedAtTime, _when(pull["approved_at"])))
        _associate(graph, approval, person(pull["approved_by"]), hadRole=DMWT.CuratorRole)
        add((merge, RDF.type, PROV.Activity))
        add((merge, DCTERMS.type, DMWT.Merge))
        add((merge, PROV.used, change_set))
        add((merge, PROV.used, head))
        add((merge, PROV.generated, merged))
        add((merge, PROV.wasInformedBy, approval))
        add((merge, PROV.endedAtTime, _when(pull["merged_at"])))
        _associate(graph, merge, person(pull["merged_by"]), hadRole=DMWT.CuratorRole)
    for number, accepted in enumerate(decisions["accepted_results"], 1):
        acceptance = LAB[f"acceptances/{number}"]
        add((acceptance, RDF.type, PROV.Activity))
        add((acceptance, DCTERMS.type, DMWT.Acceptance))
        add((acceptance, PROV.used, file(accepted["result"])))
        add((acceptance, PROV.endedAtTime, _when(accepted["accepted_at"])))
        _associate(graph, acceptance, person(accepted["accepted_by"]), hadRole=DMWT.CuratorRole)


UNREGISTERED_PROMPT: Final = LAB["prompts/extract-arrivals/v3"]


def broken_copy(records: Records, *, platform_defaults: bool = False) -> Graph:
    """The deliberately broken copy: run-0008's log says its extract step sent prompt v1,
    which pipeline version 4 does not pin; and a prompt version is stated without its item."""
    changed = copy.deepcopy(records)
    run = next(run for run in changed["runs"] if run["run"] == "run-0008")
    run["steps"][0]["prompt"] = "extract-arrivals@v1"
    graph = map_records(changed, platform_defaults=platform_defaults)
    graph.add((UNREGISTERED_PROMPT, RDF.type, DMWP.Prompt))
    graph.add((UNREGISTERED_PROMPT, SCHEMA.name, Literal("extract-arrivals")))
    return graph


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("records", type=Path, help="the folder with the three record files")
    parser.add_argument("--platform-defaults", action="store_true")
    parser.add_argument("--broken", action="store_true", help="write the broken copy instead")
    parser.add_argument("--output", type=Path, required=True, help="the Turtle file to write")
    arguments = parser.parse_args()
    mapping = broken_copy if arguments.broken else map_records
    graph = mapping(read_records(arguments.records), platform_defaults=arguments.platform_defaults)
    graph.serialize(destination=arguments.output, format="turtle", encoding="utf-8")


if __name__ == "__main__":
    main()
