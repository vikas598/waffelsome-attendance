from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints

from app.models.enums import FaceCheckMode

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Address = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
ShiftName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]


def _six_places(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)


Latitude = Annotated[Decimal, Field(ge=-90, le=90), AfterValidator(_six_places)]
Longitude = Annotated[Decimal, Field(ge=-180, le=180), AfterValidator(_six_places)]
Radius = Annotated[int, Field(gt=0, le=100_000)]
RequiredMinutes = Annotated[int, Field(ge=60, le=1380)]
RedBelowPct = Annotated[int, Field(ge=1, le=99)]


class OutletIn(BaseModel):
    name: Name
    address: Address
    latitude: Latitude
    longitude: Longitude
    radius_m: Radius
    shift_policy_id: int | None = None
    is_active: bool = True
    face_check: FaceCheckMode = FaceCheckMode.OFF


class OutletPatch(BaseModel):
    """Only the fields that are sent are changed. shift_policy_id may be sent as null."""

    name: Name | None = None
    address: Address | None = None
    latitude: Latitude | None = None
    longitude: Longitude | None = None
    radius_m: Radius | None = None
    shift_policy_id: int | None = None
    is_active: bool | None = None
    face_check: FaceCheckMode | None = None


class OutletOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    address: str
    latitude: float
    longitude: float
    radius_m: int
    shift_policy_id: int | None
    is_active: bool
    face_check: FaceCheckMode
    employee_count: int = 0


class ShiftPolicyIn(BaseModel):
    name: ShiftName
    required_minutes: RequiredMinutes
    red_below_pct: RedBelowPct = 75
    is_default: bool = False


class ShiftPolicyPatch(BaseModel):
    name: ShiftName | None = None
    required_minutes: RequiredMinutes | None = None
    red_below_pct: RedBelowPct | None = None
    # A default can only be moved to another policy, never just removed.
    is_default: Literal[True] | None = None


class ShiftPolicyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    required_minutes: int
    red_below_pct: int
    is_default: bool
