"""Map a Workflow Run RO-Crate (Provenance Run Crate) to the DMW process ontology and PROV-O.

Maps `ro-crate-metadata.json`'s prospective plan (`ComputationalWorkflow`, `HowToStep`,
`SoftwareApplication`, `FormalParameter`, `ParameterConnection`) and run (`OrganizeAction`,
`CreateAction`, `ControlAction`) using rdflib alone and no DMW code.

    python map_rocrate.py deephealth/ro-crate-metadata.json --output deephealth.ttl

States only what the crate records (no invented curators, lifecycle states, runtimes or
descriptions). `--platform-defaults` adds only R1's three required platform properties.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path
from typing import Final
from urllib.parse import quote

from rdflib import RDF, Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, PROV, XSD

DMWP: Final = Namespace("https://w3id.org/hisqu/dmw/process#")
DMWT: Final = Namespace("https://w3id.org/hisqu/dmw/terms#")
PPLAN: Final = Namespace("http://purl.org/net/p-plan#")
SCHEMA: Final = Namespace("https://schema.org/")
WFDESC: Final = Namespace("http://purl.org/wf4ever/wfdesc#")
DEFAULT_BASE: Final = "https://deephealth-crate.example.org/"

Node = dict[str, object]
Crate = dict[str, object]


def read_crate(path: Path) -> Crate:
    """Load `ro-crate-metadata.json` from a file path or a crate directory."""
    metadata = path / "ro-crate-metadata.json" if path.is_dir() else path
    loaded: object = json.loads(metadata.read_text(encoding="utf-8"))
    if not isinstance(loaded, dict):
        message = f"Expected a JSON object in {metadata}"
        raise TypeError(message)
    return loaded


def _types(node: Node) -> set[str]:
    raw = node.get("@type", [])
    if isinstance(raw, str):
        return {raw}
    return {item for item in raw if isinstance(item, str)} if isinstance(raw, list) else set()


def _refs(value: object) -> list[str]:
    items = value if isinstance(value, list) else ([] if value is None else [value])
    return [
        item["@id"] if isinstance(item, dict) else item
        for item in items
        if isinstance(item, str) or (isinstance(item, dict) and isinstance(item.get("@id"), str))
    ]


def _text(node: Node, *keys: str) -> str | None:
    return next((v for k in keys if isinstance(v := node.get(k), str) and v), None)


def _slug(identifier: str) -> str:
    return quote(identifier.lstrip("#"), safe="/.-_")


def _fragment(identifier: str) -> str:
    return identifier.rsplit("#", 1)[-1]


def _version_tag(node: Node) -> str:
    if sha1 := _text(node, "sha1"):
        return sha1[:12]
    if version := _text(node, "version"):
        return _slug(version)
    return hashlib.sha256(repr(sorted(node.items())).encode()).hexdigest()[:12]


class _CrateMapper:
    def __init__(self, base: Namespace, nodes: dict[str, Node], *, platform_defaults: bool) -> None:
        self.base, self.nodes, self.platform_defaults = base, nodes, platform_defaults
        self.graph = Graph()
        self.curators: list[URIRef] = []
        self.export_iris: dict[str, URIRef] = {}
        self.tool_vers: dict[str, URIRef] = {}
        self.stepdef_vers: dict[str, URIRef] = {}
        self.tool_output_keys: dict[str, tuple[str, str]] = {}
        self.step_iris: dict[str, URIRef] = {}
        self.placements_by_tool: dict[str, list[URIRef]] = defaultdict(list)
        self.entities: dict[str, URIRef] = {}

    def _add(self, subject: URIRef, predicate: URIRef, obj: URIRef | Literal) -> None:
        self.graph.add((subject, predicate, obj))

    def _add_times(self, activity: URIRef, node: Node) -> None:
        for key, pred in (("startTime", PROV.startedAtTime), ("endTime", PROV.endedAtTime)):
            if when := _text(node, key):
                self._add(activity, pred, Literal(when, datatype=XSD.dateTime))

    def _agent_iri(self, identifier: str, *, is_person: bool) -> URIRef:
        if identifier.startswith(("http://", "https://")):
            return URIRef(identifier)
        return self.base[f"{'people' if is_person else 'engines'}/{_slug(identifier)}"]

    def _add_version(
        self, kind: str, node_id: str, node: Node, cls: URIRef, *, digest: str | None = None
    ) -> URIRef:
        item = self.base[f"{kind}/{_slug(node_id)}"]
        ver = self.base[f"{kind}/{_slug(node_id)}/{_version_tag(node)}"]
        self._add(item, RDF.type, DMWP.Item)
        self._add(item, DMWP.inModule, self.base["project"])
        for curator in self.curators:
            self._add(item, DMWP.hasCurator, curator)
        self._add(ver, RDF.type, cls)
        self._add(ver, RDF.type, item)
        self._add(ver, DMWP.versionOf, item)
        self._add(ver, SCHEMA.name, Literal(_text(node, "name") or node_id))
        if desc := _text(node, "description"):
            self._add(ver, SCHEMA.description, Literal(desc))
        if resolved := digest or (f"sha1:{sha1}" if (sha1 := _text(node, "sha1")) else None):
            self._add(ver, DMWP.contentDigest, Literal(resolved))
        return ver

    def _map_params(
        self, owner: URIRef, param_ids: list[str], predicate: URIRef, folder: str
    ) -> dict[str, tuple[str, URIRef]]:
        mapped: dict[str, tuple[str, URIRef]] = {}
        for param_id in param_ids:
            if (param := self.nodes.get(param_id)) is None:
                continue
            key = _text(param, "name") or _fragment(param_id)
            iri = URIRef(f"{owner}/{folder}/{_slug(key)}")
            self._add(owner, predicate, iri)
            self._add(iri, RDF.type, DMWP.Parameter)
            self._add(iri, DMWP.key, Literal(key))
            if name := _text(param, "name"):
                self._add(iri, SCHEMA.name, Literal(name))
            if predicate == WFDESC.hasInput and (raw_req := param.get("valueRequired")) is not None:
                req = {"true": True, "false": False}.get(str(raw_req).lower())
                if req is not None:
                    self._add(iri, SCHEMA.valueRequired, Literal(req))
            mapped[param_id] = (key, iri)
        return mapped

    def build(self) -> Graph:
        for prefix, namespace in {
            "dmwp": DMWP, "dmwt": DMWT, "p-plan": PPLAN, "prov": PROV, "schema": SCHEMA,
            "wfdesc": WFDESC, "dcterms": DCTERMS, "crate": self.base,
        }.items():  # fmt: skip
            self.graph.bind(prefix, namespace)
        root = self._map_project()
        wf_id, wf_ver = self._map_workflow(root)
        wf = self.nodes[wf_id]
        self._map_tools(wf)
        self._map_steps(wf, wf_ver)
        self._map_output_links(wf)
        self._map_runs(wf_id, wf_ver)
        return self.graph

    def _map_project(self) -> Node:
        descriptor = self.nodes.get("ro-crate-metadata.json", {})
        root = self.nodes[(_refs(descriptor.get("about")) or ["./"])[0]]
        project = self.base["project"]
        self._add(project, RDF.type, DMWP.Project)
        for key, pred in (("name", SCHEMA.name), ("description", SCHEMA.description)):
            if text := _text(root, key):
                self._add(project, pred, Literal(text))
        for lic in _refs(root.get("license")):
            if lic.startswith(("http://", "https://")):
                self._add(project, DCTERMS.license, URIRef(lic))
        for person_id in _refs(root.get("author")) + _refs(root.get("creator")):
            if (person := self.nodes.get(person_id)) and "Person" in _types(person):
                iri = self._agent_iri(person_id, is_person=True)
                self._add(iri, RDF.type, PROV.Person)
                if pname := _text(person, "name"):
                    self._add(iri, SCHEMA.name, Literal(pname))
                self.curators.append(iri)
        return root

    def _map_workflow(self, root: Node) -> tuple[str, URIRef]:
        wf_id = (
            _refs(root.get("mainEntity"))
            or [nid for nid, node in self.nodes.items() if "ComputationalWorkflow" in _types(node)]
        )[0]
        wf = self.nodes[wf_id]
        wf_ver = self._add_version("workflows", wf_id, wf, DMWP.Workflow)
        self._map_params(wf_ver, _refs(wf.get("input")), WFDESC.hasInput, "inputs")
        outputs = self._map_params(wf_ver, _refs(wf.get("output")), DMWP.exports, "exports")
        self.export_iris.update({pid: iri for pid, (_, iri) in outputs.items()})
        return wf_id, wf_ver

    def _map_tools(self, wf: Node) -> None:
        steps = [self.nodes[sid] for sid in _refs(wf.get("step")) if sid in self.nodes]
        candidates = _refs(wf.get("hasPart")) + [
            tid for step in steps for tid in _refs(step.get("workExample"))
        ]
        for tid in dict.fromkeys(candidates):
            if (tool := self.nodes.get(tid)) and "SoftwareApplication" in _types(tool):
                self._map_one_tool(tid, tool)

    def _map_one_tool(self, tid: str, tool: Node) -> None:
        t_ver = self._add_version("tools", tid, tool, DMWP.Tool)
        for lang_id in _refs(tool.get("programmingLanguage")):
            lang_name = _text(self.nodes.get(lang_id, {}), "name") or lang_id
            self._add(t_ver, SCHEMA.runtimePlatform, Literal(lang_name))
        if self.platform_defaults:
            self._add(t_ver, DMWP.hasModelUse, DMWP.NoneModelUse)
        self._map_params(t_ver, _refs(tool.get("input")), WFDESC.hasInput, "inputs")
        outs = self._map_params(t_ver, _refs(tool.get("output")), WFDESC.hasOutput, "outputs")
        self.tool_output_keys.update({pid: (tid, key) for pid, (key, _) in outs.items()})
        self.tool_vers[tid] = t_ver
        cfg_hash = (
            "sha256:" + hashlib.sha256(f"{tid}\0{_text(tool, 'sha1') or ''}".encode()).hexdigest()
        )
        sd_ver = self._add_version(
            "step-definitions", tid, tool, DMWP.ToolStepDefinition, digest=cfg_hash
        )
        self._add(sd_ver, DMWP.usesTool, t_ver)
        self._add(sd_ver, DMWP.involvesLlm, Literal(False))  # noqa: FBT003 - RDF boolean literal
        self.stepdef_vers[tid] = sd_ver

    def _map_steps(self, wf: Node, wf_ver: URIRef) -> None:
        for step_id in _refs(wf.get("step")):
            if step_id not in self.nodes:
                continue
            step_key = _fragment(step_id)
            placement = URIRef(f"{wf_ver}/steps/{_slug(step_key)}")
            self.step_iris[step_id] = placement
            self._add(placement, RDF.type, DMWP.WorkflowStep)
            self._add(placement, PPLAN.isStepOfPlan, wf_ver)
            self._add(placement, DMWP.key, Literal(step_key))
            for tool_id in _refs(self.nodes[step_id].get("workExample")):
                if tool_id in self.stepdef_vers:
                    self._add(placement, DMWP.usesDefinition, self.stepdef_vers[tool_id])
                    self.placements_by_tool[tool_id].append(placement)
            if self.platform_defaults:
                self._add(placement, DMWP.stepRole, DMWP.MainStep)
                self._add(placement, DMWP.startMode, DMWP.AutomaticStart)

    def _map_output_links(self, wf: Node) -> None:
        # Map prospective workflow-output DataLinks only when the source tool has one placement:
        # WRROC 0.1 attaches FormalParameters to tools, not HowToSteps, so a tool placed twice
        # has an ambiguous prospective output source.
        for conn_id in _refs(wf.get("connection")):
            conn = self.nodes.get(conn_id, {})
            srcs, tgts = _refs(conn.get("sourceParameter")), _refs(conn.get("targetParameter"))
            if not srcs or not tgts or srcs[0] not in self.tool_output_keys:
                continue
            src_tool, out_key = self.tool_output_keys[srcs[0]]
            if len(self.placements_by_tool[src_tool]) != 1 or tgts[0] not in self.export_iris:
                continue
            placement = self.placements_by_tool[src_tool][0]
            out_var = URIRef(f"{placement}/outputs/{_slug(out_key)}")
            self._add(out_var, RDF.type, DMWP.Parameter)
            self._add(out_var, DMWP.key, Literal(out_key))
            self._add(out_var, PPLAN.isOutputVarOf, placement)
            link = self.base[f"links/{_slug(conn_id)}"]
            self._add(link, RDF.type, WFDESC.DataLink)
            self._add(link, WFDESC.hasSource, out_var)
            self._add(link, WFDESC.hasSink, self.export_iris[tgts[0]])

    def _entity_iri(self, eid: str) -> URIRef:
        if eid in self.entities:
            return self.entities[eid]
        iri = self.base[f"entities/{_slug(eid)}"]
        self.entities[eid] = iri
        node = self.nodes.get(eid, {})
        self._add(iri, RDF.type, PROV.Entity)
        if label := _text(node, "alternateName", "name"):
            self._add(iri, SCHEMA.name, Literal(label))
        if sha1 := _text(node, "sha1"):
            self._add(iri, DCTERMS.identifier, Literal(f"sha1:{sha1}"))
        if "PropertyValue" in _types(node) and "value" in node:
            self._add(iri, SCHEMA.value, Literal(str(node["value"])))
        return iri

    def _map_runs(self, wf_id: str, wf_ver: URIRef) -> None:
        organize_for_run: dict[str, Node] = {}
        control_to_run: dict[str, str] = {}
        for node in self.nodes.values():
            if "OrganizeAction" not in _types(node):
                continue
            for res_id in _refs(node.get("result")):
                organize_for_run[res_id] = node
                for obj_id in _refs(node.get("object")):
                    if "ControlAction" in _types(self.nodes.get(obj_id, {})):
                        control_to_run[obj_id] = res_id

        run_iris = {
            run_id: self._map_workflow_run(run_id, node, wf_ver, organize_for_run.get(run_id))
            for run_id, node in self.nodes.items()
            if "CreateAction" in _types(node) and wf_id in _refs(node.get("instrument"))
        }
        default_run = next(iter(run_iris.values()), None)
        for ctrl_id, node in self.nodes.items():
            if "ControlAction" in _types(node):
                parent = run_iris.get(control_to_run.get(ctrl_id, ""), default_run)
                self._map_control_action(node, parent)

    def _map_workflow_run(
        self, run_id: str, node: Node, wf_ver: URIRef, organizer: Node | None
    ) -> URIRef:
        run = self.base[f"runs/{_slug(run_id)}"]
        self._add(run, RDF.type, PROV.Activity)
        self._add(run, DCTERMS.type, DMWT.Run)
        if name := _text(node, "name"):
            self._add(run, SCHEMA.name, Literal(name))
        self._add_times(run, node)
        for obj_id in _refs(node.get("object")):
            self._add(run, PROV.used, self._entity_iri(obj_id))
        if organizer is not None and (
            agents := _refs(organizer.get("agent")) + _refs(organizer.get("instrument"))
        ):
            self._associate_organizer_agent(run, agents[0], wf_ver)
        return run

    def _associate_organizer_agent(self, run: URIRef, agent_id: str, wf_ver: URIRef) -> None:
        ag_node = self.nodes.get(agent_id, {})
        is_person = "Person" in _types(ag_node)
        ag_iri = self._agent_iri(agent_id, is_person=is_person)
        self._add(ag_iri, RDF.type, PROV.Person if is_person else PROV.SoftwareAgent)
        for key, pred in (("name", SCHEMA.name), ("softwareVersion", SCHEMA.softwareVersion)):
            if value := _text(ag_node, key):
                self._add(ag_iri, pred, Literal(value))
        assoc = URIRef(f"{run}/association")
        self._add(run, PROV.wasAssociatedWith, ag_iri)
        self._add(run, PROV.qualifiedAssociation, assoc)
        self._add(assoc, RDF.type, PROV.Association)
        self._add(assoc, PROV.agent, ag_iri)
        self._add(assoc, PROV.hadPlan, wf_ver)

    def _map_control_action(self, control: Node, parent_run: URIRef | None) -> None:
        if not (
            planned := [sid for sid in _refs(control.get("instrument")) if sid in self.step_iris]
        ):
            return
        step_id, step_key = planned[0], _fragment(planned[0])
        for act_id in _refs(control.get("object")):
            if (act := self.nodes.get(act_id)) and "CreateAction" in _types(act):
                self._map_step_run(step_id, step_key, act_id, act, parent_run)

    def _map_step_run(
        self, step_id: str, step_key: str, act_id: str, act: Node, parent_run: URIRef | None
    ) -> None:
        step_run = self.base[f"step-runs/{_slug(step_key)}/{_slug(act_id)}"]
        self._add(step_run, RDF.type, PPLAN.Activity)
        self._add(step_run, DCTERMS.type, DMWT.StepRun)
        if parent_run is not None:
            self._add(step_run, DCTERMS.isPartOf, parent_run)
        self._add(step_run, PPLAN.correspondsToStep, self.step_iris[step_id])
        self._add_times(step_run, act)
        for inst_id in _refs(act.get("instrument")):
            if inst_id in self.stepdef_vers:
                self._add(step_run, DMWP.ranDefinition, self.stepdef_vers[inst_id])
            if inst_id in self.tool_vers:
                self._add(step_run, PROV.used, self.tool_vers[inst_id])
        data_inputs: list[URIRef] = []
        for obj_id in _refs(act.get("object")):
            iri = self._entity_iri(obj_id)
            self._add(step_run, PROV.used, iri)
            if _types(self.nodes.get(obj_id, {})) & {"File", "Collection", "Dataset"}:
                data_inputs.append(iri)
        for res_id in _refs(act.get("result")):
            out_iri = self._entity_iri(res_id)
            self._add(out_iri, PROV.wasGeneratedBy, step_run)
            for inp_iri in data_inputs:
                self._add(out_iri, PROV.wasDerivedFrom, inp_iri)


def map_crate(
    crate: Crate, *, base_iri: str = DEFAULT_BASE, platform_defaults: bool = False
) -> Graph:
    """Map a Provenance Run Crate JSON-LD document to DMW core terms, `dmwt:`, and PROV-O."""
    raw_graph = crate.get("@graph", [])
    nodes = {
        entry["@id"]: entry
        for entry in (raw_graph if isinstance(raw_graph, list) else [])
        if isinstance(entry, dict) and isinstance(entry.get("@id"), str)
    }
    return _CrateMapper(Namespace(base_iri), nodes, platform_defaults=platform_defaults).build()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("crate", type=Path, help="an ro-crate-metadata.json file or crate folder")
    parser.add_argument("--base", default=DEFAULT_BASE, help="base IRI for derived RDF nodes")
    parser.add_argument("--platform-defaults", action="store_true")
    parser.add_argument("--output", type=Path, required=True, help="the Turtle file to write")
    args = parser.parse_args()
    graph = map_crate(
        read_crate(args.crate), base_iri=args.base, platform_defaults=args.platform_defaults
    )
    graph.serialize(destination=args.output, format="turtle", encoding="utf-8")


if __name__ == "__main__":
    main()
