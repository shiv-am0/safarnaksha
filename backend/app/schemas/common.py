"""Shared building blocks for API schemas."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints


class StrictModel(BaseModel):
    """Base for request/response models.

    - extra="forbid": unknown keys are rejected (422), so typos and junk never pass silently.
    - str_strip_whitespace: "  Manali " is stored as "Manali".
    """

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


# ISO 3166-1 alpha-2 country code, e.g. "IN", "TH".
CountryCode = Annotated[str, StringConstraints(pattern=r"^[A-Z]{2}$")]

# Short user-typed labels (must-do tags, "other" text).
ShortText = Annotated[str, StringConstraints(min_length=1, max_length=40)]


def no_duplicates[T](items: list[T]) -> list[T]:
    """AfterValidator for lists: ["calm", "calm"] is rejected rather than silently deduplicated."""
    if len(set(items)) != len(items):
        raise ValueError("items must be unique")
    return items
