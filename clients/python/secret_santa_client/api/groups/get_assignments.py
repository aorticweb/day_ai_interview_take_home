from http import HTTPStatus
from typing import Any
from urllib.parse import quote
from uuid import UUID

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.assignments_response import AssignmentsResponse
from ...models.error_response import ErrorResponse
from ...models.http_validation_error import HTTPValidationError
from ...types import Response


def _get_kwargs(
    group_id: UUID,
    year: int,
) -> dict[str, Any]:

    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/groups/{group_id}/assignments/{year}".format(
            group_id=quote(str(group_id), safe=""),
            year=quote(str(year), safe=""),
        ),
    }

    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> AssignmentsResponse | ErrorResponse | HTTPValidationError | None:
    if response.status_code == 200:
        response_200 = AssignmentsResponse.from_dict(response.json())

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
) -> Response[AssignmentsResponse | ErrorResponse | HTTPValidationError]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    group_id: UUID,
    year: int,
    *,
    client: AuthenticatedClient | Client,
) -> Response[AssignmentsResponse | ErrorResponse | HTTPValidationError]:
    """View a year's draw

    Args:
        group_id (UUID):
        year (int):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AssignmentsResponse | ErrorResponse | HTTPValidationError]
    """

    kwargs = _get_kwargs(
        group_id=group_id,
        year=year,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    group_id: UUID,
    year: int,
    *,
    client: AuthenticatedClient | Client,
) -> AssignmentsResponse | ErrorResponse | HTTPValidationError | None:
    """View a year's draw

    Args:
        group_id (UUID):
        year (int):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AssignmentsResponse | ErrorResponse | HTTPValidationError
    """

    return sync_detailed(
        group_id=group_id,
        year=year,
        client=client,
    ).parsed


async def asyncio_detailed(
    group_id: UUID,
    year: int,
    *,
    client: AuthenticatedClient | Client,
) -> Response[AssignmentsResponse | ErrorResponse | HTTPValidationError]:
    """View a year's draw

    Args:
        group_id (UUID):
        year (int):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AssignmentsResponse | ErrorResponse | HTTPValidationError]
    """

    kwargs = _get_kwargs(
        group_id=group_id,
        year=year,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    group_id: UUID,
    year: int,
    *,
    client: AuthenticatedClient | Client,
) -> AssignmentsResponse | ErrorResponse | HTTPValidationError | None:
    """View a year's draw

    Args:
        group_id (UUID):
        year (int):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AssignmentsResponse | ErrorResponse | HTTPValidationError
    """

    return (
        await asyncio_detailed(
            group_id=group_id,
            year=year,
            client=client,
        )
    ).parsed
