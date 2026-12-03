from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from ..db.transactions import transaction
from ..domain.entities import User
from ..repositories.users import UserRepository


@dataclass(frozen=True)
class ProfileChanges:
    values: Mapping[str, object]


class ProfileService:
    def __init__(self, users: UserRepository, connection=None) -> None:
        self.users = users
        self.connection = connection

    def update(self, user_id: int, changes: ProfileChanges) -> User:
        if self.connection is None:
            return self.users.update_fields(user_id, changes.values)
        with transaction(self.connection):
            return self.users.update_fields(user_id, changes.values)
