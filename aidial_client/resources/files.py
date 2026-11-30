from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import PurePosixPath
from typing import Literal
from urllib.parse import urljoin, urlparse

import httpx

from aidial_client._constants import API_PREFIX_V1
from aidial_client._exception import InvalidDialURLError
from aidial_client._internal_types._generic import NoneType
from aidial_client._internal_types._http_request import (
    FileTypes,
    FinalRequestOptions,
)
from aidial_client._utils._dict import remove_none
from aidial_client.helpers.storage_resource import (
    DialStorageResource,
    DialStorageResourceMixin,
    StorageResourceTypeV1,
    _storage_error_processor,
    parse_storage_resource,
)
from aidial_client.resources.base import AsyncResource, Resource
from aidial_client.resources.metadata import AsyncMetadata, Metadata
from aidial_client.types.file import FileDownloadResponse
from aidial_client.types.metadata import FileItem, FileMetadata


class _FilesStorageResourceMixin(DialStorageResourceMixin):
    """Files v1 addresses, including file trees owned by skills/projects."""

    def get_storage_resource(
        self,
        url: str | PurePosixPath,
        *,
        allow_empty_bucket_path: bool = False,
    ) -> DialStorageResource:
        resource = parse_storage_resource(
            url=str(url),
            dial_api_url=self.dial_api_url,
            expected_resource_type=None,
            allow_empty_bucket_path=allow_empty_bucket_path,
        )
        if resource.resource_type not in ("files", "skills", "projects"):
            raise InvalidDialURLError(
                f"Invalid resource type for URL: {url}\n"
                f"Expected: {self.resource_type}, got: {resource.resource_type}"
            )
        if resource.resource_type != "files":
            absolute_url = urlparse(resource.absolute_url)
            if absolute_url.path.endswith("/"):
                # Preserve directory spelling for Core's target validation.
                # Leave plain-file URL behavior unchanged.
                resource.filename = None
                resource.api_path += "/"
        return resource


def _move_copy_body(
    resource: DialStorageResourceMixin,
    source: str | PurePosixPath,
    destination: str | PurePosixPath,
    overwrite: bool,
) -> dict[str, object]:
    # Copy/move is deliberately files-only even though Files parsing is wider.
    source_resource = parse_storage_resource(
        url=str(source),
        dial_api_url=resource.dial_api_url,
        expected_resource_type="files",
    )
    destination_resource = parse_storage_resource(
        url=str(destination),
        dial_api_url=resource.dial_api_url,
        expected_resource_type="files",
    )
    return {
        "sourceUrl": source_resource.api_path,
        "destinationUrl": destination_resource.api_path,
        "overwrite": overwrite,
    }


class Files(Resource, _FilesStorageResourceMixin):
    metadata: Metadata
    resource_type: StorageResourceTypeV1 = "files"

    def upload(
        self,
        url: str | PurePosixPath,
        file: FileTypes,
        etag_if_match: str | None = None,
        etag_if_none_match: Literal["*"] | None = None,
    ) -> FileItem:
        return self.http_client.request(
            cast_to=FileItem,
            options=FinalRequestOptions(
                method="PUT",
                url=urljoin(API_PREFIX_V1, self.get_api_path(url)),
                files={"file": file},
                headers=remove_none(
                    {
                        "If-Match": etag_if_match,
                        "If-None-Match": etag_if_none_match,
                    }
                ),
            ),
            on_http_error=_storage_error_processor,
        )

    def download(
        self,
        url: str | PurePosixPath,
        etag_if_match: str | None = None,
    ) -> FileDownloadResponse:
        options, filename = self._prepare_download_request(url, etag_if_match)
        response = self.http_client.request(
            cast_to=httpx.Response,
            options=options,
            on_http_error=_storage_error_processor,
        )
        return FileDownloadResponse(response=response, filename=filename)

    def delete(
        self,
        url: str | PurePosixPath,
        etag_if_match: str | None = None,
    ) -> None:
        return self.http_client.request(
            cast_to=NoneType,
            options=FinalRequestOptions(
                method="DELETE",
                url=urljoin(API_PREFIX_V1, self.get_api_path(url)),
                headers=remove_none(
                    {
                        "If-Match": etag_if_match,
                    }
                ),
            ),
            on_http_error=_storage_error_processor,
        )

    def move_to(
        self,
        source: str | PurePosixPath,
        destination: str | PurePosixPath,
        overwrite: bool = False,
    ) -> None:
        return self.http_client.request(
            cast_to=NoneType,
            options=FinalRequestOptions(
                method="POST",
                url=urljoin(API_PREFIX_V1, "ops/resource/move"),
                json_data=_move_copy_body(self, source, destination, overwrite),
            ),
            on_http_error=_storage_error_processor,
        )

    def copy_to(
        self,
        source: str | PurePosixPath,
        destination: str | PurePosixPath,
        overwrite: bool = False,
    ) -> None:
        return self.http_client.request(
            cast_to=NoneType,
            options=FinalRequestOptions(
                method="POST",
                url=urljoin(API_PREFIX_V1, "ops/resource/copy"),
                json_data=_move_copy_body(self, source, destination, overwrite),
            ),
            on_http_error=_storage_error_processor,
        )

    def get_metadata(
        self,
        url: str | PurePosixPath,
        *,
        limit: int | None = None,
        token: str | None = None,
    ) -> FileMetadata:
        return self.metadata.get(
            resource="files",
            relative_url=self.get_api_path(url),
            limit=limit,
            token=token,
        )


