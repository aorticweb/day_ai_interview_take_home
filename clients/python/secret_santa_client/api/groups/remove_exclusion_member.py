from http import HTTPStatus
from typing import Any
from urllib.parse import quote
from uuid import UUID

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.error_response import ErrorResponse
from ...models.exclusion_group_response import ExclusionGroupResponse
from ...types import Response


def _get_kwargs(
    group_id: UUID,
    exclusion_group_id: UUID,
    person_id: UUID,
) -> dict[str, Any]:

    _kwargs: dict[str, Any] = {
        "method": "delete",
        "url": "/groups/{group_id}/exclusions/{exclusion_group_id}/members/{person_id}".format(
            group_id=quote(str(group_id), safe=""),
            exclusion_group_id=quote(str(exclusion_group_id), safe=""),
            person_id=quote(str(person_id), safe=""),
        ),
    }

    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> ErrorResponse | ExclusionGroupResponse | None:
    if response.status_code == 200:
        response_200 = ExclusionGroupResponse.from_dict(response.json())

        return response_200

    if response.status_code == 404:
        response_404 = ErrorResponse.from_dict(response.json())

        return response_404

    if response.status_code == 422:
        response_422 = ErrorResponse.from_dict(response.json())

        return response_422

    if client.raise_on_unexpected_status:
        raise errors.UnexpectedStatus(response.status_code, response.content)
    else:
        return None


def _build_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> Response[ErrorResponse | ExclusionGroupResponse]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    group_id: UUID,
    exclusion_group_id: UUID,
    person_id: UUID,
    *,
    client: AuthenticatedClient | Client,
) -> Response[ErrorResponse | ExclusionGroupResponse]:
    """Remove a person from an exclusion group

     At least 2 members must remain (an exclusion group of one is
    meaningless). Returns the updated exclusion group.

    Args:
        group_id (UUID):
        exclusion_group_id (UUID):
        person_id (UUID):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[ErrorResponse | ExclusionGroupResponse]
    """

    kwargs = _get_kwargs(
        group_id=group_id,
        exclusion_group_id=exclusion_group_id,
        person_id=person_id,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    group_id: UUID,
    exclusion_group_id: UUID,
    person_id: UUID,
    *,
    client: AuthenticatedClient | Client,
) -> ErrorResponse | ExclusionGroupResponse | None:
    """Remove a person from an exclusion group

     At least 2 members must remain (an exclusion group of one is
    meaningless). Returns the updated exclusion group.

    Args:
        group_id (UUID):
        exclusion_group_id (UUID):
        person_id (UUID):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        ErrorResponse | ExclusionGroupResponse
    """

    return sync_detailed(
        group_id=group_id,
        exclusion_group_id=exclusion_group_id,
        person_id=person_id,
        client=client,
    ).parsed


async def asyncio_detailed(
    group_id: UUID,
    exclusion_group_id: UUID,
    person_id: UUID,
    *,
    client: AuthenticatedClient | Client,
) -> Response[ErrorResponse | ExclusionGroupResponse]:
    """Remove a person from an exclusion group

     At least 2 members must remain (an exclusion group of one is
    meaningless). Returns the updated exclusion group.

    Args:
        group_id (UUID):
        exclusion_group_id (UUID):
        person_id (UUID):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[ErrorResponse | ExclusionGroupResponse]
    """

    kwargs = _get_kwargs(
        group_id=group_id,
        exclusion_group_id=exclusion_group_id,
        person_id=person_id,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    group_id: UUID,
    exclusion_group_id: UUID,
    person_id: UUID,
    *,
    client: AuthenticatedClient | Client,
) -> ErrorResponse | ExclusionGroupResponse | None:
    """Remove a person from an exclusion group

     At least 2 members must remain (an exclusion group of one is
    meaningless). Returns the updated exclusion group.

    Args:
        group_id (UUID):
        exclusion_group_id (UUID):
        person_id (UUID):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        ErrorResponse | ExclusionGroupResponse
    """

    return (
        await asyncio_detailed(
            group_id=group_id,
            exclusion_group_id=exclusion_group_id,
            person_id=person_id,
            client=client,
        )
    ).parsed
