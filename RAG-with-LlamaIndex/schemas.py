from pydantic import BaseModel, Field
from typing import List, Optional

class DecisionItem(BaseModel):
    id: str = Field(description="מזהה ייחודי, למשל dec-001")
    title: str = Field(description="כותרת קצרה של ההחלטה")
    summary: str = Field(description="תיאור מפורט של ההחלטה הטכנית")
    tags: List[str] = Field(default_factory=list, description="תגיות קשורות, למשל db, architecture")
    source_file: str = Field(description="שם הקובץ שממנו נשלפה ההחלטה")

class RuleItem(BaseModel):
    id: str = Field(description="מזהה ייחודי, למשל rule-001")
    rule: str = Field(description="תיאור הכלל/ההנחיה")
    scope: str = Field(description="היקף הכלל - ui, backend, testing וכו'")
    notes: Optional[str] = Field(default=None, description="הערות נוספות או חריגים")
    source_file: str = Field(description="שם הקובץ שממנו נשלף הכלל")

class WarningItem(BaseModel):
    id: str = Field(description="מזהה ייחודי, למשל warn-001")
    area: str = Field(description="התחום שבו מזהירים")
    message: str = Field(description="תוכן האזהרה או הנקודה הרגישה")
    severity: str = Field(description="רמת חומרה: low, medium, high")
    source_file: str = Field(description="שם הקובץ שממנו נשלפה האזהרה")

class ExtractedDataSchema(BaseModel):
    decisions: List[DecisionItem] = Field(default_factory=list)
    rules: List[RuleItem] = Field(default_factory=list)
    warnings: List[WarningItem] = Field(default_factory=list)