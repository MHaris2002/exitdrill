from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    SecretStr,
)


class AccountCreate(BaseModel):
    email: EmailStr

    display_name: str = Field(
        min_length=2,
        max_length=100,
    )

    password: SecretStr = Field(
        min_length=10,
        max_length=128,
    )


class LoginRequest(BaseModel):
    email: EmailStr

    password: SecretStr = Field(
        min_length=1,
        max_length=128,
    )


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: str
    display_name: str
    is_active: bool
