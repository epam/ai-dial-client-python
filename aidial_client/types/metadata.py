from typing import Literal

from aidial_client._compatibility.pydantic import PYDANTIC_V2
from aidial_client._internal_types._model import ExtraAllowModel
from aidial_client._utils._alias import to_camel


class BaseMetadata(ExtraAllowModel):
    if PYDANTIC_V2:
        model_config = {
            "alias_generator": to_camel,
            "populate_by_name": True,
        }
    else:

        class Config:
            alias_generator = to_camel
            allow_population_by_field_name = True

    name: str | None = None
    parent_path: str | None = None
    bucket: str
    url: str
    node_type: Literal["FOLDER", "ITEM"]
    resource_type: Literal["FILE", "CONVERSATION", "PROMPT", "SKILL", "PROJECT"]


class ResourceItemMetadata(BaseMetadata):
    created_at: int | None = None
    updated_at: int | None = None
    etag: str | None = None
    author: str | None = None


class OwningResourceMetadata(ExtraAllowModel):
    """The resource owning a file, with its distinct aggregate ETag."""

    url: str
    etag: str


class FileItem(ResourceItemMetadata):
    node_type: Literal["FOLDER", "ITEM"]
    resource_type: Literal["FILE", "SKILL", "PROJECT"]
    content_length: int | None = None
    content_type: str | None = None
    resource: OwningResourceMetadata | None = None


class FileMetadata(BaseMetadata):
    node_type: Literal["FOLDER", "ITEM"]
    resource_type: Literal["FILE", "SKILL", "PROJECT"]
    content_length: int | None = None
    content_type: str | None = None
    next_token: str | None = None
    items: list[FileItem] | None = None
    etag: str | None = None
    resource: OwningResourceMetadata | None = None


class ConversationItem(ResourceItemMetadata):
    resource_type: Literal["CONVERSATION"]


class ConversationMetadata(BaseMetadata):
    content_length: int | None = None
    next_token: str | None = None
    items: list[ConversationItem] | None
    resource_type: Literal["CONVERSATION"]


class PromptItem(ResourceItemMetadata):
    resource_type: Literal["PROMPT"]


class PromptMetadata(BaseMetadata):
    content_length: int | None = None
    next_token: str | None = None
    items: list[PromptItem] | None
    resource_type: Literal["PROMPT"]


class SkillItem(ResourceItemMetadata):
    """A node in the skills listing: a skill (ITEM) or a grouping folder."""

    node_type: Literal["FOLDER", "ITEM"]
    resource_type: Literal["SKILL"]


class SkillMetadata(BaseMetadata):
    node_type: Literal["FOLDER", "ITEM"]
    resource_type: Literal["SKILL"]
    next_token: str | None = None
    items: list[SkillItem] | None = None


class SkillFileItem(ResourceItemMetadata):
    """
    A file (ITEM) or a subfolder (FOLDER) inside a skill.

    A recursive listing is flattened and contains no subfolder entries at
    all, so the two kinds only ever appear together in a non-recursive one.

    Sparser than the /v1 files listing: no ``content_length``, no
    ``content_type``, and in observed responses no ``etag`` either.
    Subfolder entries carry no timestamps.
    """

    node_type: Literal["FOLDER", "ITEM"]
    resource_type: Literal["SKILL"]


class SkillFileMetadata(BaseMetadata):
    node_type: Literal["FOLDER", "ITEM"]
    resource_type: Literal["SKILL"]
    next_token: str | None = None
    items: list[SkillFileItem] | None = None
