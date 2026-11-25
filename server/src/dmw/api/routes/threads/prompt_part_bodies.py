"""Request and response bodies of the prompt parts route (F148): what an agent step's prompt
fills itself, as its run would fill it now."""

from __future__ import annotations

from typing import Self

from pydantic import BaseModel, ConfigDict, Field, JsonValue

from dmw.threads import PlaceholderUse, PromptParts, RecordedProblem


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class PromptPartsRequestBody(_Body):
    step_key: str
    input_values: dict[str, JsonValue] = Field(
        default_factory=dict,
        description="A run's values for the step's inputs, by name, as its run would send "
        "them; none: the Run's own values for it.",
    )


class PromptPartBody(_Body):
    use: PlaceholderUse
    input: str | None = Field(
        description="The step input whose content it shows: the one an `input` placeholder "
        "or an item read takes, the subject's binding for its text, the ranking's input for "
        "its examples; `null` for another selector."
    )
    text: str | None = Field(
        description="Its text as the prompt would hold it; `null` while it can't be filled."
    )
    problem: RecordedProblem | None = Field(
        description="Why it can't be filled, as its run would fail; `null` while it only "
        "waits for its input's value or an earlier step's output."
    )
    references_shown: list[str] = Field(
        description="Of the versions it read (`use.references_read`), those its text holds: "
        "fewer examples where the prompt had to shrink. What a preview counts."
    )


class PromptPartsBody(_Body):
    """What an agent step's prompt fills itself, as its run would fill it now (F148)."""

    prompt: str | None = Field(
        description="The prompt as its turn would send it; `null` while a part can't be filled."
    )
    parts: list[PromptPartBody] = Field(description="In the step's placeholder order.")

    @classmethod
    def of(cls, filled: PromptParts) -> Self:
        return cls(
            prompt=filled.prompt,
            parts=[
                PromptPartBody(
                    use=part.use,
                    input=part.input,
                    text=part.text,
                    problem=part.problem,
                    references_shown=list(part.references_shown),
                )
                for part in filled.parts
            ],
        )
