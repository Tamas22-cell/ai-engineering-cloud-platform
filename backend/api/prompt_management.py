from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, model_validator

from core.dependencies import get_current_user
from core.rbac import require_role
from core.rate_limit import rate_limit
from core.audit import save_audit_event

from agents.prompt_store import (
    register_prompt,
    list_versions,
    activate_version,
    get_active_prompt,
)

router = APIRouter(
    prefix="/prompts",
    tags=["Prompt Management"],
)


class PromptRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    template: str = Field(min_length=1, max_length=20000)


class ActivationRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    version: int = Field(ge=1)


@router.post(
    "/register",
    dependencies=[Depends(rate_limit(10))]
)
async def register(
    data: PromptRequest,
    user=Depends(require_role("admin", "developer")),
):
    try:
        result = await register_prompt(
            str(user.id),
            data.name,
            data.template,
        )
    except ValueError as exc:
        raise HTTPException(400, str(exc))

    await save_audit_event(
        "prompt_version_created", str(user.id)
    )

    return result


@router.get("/versions")
async def versions(
    name: str = Query(min_length=1, max_length=100),
    user=Depends(get_current_user),
):
    return await list_versions(
        str(user.id), name
    )


@router.get("/active")
async def active(
    name: str = Query(min_length=1, max_length=100),
    user=Depends(get_current_user),
):
    result = await get_active_prompt(
        str(user.id), name
    )

    if result is None:
        raise HTTPException(404, "Active prompt not found")

    return result


@router.post(
    "/activate",
    dependencies=[Depends(rate_limit(10))]
)
async def activate(
    data: ActivationRequest,
    user=Depends(require_role("admin", "developer")),
):
    try:
        result = await activate_version(
            str(user.id),
            data.name,
            data.version,
        )
    except ValueError as exc:
        raise HTTPException(404, str(exc))

    await save_audit_event(
        "prompt_version_activated", str(user.id)
    )

    return result

from agents.prompt_ab_testing import compare_prompts
from agents.prompt_versioning import PromptVersion


class CompareRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    version_a: int = Field(ge=1)
    version_b: int = Field(ge=1)
    role: str = Field(min_length=1, max_length=2000)
    task: str = Field(min_length=1, max_length=10000)

    @model_validator(mode="after")
    def validate_comparison(self):
        if self.version_a == self.version_b:
            raise ValueError("Comparison requires distinct prompt versions")
        if not self.role.strip() or not self.task.strip():
            raise ValueError("Role and task must not be blank")
        return self


@router.post(
    "/compare",
    dependencies=[Depends(rate_limit(5))]
)
async def compare(
    data: CompareRequest,
    user=Depends(require_role("admin", "developer")),
):
    rows = await list_versions(str(user.id), data.name)

    versions = {
        row["version"]: PromptVersion(
            name=row["name"],
            version=row["version"],
            template=row["template"],
            checksum=row["checksum"],
            created_at=row["created_at"].isoformat(),
        )
        for row in rows
    }

    if data.version_a not in versions or data.version_b not in versions:
        raise HTTPException(404, "Prompt version not found")

    try:
        result = await compare_prompts(
            versions[data.version_a],
            versions[data.version_b],
            data.role,
            data.task,
        )
    except ValueError as exc:
        raise HTTPException(400, str(exc))

    await save_audit_event(
        "prompt_ab_comparison", str(user.id)
    )

    return result
