import inspect
from pathlib import PurePosixPath
from typing import Any, Literal, cast

import httpx
import pytest
from pydantic import ValidationError

from aidial_client import AsyncDial, Dial
from aidial_client._exception import (
    DialException,
    InvalidDialURLError,
    NotDialURLError,
)
from aidial_client.helpers.storage_resource import (
    parse_storage_resource,
)
from aidial_client.types.metadata import (
    FileItem,
    FileMetadata,
    OwningResourceMetadata,
)
from tests.client_mock import MockStreamIterator

GROUPS = [("files", "FILE"), ("skills", "SKILL"), ("projects", "PROJECT")]


def _url(group: str, path: str = "file.md") -> str:
    prefix = f"{group}/test-bucket"
    if group != "files":
        prefix += "/team/resource/files"
    return f"{prefix}/{path}"


def _metadata(group: str, resource_type: str) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "bucket": "test-bucket",
        "url": _url(group),
        "name": "file.md",
        "nodeType": "ITEM",
        "resourceType": resource_type,
        "etag": "file-version",
        "contentLength": 7,
        "contentType": "text/markdown",
    }
    if group != "files":
        payload["resource"] = {
            "url": f"{group}/test-bucket/team/resource",
            "etag": "aggregate-version",
        }
    return payload


def _make_client(
    asynchronous: bool,
    *,
    payload: dict[str, Any] | None = None,
    content: bytes = b"content",
    status_code: int = 200,
    base_url: str = "http://dial.core",
) -> tuple[Dial | AsyncDial, list[httpx.Request], list[httpx.Response]]:
    requests: list[httpx.Request] = []
    responses: list[httpx.Response] = []
    client: Dial | AsyncDial
    if asynchronous:
        client = AsyncDial(api_key="dummy", base_url=base_url)
    else:
        client = Dial(api_key="dummy", base_url=base_url)

    def response_for(
        request: httpx.Request, *, stream: bool = False
    ) -> httpx.Response:
        requests.append(request)
        if payload is not None:
            response = httpx.Response(
                status_code, request=request, json=payload
            )
        elif stream:
            response = httpx.Response(
                status_code,
                request=request,
                stream=MockStreamIterator([content]),
            )
        else:
            response = httpx.Response(
                status_code, request=request, content=content
            )
        responses.append(response)
        return response

    def send(request: httpx.Request, **kwargs: Any) -> httpx.Response:
        return response_for(request, stream=kwargs.get("stream", False))

    async def async_send(
        request: httpx.Request, **kwargs: Any
    ) -> httpx.Response:
        return response_for(request, stream=kwargs.get("stream", False))

    client._http_client._internal_http_client.send = cast(
        Any, async_send if asynchronous else send
    )
    return client, requests, responses


async def _resolve(result: Any) -> Any:
    return await result if inspect.isawaitable(result) else result


@pytest.mark.asyncio
@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize("group", ["files", "skills", "projects"])
@pytest.mark.parametrize("form", ["relative", "absolute", "path"])
async def test_file_download_routes_all_groups_to_v1(
    asynchronous: bool, group: str, form: str
):
    client, requests, _ = _make_client(asynchronous)
    url: str | PurePosixPath = _url(group, "my file#.md")
    if form == "absolute":
        url = f"http://dial.core/v1/{_url(group, 'my%20file%23.md')}"
    elif form == "path":
        url = PurePosixPath(url)

    locator = client.files.get_storage_resource(url)
    assert locator.resource_type == group
    assert client.files.get_display_name(url) == locator.bucket_path

    result = await _resolve(
        client.files.download(url, etag_if_match="file-version")
    )
    assert await result.aget_content() == b"content"
    assert result.filename == "my file#.md"
    assert len(requests) == 1
    assert requests[0].url.raw_path.decode() == (
        f"/v1/{_url(group, 'my%20file%23.md')}"
    )
    assert requests[0].headers["If-Match"] == "file-version"


