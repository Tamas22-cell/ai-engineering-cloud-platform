"""Legacy local bootstrap only; deployed environments use Alembic."""
from core.config import settings


def allow_runtime_agent_ddl():
    # Local Compose previously created these tables lazily. Preserve that
    # workflow; production and other deployed environments must migrate first.
    return settings.environment in {"local", "development", "dev"}
