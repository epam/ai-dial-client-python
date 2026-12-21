import pytest

from aidial_client._exception import InvalidDialURLError, NotDialURLError
from aidial_client.helpers.storage_resource import parse_storage_resource


@pytest.mark.parametrize(
    "url, dial_api_url, resource_type, expected",
    [
        (
            "files/my-bucket/my-folder/my-file.txt",
            "https://dial.core/v1/",
            "files",
            {
                "resource_type": "files",
                "bucket": "my-bucket",
                "absolute_url": "https://dial.core/v1/files/my-bucket/my-folder/my-file.txt",  # noqa: E501
                "relative_url": "/v1/files/my-bucket/my-folder/my-file.txt",
                "api_path": "files/my-bucket/my-folder/my-file.txt",
                "bucket_path": "my-folder/my-file.txt",
                "filename": "my-file.txt",
            },
        ),
        (
            "prompts/my-bucket/prompt-456.txt",
            "https://dial.core/v1/",
            "prompts",
            {
                "resource_type": "prompts",
                "bucket": "my-bucket",
                "absolute_url": "https://dial.core/v1/prompts/my-bucket/prompt-456.txt",  # noqa: E501
                "relative_url": "/v1/prompts/my-bucket/prompt-456.txt",
                "api_path": "prompts/my-bucket/prompt-456.txt",
                "bucket_path": "prompt-456.txt",
                "filename": "prompt-456.txt",
            },
        ),
        (
            "https://dial.core/v1/conversations/my-bucket/conv-123.json",
            "https://dial.core/v1/",
            "conversations",
            {
                "resource_type": "conversations",
                "bucket": "my-bucket",
                "absolute_url": "https://dial.core/v1/conversations/my-bucket/conv-123.json",
                "relative_url": "/v1/conversations/my-bucket/conv-123.json",
                "api_path": "conversations/my-bucket/conv-123.json",
                "bucket_path": "conv-123.json",
                "filename": "conv-123.json",
            },
        ),
        (
            "https://dial.core/v1/files/my-bucket/subfolder/document.pdf",
            "https://dial.core/v1/",
            "files",
            {
                "resource_type": "files",
                "bucket": "my-bucket",
                "absolute_url": "https://dial.core/v1/files/my-bucket/subfolder/document.pdf",
                "relative_url": "/v1/files/my-bucket/subfolder/document.pdf",
                "api_path": "files/my-bucket/subfolder/document.pdf",
                "bucket_path": "subfolder/document.pdf",
                "filename": "document.pdf",
            },
        ),
    ],
)
def test_parse_storage_resource_valid(
    url, dial_api_url, resource_type, expected
):
    result = parse_storage_resource(
        url=url,
        dial_api_url=dial_api_url,
        expected_resource_type=resource_type,
    )
    assert result.dict() == expected

    without_resource_type = parse_storage_resource(
        url=url,
        dial_api_url=dial_api_url,
    )
    assert without_resource_type.dict() == expected


@pytest.mark.parametrize(
    "url, dial_api_url, resource_type",
    [
        (
            "files/my-bucket/file.txt",
            "https://dial.core/v1/",
            "conversations",
        ),
        (
            "files/file.txt",
            "https://dial.core/v1/",
            "files",
        ),
        (
            "v2/files/my-bucket/file.txt",
            "https://dial.core/v1/",
            "files",
        ),
        (
            "/files/test-bucket/files.txt",
            "https://dial.core/v1/",
            "files",
        ),
        (
            "v1/files/test-bucket/files.txt",
            "https://dial.core/v1/",
            "files",
        ),
        (
            "/v1/files/test-bucket/files.txt",
            "https://dial.core/v1/",
            "files",
        ),
    ],
)
def test_parse_storage_resource_invalid_url(url, dial_api_url, resource_type):
    with pytest.raises(InvalidDialURLError):
        parse_storage_resource(
            url=url,
            dial_api_url=dial_api_url,
            expected_resource_type=resource_type,
        )