@pytest.mark.asyncio
@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize("group, resource_type", GROUPS)
async def test_file_metadata_accepts_group_and_owner(
    asynchronous: bool, group: str, resource_type: str
):
    payload = _metadata(group, resource_type)
    client, requests, _ = _make_client(asynchronous, payload=payload)

    result = await _resolve(client.files.get_metadata(_url(group)))
    assert isinstance(result, FileMetadata)
    assert result.resource_type == resource_type
    assert result.etag == "file-version"
    assert result.content_length == 7
    if group == "files":
        assert result.resource is None
    else:
        assert isinstance(result.resource, OwningResourceMetadata)
        assert result.resource.url == f"{group}/test-bucket/team/resource"
        assert result.resource.etag == "aggregate-version"
        assert result.resource.etag != result.etag
    assert requests[0].url.path == f"/v1/metadata/{_url(group)}"
    assert not requests[0].url.params


@pytest.mark.asyncio
@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize("group", ["skills", "projects"])
@pytest.mark.parametrize("suffix", ["", "/", "/refs/"])
async def test_complex_file_tree_metadata_and_pagination(
    asynchronous: bool, group: str, suffix: str
):
    payload = _metadata(group, group[:-1].upper())
    payload.update(
        nodeType="FOLDER",
        url=_url(group, "") + suffix.lstrip("/"),
        items=[_metadata(group, group[:-1].upper())],
        nextToken="next-page",
    )
    client, requests, _ = _make_client(asynchronous, payload=payload)
    url = _url(group, "").rstrip("/") + suffix

    result = await _resolve(
        client.files.get_metadata(url, limit=2, token="page-two")  # noqa: S106
    )
    assert result.node_type == "FOLDER"
    assert result.next_token == "next-page"  # noqa: S105
    assert result.items and isinstance(result.items[0], FileItem)
    assert result.items[0].resource_type == group[:-1].upper()
    assert isinstance(result.items[0].resource, OwningResourceMetadata)
    assert requests[0].url.path == f"/v1/metadata/{url}"
    assert dict(requests[0].url.params) == {"limit": "2", "token": "page-two"}


@pytest.mark.asyncio
@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize("group, resource_type", GROUPS)
async def test_upload_accepts_group_response_and_file_condition(
    asynchronous: bool, group: str, resource_type: str
):
    client, requests, _ = _make_client(
        asynchronous, payload=_metadata(group, resource_type)
    )
    result = await _resolve(
        client.files.upload(
            _url(group),
            file=("file.md", b"updated", "text/markdown"),
            etag_if_match="file-version",
        )
    )
    assert isinstance(result, FileItem)
    assert result.resource_type == resource_type
    assert len(requests) == 1
    assert requests[0].method == "PUT"
    assert requests[0].url.path == f"/v1/{_url(group)}"
    assert requests[0].headers["If-Match"] == "file-version"
    assert "If-None-Match" not in requests[0].headers
    assert (
        requests[0].headers["Content-Type"].startswith("multipart/form-data;")
    )
    assert b"updated" in requests[0].read()


@pytest.mark.asyncio
@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize("group", ["skills", "projects"])
async def test_complex_file_create_only_condition(
    asynchronous: bool, group: str
):
    client, requests, _ = _make_client(
        asynchronous, payload=_metadata(group, group[:-1].upper())
    )
    await _resolve(
        client.files.upload(
            _url(group), file=("file.md", b"updated"), etag_if_none_match="*"
        )
    )
    assert requests[0].headers["If-None-Match"] == "*"
    assert "If-Match" not in requests[0].headers


@pytest.mark.asyncio
@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize("group", ["files", "skills", "projects"])
async def test_delete_routes_all_groups_and_keeps_file_condition(
    asynchronous: bool, group: str
):
    client, requests, _ = _make_client(asynchronous, content=b"")
    result = await _resolve(
        client.files.delete(_url(group), etag_if_match="file-version")
    )
    assert result is None
    assert len(requests) == 1
    assert requests[0].method == "DELETE"
    assert requests[0].url.path == f"/v1/{_url(group)}"
    assert requests[0].headers["If-Match"] == "file-version"


