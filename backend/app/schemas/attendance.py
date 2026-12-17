from datetime import datetime
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.bookings import Booking, Id

Rating = Annotated[int, Field(strict=True, ge=1, le=5, description="Оценка от 1 до 5")]


class ManagerBooking(Booking):
    user_id: Id


class ReviewInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    rating: Rating
    comment: str | None = None


class ReviewPatch(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    rating: Rating | None = None
    comment: str | None = None

    @model_validator(mode="after")
    def check_fields(self) -> Self:
        if not self.model_fields_set or ("rating" in self.model_fields_set and self.rating is None):
            raise ValueError("Укажите оценку или комментарий. Оценку нельзя удалить")
        return self


class Review(BaseModel):
    review_id: Id
    booking_id: Id
    rating: Rating
    comment: str | None
    created_at: datetime