@pytest.mark.parametrize(
    "url, dial_api_url, expected_resource_type",
    [
        (
            "files/my-bucket/file.txt",
            "https://dial.core/v1/",
            "files",
        ),
        (
            "prompts/my-bucket/prompt-123",
            "https://dial.core/v1/",
            "prompts",
        ),
        (
            "conversations/my-bucket/conversation-123",
            "https://dial.core/v1/",
            "conversations",
        ),
        (
            "https://dial.core/v1/files/my-bucket/file.txt",
            "https://dial.core/v1/",
            "files",
        ),
        (
            "https://dial.core/v1/prompts/my-bucket/prompt-123",
            "https://dial.core/v1/",
            "prompts",
        ),
        (
            "https://dial.core/v1/conversations/my-bucket/conversation-123",
            "https://dial.core/v1/",
            "conversations",
        ),
    ],
)
def test_parse_storage_resource_unknown_resource_type(
    url, dial_api_url, expected_resource_type
):
    storage_resource = parse_storage_resource(
        url=url,
        dial_api_url=dial_api_url,
    )
    assert storage_resource.resource_type == expected_resource_type


def test_parse_storage_resource_non_dial_ignore():
    with pytest.raises(NotDialURLError):
        parse_storage_resource(
            url="https://example.com/files/my-bucket/file.txt",
            dial_api_url="https://dial.core/v1/",
            expected_resource_type="files",
        )


@pytest.mark.parametrize(
    "url, expected_api_path",
    [
        ("skills/my-bucket/my-skill", "skills/my-bucket/my-skill"),
        ("skills/my-bucket/group/my-skill", "skills/my-bucket/group/my-skill"),
        (
            "https://dial.core/v2/skills/my-bucket/my-skill",
            "skills/my-bucket/my-skill",
        ),
    ],
)
def test_parse_v2_skill_resource(url, expected_api_path):
    result = parse_storage_resource(
        url=url,
        dial_api_url="https://dial.core/v2/",
        expected_resource_type="skills",
    )
    assert result.resource_type == "skills"
    assert result.bucket == "my-bucket"
    assert result.api_path == expected_api_path


@pytest.mark.parametrize(
    "url, dial_api_url, resource_type",
    [
        ("skills/my-bucket", "https://dial.core/v2/", "skills"),
        ("skills/my-bucket/", "https://dial.core/v2/", "skills"),
        ("files/my-bucket", "https://dial.core/v1/", "files"),
    ],
)
def test_parse_bucket_root_when_allowed(url, dial_api_url, resource_type):
    result = parse_storage_resource(
        url=url,
        dial_api_url=dial_api_url,
        expected_resource_type=resource_type,
        allow_empty_bucket_path=True,
    )
    assert result.bucket == "my-bucket"
    assert result.bucket_path is None
    assert result.filename is None
    assert result.api_path == url


@pytest.mark.parametrize(
    "url, dial_api_url, resource_type",
    [
        ("skills/my-bucket", "https://dial.core/v2/", "skills"),
        ("files/my-bucket", "https://dial.core/v1/", "files"),
    ],
)
def test_parse_bucket_root_rejected_by_default(
    url, dial_api_url, resource_type
):
    # A two-segment path is ambiguous ("files/my-file.txt" has the same
    # shape), so bucket-root parsing stays opt-in.
    with pytest.raises(InvalidDialURLError, match="Missing bucket path in URL"):
        parse_storage_resource(
            url=url,
            dial_api_url=dial_api_url,
            expected_resource_type=resource_type,
        )


def test_parse_rejects_v2_api_prefix_as_relative_part():
    with pytest.raises(
        InvalidDialURLError, match="API prefix as relative part"
    ):
        parse_storage_resource(
            url="v2/skills/my-bucket/my-skill",
            dial_api_url="https://dial.core/v2/",
            expected_resource_type="skills",
        )


def test_parse_rejects_skills_url_for_v1_resource():
    with pytest.raises(InvalidDialURLError, match="Invalid resource type"):
        parse_storage_resource(
            url="skills/my-bucket/my-skill",
            dial_api_url="https://dial.core/v1/",
            expected_resource_type="files",
        )


