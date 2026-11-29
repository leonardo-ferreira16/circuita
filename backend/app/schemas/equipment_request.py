from datetime import datetime
from typing import Optional

from sqlmodel import SQLModel

from app.models.enums import EquipmentRequestStatus, EquipmentLocation


class EquipmentRequestCreate(SQLModel):
    equipment_id: int
    requested_quantity: int = 1
    justification: str


class EquipmentRequestRead(SQLModel):
    id: int
    equipment_id: int

    requested_by_user_id: int
    requested_by_user_name: Optional[str]

    validated_by_user_id: Optional[int]
    validated_by_user_name: Optional[str]
    validated_at: Optional[datetime] = None
    validation_justification: Optional[str] = None

    withdrawn_by_user_id: Optional[int]
    withdrawn_by_user_name: Optional[str]
    withdrawn_at: Optional[datetime]

    requested_quantity: int
    location: EquipmentLocation

    requested_area: str
    justification: str
    status: EquipmentRequestStatus

    created_at: datetime
    updated_at: datetime


class EquipmentRequestValidate(SQLModel):
    status: EquipmentRequestStatus
    justification: Optional[str] = None


class AuditLogRead(SQLModel):
    id: int
    entity_type: str
    entity_id: int
    action: str
    from_status: Optional[str] = None
    to_status: str
    user_id: int
    user_name: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime
