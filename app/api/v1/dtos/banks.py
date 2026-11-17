from pydantic import BaseModel, ConfigDict, Field


class BankResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    bank_id: int = Field(serialization_alias="bankId")
    code: int | None
    ispb: str
    name: str
    full_name: str = Field(serialization_alias="fullName")
