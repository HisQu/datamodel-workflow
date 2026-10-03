"""Keep reusable domain APIs independent of the application and its adapters."""

from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize(
    "module,forbidden",
    [
        ("annotation.label_selection", ("runtime.settings", "runtime")),
        ("datamodel.publish.changelog", ("runtime.settings", "runtime")),
        (
            "rdf",
            ("datamodel.validation", "datamodel.snapshots", "projects.config"),
        ),
        ("datamodel.snapshots", ("datamodel.validation", "projects.config")),
        ("datamodel.validation", ("projects.config",)),
        ("datamodel.validation.checker", ("runtime", "projects.config")),
        ("datamodel.design.artifact_checks", ("runtime", "projects.config")),
        ("datamodel.design.model_checks", ("runtime", "projects.config")),
        ("datamodel.design.verification", ("runtime", "projects.config")),
        ("extraction.precheck", ("runtime", "projects.config")),
        ("export.projection", ("runtime", "projects.config")),
        ("knowledge", ("datamodel.validation", "projects.config")),
        ("corpus.imports.inputs", ("projects.config",)),
        (
            "corpus.mapping",
            ("projects.config", "runtime", "extraction.engine"),
        ),
        (
            "datamodel.publish",
            (
                "datamodel.publish.core",
                "runtime",
                "datamodel.publish.operations",
                "threads.publication",
            ),
        ),
        ("threads.pipeline", ("routes", "runtime")),
        ("extraction.candidate", ("runtime.settings", "runtime")),
        (
            "knowledge.examples",
            ("threads", "runtime"),
        ),
        (
            "generation.saved_artifacts",
            ("threads", "runtime"),
        ),
        ("generation.prompts", ("threads", "runtime")),
        ("generation.context", ("threads", "runtime")),
        ("pipeline.runner", ("threads", "runtime", "routes")),
        ("pipeline.recipes", ("threads", "runtime", "routes")),
        ("steps.kinds.installed", ("threads", "runtime", "routes")),
        (
            "provenance.assertion_evidence",
            (
                "threads",
                "runtime.settings",
                "runtime",
                "projects.config",
            ),
        ),
    ],
)
def test_domain_api_imports_without_application_or_storage(module, forbidden):
    # A fresh process catches eager imports that a shared pytest process can hide.
    script = """
import importlib.abc
import importlib
import sys

sys.path.insert(0, 'src')
if MODULE in {'generation.context', 'pipeline.runner', 'pipeline.recipes', 'steps.kinds.installed', 'generation.saved_artifacts', 'provenance.assertion_evidence', 'corpus.mapping', 'threads.pipeline', 'extraction.precheck', 'export.projection'}:
    # GTA eagerly imports dotenv; load that dependency before guarding domain imports.
    import gta
class RejectAdapters(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] in {'fastapi', 'pymongo', 'MongoDBAPI', 'dotenv'}:
            raise AssertionError('Domain API imported an application adapter: ' + fullname)
sys.meta_path.insert(0, RejectAdapters())
importlib.import_module('datamodel_workflow.' + MODULE)
if MODULE == 'corpus.mapping':
    from datamodel_workflow.corpus.mapping import MappingField, MappingRecipe
    from datamodel_workflow.steps.mapping import map_source
    from datamodel_workflow.core.source import SourceDocument
    from datamodel_workflow.core.text_references import document_reference, segment_reference
    text = ' Name '
    document = document_reference(project_id='p', corpus_id='c', document_id='1', revision='1', text=text)
    source = SourceDocument(source_id='1', document=document, text=text, segments=(
        segment_reference(document=document, segment_id='name', text=text, start=0, end=len(text)),
    ))
    recipe = MappingRecipe(recipe_id='person', revision='1', subject_namespace='https://example.test/people/',
        class_iri='https://example.test/Person', class_evidence_segment_id='name', class_rationale='Reviewed row class.',
        fields=(MappingField(segment_id='name', predicate_iri='https://example.test/name', transform='trim',
                             rationale='Reviewed name field.'),))
    proposal = map_source(recipe, source)
    assert proposal.evidence[1].quote == text
for name in FORBIDDEN:
    prefix = 'datamodel_workflow.' + name
    assert not any(key == prefix or key.startswith(prefix + '.') for key in sys.modules), prefix
"""
    script = (
        "MODULE = " + repr(module) + "\nFORBIDDEN = " + repr(forbidden) + "\n" + script
    )
    result = subprocess.run(
        [sys.executable, "-c", script],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr


def test_core_contracts_work_without_application_or_capability_imports():
    script = """
import importlib
import importlib.abc
import pkgutil
import socket
import sys

sys.path.insert(0, 'src')
class RejectNonCore(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.startswith('datamodel_workflow.') and not (
            fullname == 'datamodel_workflow.core' or fullname.startswith('datamodel_workflow.core.')
        ):
            raise AssertionError('Core imported another application package: ' + fullname)
        if fullname.split('.')[0] in {'gta', 'rdflib', 'pyshacl', 'fastapi', 'pymongo', 'MongoDBAPI', 'dotenv'}:
            raise AssertionError('Core imported a capability or adapter: ' + fullname)
sys.meta_path.insert(0, RejectNonCore())
def reject_network(*args, **kwargs):
    raise AssertionError('Core attempted network access')
socket.create_connection = socket.getaddrinfo = reject_network
import datamodel_workflow.core as core
for module in pkgutil.iter_modules(core.__path__):
    importlib.import_module('datamodel_workflow.core.' + module.name)
from datamodel_workflow.core.artifacts import artifact_ref
from datamodel_workflow.core.source import SourceDocument
from datamodel_workflow.core.text_references import document_reference, segment_reference
text = 'A😀B\\r\\n'
document = document_reference(project_id='p', corpus_id='c', document_id='d', revision='1', text=text)
segment = segment_reference(document=document, segment_id='s', text=text, start=0, end=len(text))
source = SourceDocument(source_id='1', document=document, text=text, segments=(segment,))
reference = artifact_ref('model', 'model', {'text': source.text})
assert reference.producer_id == 'model' and source.document == document
"""
    result = subprocess.run(
        [sys.executable, "-c", script],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