@pytest.mark.parametrize(
    "url, expected_bucket, expected_bucket_path",
    [
        # The urls apps actually ship in their "skills" config: the shared
        # public bucket, a nested grouping folder, and a generated bucket id.
        # Core's bucket group is [a-zA-Z0-9]+, which both bucket forms satisfy.
        (
            "skills/public/demo/azure-resource-visualizer",
            "public",
            "demo/azure-resource-visualizer",
        ),
        (
            "skills/public/all-three-conventionss",
            "public",
            "all-three-conventionss",
        ),
        (
            "skills/4T56XoBkFtVqFQFmwHtbkUbjx8zLC8Sypb3xrJH4MACc"
            "/all-three-conventionss",
            "4T56XoBkFtVqFQFmwHtbkUbjx8zLC8Sypb3xrJH4MACc",
            "all-three-conventionss",
        ),
    ],
)
def test_parse_real_world_skill_urls(
    url, expected_bucket, expected_bucket_path
):
    result = parse_storage_resource(
        url=url,
        dial_api_url="https://dial.core/v2/",
        expected_resource_type="skills",
    )
    assert result.bucket == expected_bucket
    assert result.bucket_path == expected_bucket_path


@pytest.mark.parametrize(
    "url, dial_api_url, resource_type",
    [
        # urljoin resolves ".." while building the request, which silently
        # retargets another bucket. The parser must reject it first - and it
        # does so for /v1 resources too, not just skills.
        ("files/my-bucket/../../other/x.txt", "https://dial.core/v1/", "files"),
        ("files/my-bucket/../other/x.txt", "https://dial.core/v1/", "files"),
        ("prompts/my-bucket/./p.txt", "https://dial.core/v1/", "prompts"),
        ("skills/my-bucket/../other/skill", "https://dial.core/v2/", "skills"),
        # Checked as it decodes: quote() leaves ".." intact, so a literal
        # check on the raw string would miss these.
        (
            "skills/my-bucket/%2e%2e/%2e%2e/other/skill",
            "https://dial.core/v2/",
            "skills",
        ),
        ("skills/my-bucket/.%2e/other", "https://dial.core/v2/", "skills"),
        # An encoded separator would smuggle in an extra path segment.
        ("skills/my-bucket/a%2fb", "https://dial.core/v2/", "skills"),
        # Interior empty segment.
        ("files/my-bucket//x.txt", "https://dial.core/v1/", "files"),
        (
            "https://dial.core/v1/files/my-bucket/../other/x.txt",
            "https://dial.core/v1/",
            "files",
        ),
    ],
)
def test_parse_rejects_path_traversal(url, dial_api_url, resource_type):
    with pytest.raises(InvalidDialURLError):
        parse_storage_resource(
            url=url,
            dial_api_url=dial_api_url,
            expected_resource_type=resource_type,
        )


@pytest.mark.parametrize(
    "url",
    [
        # A trailing slash is how DIAL spells "folder" - it must survive.
        "files/my-bucket/relative_folder/",
        "files/my-bucket/a/deep/folder/",
        "https://dial.core/v1/files/my-bucket/relative_folder/",
    ],
)
def test_parse_keeps_accepting_folder_urls(url):
    result = parse_storage_resource(
        url=url,
        dial_api_url="https://dial.core/v1/",
        expected_resource_type="files",
    )
    assert result.bucket == "my-bucket"
    assert result.filename is None


@pytest.mark.parametrize(
    "url, resource_type",
    [
        ("files/my-bucket/my-folder/", "files"),
        ("prompts/my-bucket/my-folder/", "prompts"),
        ("conversations/my-bucket/my-folder/", "conversations"),
        ("skills/my-bucket/my-folder/", "skills"),
        ("projects/my-bucket/my-folder/", "projects"),
    ],
)
@pytest.mark.parametrize("absolute", [False, True])
def test_parse_directory_keeps_trailing_slash(url, resource_type, absolute):
    api_url = "https://dial.core/v1/"
    result = parse_storage_resource(
        url=f"{api_url}{url}" if absolute else url,
        dial_api_url=api_url,
        expected_resource_type=resource_type,
    )
    assert result.api_path == url
    assert result.relative_url == f"/v1/{url}"
    assert result.bucket_path == "my-folder"
    assert result.filename is None