@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize("group", ["files", "skills", "projects"])
def test_file_bucket_path_requirement_uses_parser_flag(
    asynchronous: bool, group: str
):
    client, requests, _ = _make_client(asynchronous)
    url = f"{group}/test-bucket"
    with pytest.raises(InvalidDialURLError, match="Missing bucket path"):
        client.files.get_storage_resource(url)
    resource = client.files.get_storage_resource(
        url, allow_empty_bucket_path=True
    )
    assert resource.bucket_path is None
    assert resource.filename is None
    assert requests == []


@pytest.mark.parametrize("group", ["prompts", "conversations"])
def test_files_reject_non_file_bucket_root_by_resource_type(group: str):
    client, requests, _ = _make_client(False)
    url = f"{group}/test-bucket"
    with pytest.raises(InvalidDialURLError) as exc:
        client.files.get_storage_resource(url)
    assert (
        exc.value.message
        == f"Invalid resource type for URL: {group}/test-bucket\nExpected: files | skills | projects, got: {group}"
    )
    with pytest.raises(
        InvalidDialURLError, match="Invalid resource type for URL"
    ):
        client.files.get_storage_resource(url, allow_empty_bucket_path=True)
    assert requests == []


@pytest.mark.parametrize("group", ["skills", "projects"])
def test_complex_directory_keeps_trailing_slash_and_has_no_filename(group: str):
    client, requests, _ = _make_client(False)
    url = f"http://dial.core/v1/{_url(group, 'refs/')}?version=one#part"
    resource = client.files.get_storage_resource(url)
    assert resource.filename is None
    assert resource.api_path == _url(group, "refs/")
    assert resource.bucket_path == "team/resource/files/refs"
    assert resource.relative_url == f"/v1/{_url(group, 'refs/')}"
    assert resource.absolute_url == url
    assert requests == []


@pytest.mark.asyncio
@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize("group", ["skills", "projects"])
@pytest.mark.parametrize("suffix", ["/", "/refs/"])
async def test_generic_download_directory_guard_is_preserved(
    asynchronous: bool, group: str, suffix: str
):
    client, requests, _ = _make_client(asynchronous)
    url = _url(group, "").rstrip("/") + suffix
    with pytest.raises(InvalidDialURLError):
        await _resolve(client.files.download(url))
    assert requests == []


@pytest.mark.asyncio
@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize("group", ["skills", "projects"])
@pytest.mark.parametrize("suffix", ["", "/", "/refs/"])
@pytest.mark.parametrize("method", ["upload", "delete"])
@pytest.mark.parametrize("status_code", [400, 404])
async def test_complex_mutation_target_is_validated_by_core(
    asynchronous: bool, group: str, suffix: str, method: str, status_code: int
):
    client, requests, _ = _make_client(
        asynchronous,
        payload={"message": "invalid file target"},
        status_code=status_code,
    )
    url = _url(group, "").rstrip("/") + suffix
    kwargs = {"file": ("file.md", b"content")} if method == "upload" else {}
    with pytest.raises(DialException) as error:
        await _resolve(getattr(client.files, method)(url, **kwargs))
    assert error.value.status_code == status_code
    assert len(requests) == 1
    assert requests[0].url.path == f"/v1/{url}"


@pytest.mark.asyncio
@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize("group", ["skills", "projects"])
async def test_unslashed_file_tree_download_uses_core_validation(
    asynchronous: bool, group: str
):
    client, requests, _ = _make_client(
        asynchronous,
        payload={"message": "invalid file target"},
        status_code=404,
    )
    url = _url(group, "").rstrip("/")
    with pytest.raises(DialException) as error:
        await _resolve(client.files.download(url))
    assert error.value.status_code == 404
    assert requests[0].url.path == f"/v1/{url}"


