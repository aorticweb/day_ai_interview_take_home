from http import HTTPStatus
from typing import Any
from urllib.parse import quote
from uuid import UUID

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.assignments_response import AssignmentsResponse
from ...models.draw_body import DrawBody
from ...models.error_response import ErrorResponse
from ...types import UNSET, Response, Unset


def _get_kwargs(
    group_id: UUID,
    *,
    body: DrawBody | None | Unset = UNSET,
) -> dict[str, Any]:
    headers: dict[str, Any] = {}

    _kwargs: dict[str, Any] = {
        "method": "post",
        "url": "/groups/{group_id}/assignments".format(
            group_id=quote(str(group_id), safe=""),
        ),
    }

    if isinstance(body, DrawBody):
        _kwargs["json"] = body.to_dict()
    else:
        _kwargs["json"] = body

    headers["Content-Type"] = "application/json"

    _kwargs["headers"] = headers
    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> AssignmentsResponse | ErrorResponse | None:
    if response.status_code == 200:
        response_200 = AssignmentsResponse.from_dict(response.json())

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
) -> Response[AssignmentsResponse | ErrorResponse]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    group_id: UUID,
    *,
    client: AuthenticatedClient | Client,
    body: DrawBody | None | Unset = UNSET,
) -> Response[AssignmentsResponse | ErrorResponse]:
    """Run the draw for a year

     Draw a Secret Santa for every active member (each gives once and
    receives once, never to themselves). Nobody draws someone they were Santa
    for in the previous 2 years, nor anyone from their own exclusion group.
    Re-running replaces the year's previous draw atomically; if the
    constraints make a draw impossible the previous draw is kept and 422
    explains what blocked it.

    Args:
        group_id (UUID):
        body (DrawBody | None | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AssignmentsResponse | ErrorResponse]
    """

    kwargs = _get_kwargs(
        group_id=group_id,
        body=body,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    group_id: UUID,
    *,
    client: AuthenticatedClient | Client,
    body: DrawBody | None | Unset = UNSET,
) -> AssignmentsResponse | ErrorResponse | None:
    """Run the draw for a year

     Draw a Secret Santa for every active member (each gives once and
    receives once, never to themselves). Nobody draws someone they were Santa
    for in the previous 2 years, nor anyone from their own exclusion group.
    Re-running replaces the year's previous draw atomically; if the
    constraints make a draw impossible the previous draw is kept and 422
    explains what blocked it.

    Args:
        group_id (UUID):
        body (DrawBody | None | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AssignmentsResponse | ErrorResponse
    """

    return sync_detailed(
        group_id=group_id,
        client=client,
        body=body,
    ).parsed


async def asyncio_detailed(
    group_id: UUID,
    *,
    client: AuthenticatedClient | Client,
    body: DrawBody | None | Unset = UNSET,
) -> Response[AssignmentsResponse | ErrorResponse]:
    """Run the draw for a year

     Draw a Secret Santa for every active member (each gives once and
    receives once, never to themselves). Nobody draws someone they were Santa
    for in the previous 2 years, nor anyone from their own exclusion group.
    Re-running replaces the year's previous draw atomically; if the
    constraints make a draw impossible the previous draw is kept and 422
    explains what blocked it.

    Args:
        group_id (UUID):
        body (DrawBody | None | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AssignmentsResponse | ErrorResponse]
    """

    kwargs = _get_kwargs(
        group_id=group_id,
        body=body,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    group_id: UUID,
    *,
    client: AuthenticatedClient | Client,
    body: DrawBody | None | Unset = UNSET,
) -> AssignmentsResponse | ErrorResponse | None:
    """Run the draw for a year

     Draw a Secret Santa for every active member (each gives once and
    receives once, never to themselves). Nobody draws someone they were Santa
    for in the previous 2 years, nor anyone from their own exclusion group.
    Re-running replaces the year's previous draw atomically; if the
    constraints make a draw impossible the previous draw is kept and 422
    explains what blocked it.

    Args:
        group_id (UUID):
        body (DrawBody | None | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AssignmentsResponse | ErrorResponse
    """

    return (
        await asyncio_detailed(
            group_id=group_id,
            client=client,
            body=body,
        )
    ).parsed
