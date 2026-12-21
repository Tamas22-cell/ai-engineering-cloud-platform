from sqlalchemy import text
from core.database import engine
from agents.schema_mode import allow_runtime_agent_ddl
from agents.prompt_versioning import (
    create_prompt_version,
)


CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS prompt_versions (
    id BIGSERIAL PRIMARY KEY,
    user_id TEXT NOT NULL,
    name TEXT NOT NULL,
    version INTEGER NOT NULL,
    template TEXT NOT NULL,
    checksum VARCHAR(64) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(user_id, name, version)
)
"""


async def initialize_store():
    if not allow_runtime_agent_ddl():
        return
    async with engine.begin() as conn:
        await conn.execute(text(CREATE_TABLE))

        await conn.execute(text("""
            CREATE UNIQUE INDEX IF NOT EXISTS
            idx_prompt_active_version
            ON prompt_versions(user_id, name)
            WHERE is_active = TRUE
        """))


async def register_prompt(user_id, name, template):

    name = name.strip()
    create_prompt_version(name, 1, template)

    await initialize_store()

    async with engine.begin() as conn:

        await conn.execute(
            text("""
                SELECT pg_advisory_xact_lock(
                    hashtext(:user_id),
                    hashtext(:name)
                )
            """),
            {"user_id": user_id, "name": name},
        )

        result = await conn.execute(
            text("""
                SELECT COALESCE(MAX(version), 0) + 1
                FROM prompt_versions
                WHERE user_id = :user_id
                  AND name = :name
            """),
            {"user_id": user_id, "name": name},
        )

        version = result.scalar_one()

        prompt = create_prompt_version(
            name, version, template
        )

        result = await conn.execute(
            text("""
                INSERT INTO prompt_versions
                (user_id, name, version, template,
                 checksum, is_active)
                VALUES
                (:user_id, :name, :version, :template,
                 :checksum, :is_active)
                RETURNING *
            """),
            {
                "user_id": user_id,
                "name": prompt.name,
                "version": prompt.version,
                "template": prompt.template,
                "checksum": prompt.checksum,
                "is_active": version == 1,
            },
        )

        return dict(result.mappings().one())


async def list_versions(user_id, name):

    await initialize_store()

    async with engine.begin() as conn:
        result = await conn.execute(
            text("""
                SELECT *
                FROM prompt_versions
                WHERE user_id = :user_id
                  AND name = :name
                ORDER BY version DESC
            """),
            {"user_id": user_id, "name": name},
        )

        return [
            dict(row)
            for row in result.mappings().all()
        ]


async def activate_version(user_id, name, version):

    await initialize_store()

    async with engine.begin() as conn:

        params = {
            "user_id": user_id,
            "name": name,
            "version": version,
        }

        await conn.execute(
            text("""
                SELECT pg_advisory_xact_lock(
                    hashtext(:user_id),
                    hashtext(:name)
                )
            """),
            params,
        )

        result = await conn.execute(
            text("""
                SELECT id FROM prompt_versions
                WHERE user_id = :user_id
                  AND name = :name
                  AND version = :version
            """),
            params,
        )

        if result.scalar_one_or_none() is None:
            raise ValueError("Prompt version not found")

        await conn.execute(
            text("""
                UPDATE prompt_versions
                SET is_active = FALSE
                WHERE user_id = :user_id
                  AND name = :name
                  AND is_active = TRUE
            """),
            params,
        )

        result = await conn.execute(
            text("""
                UPDATE prompt_versions
                SET is_active = TRUE
                WHERE user_id = :user_id
                  AND name = :name
                  AND version = :version
                RETURNING *
            """),
            params,
        )

        return dict(result.mappings().one())


async def get_active_prompt(user_id, name):

    await initialize_store()

    async with engine.begin() as conn:
        result = await conn.execute(
            text("""
                SELECT * FROM prompt_versions
                WHERE user_id = :user_id
                  AND name = :name
                  AND is_active = TRUE
            """),
            {"user_id": user_id, "name": name},
        )

        row = result.mappings().one_or_none()

        return dict(row) if row else None


async def rollback_prompt(user_id, name, version):

    return await activate_version(
        user_id, name, version
    )
