from http import HTTPStatus
from typing import Any
from urllib.parse import quote
from uuid import UUID

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.error_response import ErrorResponse
from ...models.exclusion_group_response import ExclusionGroupResponse
from ...models.http_validation_error import HTTPValidationError
from ...types import Response


def _get_kwargs(
    group_id: UUID,
    exclusion_group_id: UUID,
) -> dict[str, Any]:

    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/groups/{group_id}/exclusions/{exclusion_group_id}".format(
            group_id=quote(str(group_id), safe=""),
            exclusion_group_id=quote(str(exclusion_group_id), safe=""),
        ),
    }

    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> ErrorResponse | ExclusionGroupResponse | HTTPValidationError | None:
    if response.status_code == 200:
        response_200 = ExclusionGroupResponse.from_dict(response.json())

        return response_200

    if response.status_code == 404:
        response_404 = ErrorResponse.from_dict(response.json())

        return response_404

    if response.status_code == 422:
        response_422 = HTTPValidationError.from_dict(response.json())

        return response_422

    if client.raise_on_unexpected_status:
        raise errors.UnexpectedStatus(response.status_code, response.content)
    else:
        return None


def _build_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> Response[ErrorResponse | ExclusionGroupResponse | HTTPValidationError]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    group_id: UUID,
    exclusion_group_id: UUID,
    *,
    client: AuthenticatedClient | Client,
) -> Response[ErrorResponse | ExclusionGroupResponse | HTTPValidationError]:
    """Get one exclusion group

    Args:
        group_id (UUID):
        exclusion_group_id (UUID):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[ErrorResponse | ExclusionGroupResponse | HTTPValidationError]
    """

    kwargs = _get_kwargs(
        group_id=group_id,
        exclusion_group_id=exclusion_group_id,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    group_id: UUID,
    exclusion_group_id: UUID,
    *,
    client: AuthenticatedClient | Client,
) -> ErrorResponse | ExclusionGroupResponse | HTTPValidationError | None:
    """Get one exclusion group

    Args:
        group_id (UUID):
        exclusion_group_id (UUID):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        ErrorResponse | ExclusionGroupResponse | HTTPValidationError
    """

    return sync_detailed(
        group_id=group_id,
        exclusion_group_id=exclusion_group_id,
        client=client,
    ).parsed


async def asyncio_detailed(
    group_id: UUID,
    exclusion_group_id: UUID,
    *,
    client: AuthenticatedClient | Client,
) -> Response[ErrorResponse | ExclusionGroupResponse | HTTPValidationError]:
    """Get one exclusion group

    Args:
        group_id (UUID):
        exclusion_group_id (UUID):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[ErrorResponse | ExclusionGroupResponse | HTTPValidationError]
    """

    kwargs = _get_kwargs(
        group_id=group_id,
        exclusion_group_id=exclusion_group_id,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    group_id: UUID,
    exclusion_group_id: UUID,
    *,
    client: AuthenticatedClient | Client,
) -> ErrorResponse | ExclusionGroupResponse | HTTPValidationError | None:
    """Get one exclusion group

    Args:
        group_id (UUID):
        exclusion_group_id (UUID):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        ErrorResponse | ExclusionGroupResponse | HTTPValidationError
    """

    return (
        await asyncio_detailed(
            group_id=group_id,
            exclusion_group_id=exclusion_group_id,
            client=client,
        )
    ).parsed
