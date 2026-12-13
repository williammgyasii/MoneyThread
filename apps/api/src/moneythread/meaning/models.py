from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True)
class RowText:
    """A row as the models read it: its bank name, then the words about it ("Uber; Transport; note: …")."""

    id: UUID
    user_id: UUID
    title: str
    details: str
    text_md5: str

    @property
    def text(self) -> str:
        return f"{self.title}; {self.details}" if self.details else self.title