@pytest.mark.asyncio
@pytest.mark.parametrize("group", ["skills", "projects"])
async def test_complex_leaf_named_files_streams_and_closes(group: str):
    client, requests, responses = _make_client(True)
    assert isinstance(client, AsyncDial)
    async with client.files.stream_download(_url(group, "files")) as result:
        assert result.filename == "files"
        assert b"".join([chunk async for chunk in result]) == b"content"
    assert requests[0].url.path == f"/v1/{_url(group, 'files')}"
    assert responses[0].is_closed


@pytest.mark.asyncio
@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize(
    "url",
    [
        "/v1/skills/test-bucket/team/resource/files/a.md",
        "http://dial.core/v2/skills/test-bucket/team/resource/files/a.md",
        "http://other.core/v1/skills/test-bucket/team/resource/files/a.md",
        "skills/test-bucket/team/resource/files/../a.md",
        "skills/test-bucket/team/resource/files/%2e%2e/a.md",
        "skills/test-bucket/team/resource/files/a%2fb.md",
        "http://dial.core/v1/skills/test-bucket/team/resource/files/%2e%2e/a.md",
        "http://dial.core/v1/skills/test-bucket/team/resource/files/a%2fb.md",
    ],
)
async def test_complex_invalid_addresses_reject_before_io(
    asynchronous: bool, url: str
):
    client, requests, _ = _make_client(asynchronous)
    with pytest.raises((InvalidDialURLError, NotDialURLError)):
        await _resolve(client.files.get_metadata(url))
    assert requests == []


@pytest.mark.asyncio
@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize(
    "url",
    [
        "skills/test-bucket/team/resource",
        "skills/test-bucket/team/resource/",
        "skills/test-bucket/files/a.md",
        "skills/test-bucket/team/resource/refs/a.md",
    ],
)
async def test_resource_file_shape_errors_are_reported_by_core(
    asynchronous: bool, url: str
):
    client, requests, _ = _make_client(
        asynchronous,
        payload={"message": "invalid resource file address"},
        status_code=404,
    )
    with pytest.raises(DialException) as error:
        await _resolve(client.files.get_metadata(url))
    assert error.value.status_code == 404
    assert requests[0].url.path == f"/v1/metadata/{url}"


@pytest.mark.asyncio
@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize("method", ["copy_to", "move_to"])
@pytest.mark.parametrize("group", ["skills", "projects"])
@pytest.mark.parametrize("argument", ["source", "destination"])
async def test_complex_copy_move_stays_files_only(
    asynchronous: bool, method: str, group: str, argument: str
):
    client, requests, _ = _make_client(asynchronous)
    kwargs = {"source": _url("files"), "destination": _url("files", "other.md")}
    kwargs[argument] = _url(group)
    with pytest.raises(InvalidDialURLError):
        await _resolve(getattr(client.files, method)(**kwargs))
    assert requests == []


@pytest.mark.asyncio
@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize("group", ["prompts", "conversations"])
@pytest.mark.parametrize(
    "method", ["download", "get_metadata", "upload", "delete"]
)
async def test_known_non_file_namespaces_preserve_mismatch_error(
    asynchronous: bool, group: str, method: str
):
    client, requests, _ = _make_client(asynchronous)
    kwargs = {"file": ("file.md", b"content")} if method == "upload" else {}
    with pytest.raises(
        InvalidDialURLError, match="Invalid resource type for URL"
    ):
        await _resolve(
            getattr(client.files, method)(
                f"{group}/test-bucket/file.md", **kwargs
            )
        )
    assert requests == []


