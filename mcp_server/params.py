"""Typed, validated tool parameters (they become the JSON Schema the agent sees)."""

from typing import Annotated

from pydantic import Field

Page = Annotated[
    int, Field(ge=1, le=10_000, description="Page number, starting at 1 (номер страницы)")
]
Username = Annotated[
    str, Field(min_length=1, max_length=64, description="Microblog username (имя пользователя)")
]
Text = Annotated[
    str, Field(min_length=1, max_length=280, description="Text, 1-280 characters (текст)")
]
Query = Annotated[
    str,
    Field(min_length=1, max_length=100, description="Search words, 1-100 characters (слова)"),
]
