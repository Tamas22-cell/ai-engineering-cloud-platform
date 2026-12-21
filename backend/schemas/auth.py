from pydantic import BaseModel, Field, field_validator
from core.security import MAX_TOKEN_LENGTH

class UserRegister(BaseModel):
    email: str = Field(min_length=5, max_length=320)
    password: str = Field(min_length=12, max_length=128)

    @field_validator('email')
    @classmethod
    def validate_email(cls, value: str) -> str:
        value = value.strip().lower()
        if value.count('@') != 1:
            raise ValueError('Invalid email address')
        local, domain = value.split('@')
        if not local or '.' not in domain:
            raise ValueError('Invalid email address')
        return value

class UserResponse(BaseModel):
    id: str
    email: str
    is_active: bool
    role: str
    model_config = {'from_attributes': True}


class UserLogin(BaseModel):
    email: str = Field(min_length=1, max_length=320)
    password: str = Field(min_length=1, max_length=1024)


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str | None = None
    token_type: str = 'bearer'


class RefreshTokenRequest(BaseModel):
    refresh_token: str = Field(min_length=1, max_length=MAX_TOKEN_LENGTH)
