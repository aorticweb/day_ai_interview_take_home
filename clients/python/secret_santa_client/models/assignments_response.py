from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar
from uuid import UUID

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.assignment_pair import AssignmentPair


T = TypeVar("T", bound="AssignmentsResponse")


@_attrs_define
class AssignmentsResponse:
    """
    Attributes:
        group_id (UUID):
        year (int):
        pairs (list[AssignmentPair]): Who gets a gift for whom; every member appears exactly once
    """

    group_id: UUID
    year: int
    pairs: list[AssignmentPair]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        group_id = str(self.group_id)

        year = self.year

        pairs = []
        for pairs_item_data in self.pairs:
            pairs_item = pairs_item_data.to_dict()
            pairs.append(pairs_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "group_id": group_id,
                "year": year,
                "pairs": pairs,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.assignment_pair import AssignmentPair

        d = dict(src_dict)
        group_id = UUID(d.pop("group_id"))

        year = d.pop("year")

        pairs = []
        _pairs = d.pop("pairs")
        for pairs_item_data in _pairs:
            pairs_item = AssignmentPair.from_dict(pairs_item_data)

            pairs.append(pairs_item)

        assignments_response = cls(
            group_id=group_id,
            year=year,
            pairs=pairs,
        )

        assignments_response.additional_properties = d
        return assignments_response

    @property
    def additional_keys(self) -> list[str]:
        return list(self.additional_properties.keys())

    def __getitem__(self, key: str) -> Any:
        return self.additional_properties[key]

    def __setitem__(self, key: str, value: Any) -> None:
        self.additional_properties[key] = value

    def __delitem__(self, key: str) -> None:
        del self.additional_properties[key]

    def __contains__(self, key: str) -> bool:
        return key in self.additional_properties
