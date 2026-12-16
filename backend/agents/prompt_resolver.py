from agents.prompt_store import get_active_prompt
from agents.prompt_versioning import (
    PromptVersion,
    create_prompt_version,
    render_prompt,
)


async def resolve_prompt(user_id, name, default_template):

    row = None

    if user_id:
        row = await get_active_prompt(user_id, name)

    if row is None:
        return create_prompt_version(
            name, 1, default_template
        )

    return PromptVersion(
        name=row["name"],
        version=row["version"],
        template=row["template"],
        checksum=row["checksum"],
        created_at=row["created_at"].isoformat(),
    )


async def prepare_agent_prompt(
    user_id,
    name,
    role,
    task,
):
    version = await resolve_prompt(
        user_id,
        name,
        "Role: {role}\nTask: {task}",
    )

    return {
        "prompt": render_prompt(version, role, task),
        "version": version.version,
        "checksum": version.checksum,
    }