@pytest.mark.asyncio
@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize("group", ["skills", "projects"])
@pytest.mark.parametrize("absolute", [False, True])
async def test_complex_metadata_preserves_non_root_core_base(
    asynchronous: bool, group: str, absolute: bool
):
    client, requests, _ = _make_client(
        asynchronous,
        payload=_metadata(group, group[:-1].upper()),
        base_url="http://dial.core/gateway/",
    )
    url = _url(group)
    if absolute:
        url = f"http://dial.core/gateway/v1/{url}"
    await _resolve(client.files.get_metadata(url))
    assert requests[0].url.path == f"/gateway/v1/metadata/{_url(group)}"


@pytest.mark.parametrize("group", ["skills", "projects"])
@pytest.mark.parametrize("absolute", [False, True])
def test_shared_parser_recognizes_v2_namespaces(
    group: Literal["skills", "projects"], absolute: bool
):
    url = f"{group}/test-bucket/team/resource"
    if absolute:
        url = f"http://dial.core/v2/{url}"
    resource = parse_storage_resource(
        url=url,
        dial_api_url="http://dial.core/v2/",
        expected_resource_type=group,
    )
    assert resource.resource_type == group
    assert resource.api_path == f"{group}/test-bucket/team/resource"


@pytest.mark.parametrize("asynchronous", [False, True])
def test_native_skill_interface_remains_skills_only(asynchronous: bool):
    client, requests, _ = _make_client(asynchronous)
    with pytest.raises(InvalidDialURLError, match="Expected: skills"):
        client.skills(url="projects/test-bucket/team/resource")
    assert client.skills.resource_type == "skills"
    assert requests == []


@pytest.mark.asyncio
@pytest.mark.parametrize("asynchronous", [False, True])
async def test_native_skill_file_listing_stays_on_v2(asynchronous: bool):
    client, requests, _ = _make_client(
        asynchronous,
        payload={
            "bucket": "test-bucket",
            "url": _url("skills", ""),
            "nodeType": "FOLDER",
            "resourceType": "SKILL",
            "items": [],
        },
    )
    await _resolve(
        client.skills(url="skills/test-bucket/team/resource").files.list()
    )
    assert requests[0].url.path == (
        "/v2/metadata/skills/test-bucket/team/resource/files"
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize("status_code", [404, 412])
async def test_complex_storage_errors_keep_status(
    asynchronous: bool, status_code: int
):
    client, requests, _ = _make_client(
        asynchronous,
        payload={"message": "storage failure"},
        status_code=status_code,
    )
    with pytest.raises(DialException) as error:
        await _resolve(client.files.download(_url("projects")))
    assert error.value.status_code == status_code
    assert len(requests) == 1


@pytest.mark.parametrize("model_type", [FileItem, FileMetadata])
@pytest.mark.parametrize("group, resource_type", GROUPS)
@pytest.mark.parametrize("node_type", ["ITEM", "FOLDER"])
@pytest.mark.parametrize("owner", ["missing", "null", "present"])
def test_file_models_keep_optional_owner_and_aliases(
    model_type: type[FileItem] | type[FileMetadata],
    group: str,
    resource_type: str,
    node_type: str,
    owner: str,
):
    payload = _metadata(group, resource_type)
    payload["nodeType"] = node_type
    if owner == "missing":
        payload.pop("resource", None)
    elif owner == "null":
        payload["resource"] = None
    else:
        payload["resource"] = {
            "url": "skills/test-bucket/team/resource",
            "etag": "aggregate-version",
        }
    model = model_type(**payload)
    serialized = model.model_dump(by_alias=True, exclude_none=True)
    assert serialized["resourceType"] == resource_type
    if owner == "present":
        assert isinstance(model.resource, OwningResourceMetadata)
        assert serialized["resource"] == payload["resource"]
    else:
        assert model.resource is None
        assert "resource" not in serialized


@pytest.mark.parametrize("owner", [{}, {"url": "skills/test-bucket/resource"}])
def test_present_owner_requires_url_and_etag(owner: dict[str, Any]):
    payload = _metadata("skills", "SKILL")
    payload["resource"] = owner
    with pytest.raises(ValidationError):
        FileMetadata(**payload)
