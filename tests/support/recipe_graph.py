"""An authored recipe with shared context, selections and exact material inputs."""

from datamodel_workflow.corpus.applicability import RecipeApplicability, RecipeCorpus
from datamodel_workflow.generation.prompts import PromptMessage
from datamodel_workflow.knowledge.examples import ExampleSlot
from datamodel_workflow.knowledge.selection import OntologyPartReference
from datamodel_workflow.pipeline.models import Recipe, RecipeStep
from tests.pipeline.fixtures import SOURCE, source_document


def configured_recipe() -> Recipe:
    return Recipe(
        id="research",
        source=SOURCE,
        external_inputs={"previous": "cqs"},
        materials={"comparison": source_document("comparison").document},
        applicability=RecipeApplicability(
            corpora=(RecipeCorpus(project_id="project", corpus_id="corpus"),)
        ),
        steps=(
            RecipeStep(
                id="questions",
                kind="cq",
                inputs={"cqs": "external.previous"},
                messages=(
                    PromptMessage(
                        role="user",
                        template="{sources} {intent} {examples.reviewed} {ontology.focus}",
                    ),
                ),
                example_slots={
                    "reviewed": ExampleSlot(result_type="model", max_count=2)
                },
                ontology_parts={"focus": OntologyPartReference(modules=("core",))},
            ),
        ),
    )
