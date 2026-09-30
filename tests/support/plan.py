"""Independent planning and exact saved-plan consumers over installed prompts."""

import yaml

from datamodel_workflow.generation.prompts import bundled_modelling_prompt


def plan_only_recipe(*, review_after: bool = False, selected_cqs: bool = False) -> str:
    recipe = yaml.safe_load(bundled_modelling_prompt())
    plan = recipe["stages"][0]
    plan["review_after"] = review_after
    if selected_cqs:
        plan["inputs"] = {"cqs": "prepared.cqs"}
        plan["messages"][-1]["template"] += "\nPreserve these questions: {input.cqs}"
    recipe["stages"] = [plan]
    return yaml.safe_dump(recipe, sort_keys=False)


def model_from_saved_plan_recipe() -> str:
    recipe = yaml.safe_load(bundled_modelling_prompt())
    model = recipe["stages"][1]
    model["inputs"] = {"plan": "external.saved_plan"}
    recipe.update(external_inputs={"saved_plan": "plan"}, stages=[model])
    return yaml.safe_dump(recipe, sort_keys=False)