class AsyncFiles(AsyncResource, _FilesStorageResourceMixin):
    metadata: AsyncMetadata
    resource_type: StorageResourceTypeV1 = "files"

    async def upload(
        self,
        url: str | PurePosixPath,
        file: FileTypes,
        etag_if_match: str | None = None,
        etag_if_none_match: Literal["*"] | None = None,
    ) -> FileItem:
        return await self.http_client.request(
            cast_to=FileItem,
            options=FinalRequestOptions(
                method="PUT",
                url=urljoin(API_PREFIX_V1, self.get_api_path(url)),
                files={"file": file},
                headers=remove_none(
                    {
                        "If-Match": etag_if_match,
                        "If-None-Match": etag_if_none_match,
                    }
                ),
            ),
            on_http_error=_storage_error_processor,
        )

    async def download(
        self,
        url: str | PurePosixPath,
        etag_if_match: str | None = None,
    ) -> FileDownloadResponse:
        options, filename = self._prepare_download_request(url, etag_if_match)
        response = await self.http_client.request(
            cast_to=httpx.Response,
            options=options,
            on_http_error=_storage_error_processor,
        )
        return FileDownloadResponse(response=response, filename=filename)

    @asynccontextmanager
    async def stream_download(
        self,
        url: str | PurePosixPath,
        etag_if_match: str | None = None,
    ) -> AsyncIterator[FileDownloadResponse]:
        options, filename = self._prepare_download_request(url, etag_if_match)
        async with self.http_client.stream(
            options=options,
            on_http_error=_storage_error_processor,
        ) as response:
            yield FileDownloadResponse(response=response, filename=filename)

    async def delete(
        self,
        url: str | PurePosixPath,
        etag_if_match: str | None = None,
    ) -> None:
        return await self.http_client.request(
            cast_to=NoneType,
            options=FinalRequestOptions(
                method="DELETE",
                url=urljoin(API_PREFIX_V1, self.get_api_path(url)),
                headers=remove_none(
                    {
                        "If-Match": etag_if_match,
                    }
                ),
            ),
            on_http_error=_storage_error_processor,
        )

    async def move_to(
        self,
        source: str | PurePosixPath,
        destination: str | PurePosixPath,
        overwrite: bool = False,
    ) -> None:
        return await self.http_client.request(
            cast_to=NoneType,
            options=FinalRequestOptions(
                method="POST",
                url=urljoin(API_PREFIX_V1, "ops/resource/move"),
                json_data=_move_copy_body(self, source, destination, overwrite),
            ),
            on_http_error=_storage_error_processor,
        )

    async def copy_to(
        self,
        source: str | PurePosixPath,
        destination: str | PurePosixPath,
        overwrite: bool = False,
    ) -> None:
        return await self.http_client.request(
            cast_to=NoneType,
            options=FinalRequestOptions(
                method="POST",
                url=urljoin(API_PREFIX_V1, "ops/resource/copy"),
                json_data=_move_copy_body(self, source, destination, overwrite),
            ),
            on_http_error=_storage_error_processor,
        )

    async def get_metadata(
        self,
        url: str | PurePosixPath,
        *,
        limit: int | None = None,
        token: str | None = None,
    ) -> FileMetadata:
        return await self.metadata.get(
            resource="files",
            relative_url=self.get_api_path(url),
            limit=limit,
            token=token,
        )