def test_parse_file_has_no_trailing_slash():
    result = parse_storage_resource(
        url="files/my-bucket/my-file.txt", dial_api_url="https://dial.core/v1/"
    )
    assert result.api_path == "files/my-bucket/my-file.txt"
    assert result.relative_url == "/v1/files/my-bucket/my-file.txt"
    assert result.filename == "my-file.txt"


@pytest.mark.parametrize(
    "url, api_path, filename",
    [
        # "?" in a relative URL is part of the name, not a query.
        ("files/my-bucket/a?b/", "files/my-bucket/a%3Fb/", None),
        ("files/my-bucket/dir/?", "files/my-bucket/dir/%3F", "%3F"),
        ("files/my-bucket/what?", "files/my-bucket/what%3F", "what%3F"),
        # A real query of an absolute URL is not part of the path.
        (
            "https://dial.core/v1/files/my-bucket/dir/?x=y",
            "files/my-bucket/dir/",
            None,
        ),
        (
            "https://dial.core/v1/files/my-bucket/file.txt?x=a/",
            "files/my-bucket/file.txt",
            "file.txt",
        ),
    ],
)
def test_parse_directory_is_decided_by_path_not_query(url, api_path, filename):
    result = parse_storage_resource(
        url=url, dial_api_url="https://dial.core/v1/"
    )
    assert result.api_path == api_path
    assert result.filename == filename


_LOCAL_API_URL = "http://localhost:8080/v1/"


@pytest.mark.parametrize(
    "url",
    [
        # data: URLs have no netloc; they must not be treated as relative.
        "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAE",
        # Base64 routinely contains "//" (an empty segment) and leading "/".
        "data:image/jpeg;base64,/9j/4AAQSkZJRgABAQ//AAAA",
        "data:image/jpeg;base64,/9j/4AAQ",
        "blob:https://example.com/550e8400-e29b-41d4-a716-446655440000",
        # External URLs: their path is none of our business.
        "https://example.com/a.png",
        "https://example.com/a//b.png",
        "https://example.com/x/../b.png",
        "https://example.com/files/my-bucket/%2e%2e/x.png",
        # Scheme-relative URL to another host.
        "//example.com/files/my-bucket/a.png",
        # Same host, different port is a different origin.
        "http://localhost:9090/v1/files/bucket/a.png",
    ],
)
def test_parse_non_dial_url_is_not_dial_url_error(url):
    # Consumers answer "is this a DIAL URL?" by catching NotDialURLError.
    with pytest.raises(NotDialURLError):
        parse_storage_resource(url=url, dial_api_url=_LOCAL_API_URL)


@pytest.mark.parametrize(
    "url, api_path",
    [
        ("files/bucket/a.png", "files/bucket/a.png"),
        ("http://localhost:8080/v1/files/bucket/a.png", "files/bucket/a.png"),
        # Scheme is case-insensitive.
        ("HTTP://localhost:8080/v1/files/bucket/a.png", "files/bucket/a.png"),
        # ":" in a later segment does not make a relative path absolute.
        ("files/bucket/a:b.png", "files/bucket/a%3Ab.png"),
    ],
)
def test_parse_dial_url_still_parsed(url, api_path):
    result = parse_storage_resource(url=url, dial_api_url=_LOCAL_API_URL)
    assert result.api_path == api_path


@pytest.mark.parametrize(
    "url",
    [
        # DIAL-origin URLs keep the full validation.
        "http://localhost:8080/v1/files/bucket//a.png",
        "http://localhost:8080/v1/files/bucket/%2e%2e/other/a.png",
        "//localhost:8080/v1/files/bucket/a.png",
    ],
)
def test_parse_dial_origin_url_still_validated(url):
    with pytest.raises(InvalidDialURLError):
        parse_storage_resource(url=url, dial_api_url=_LOCAL_API_URL)
