"""Offline production data-service authentication contract; never print credentials."""
import json
import sys
import unittest
from urllib.parse import unquote, urlsplit


def valid_password(value):
    return (isinstance(value, str) and len(value) >= 32 and len(set(value)) >= 8
            and not any(c.isspace() or not c.isprintable() for c in value)
            and not value.casefold().startswith(("dev-", "change-me", "changeme", "replace-me")))


def validate(config):
    services = config["services"]
    pg = services["postgres"]["environment"]
    redis = services["redis"]["environment"]
    backend = services["backend"]["environment"]
    pg_password = pg["POSTGRES_PASSWORD"]
    redis_password = redis["REDIS_PASSWORD"]
    if not valid_password(pg_password) or not valid_password(redis_password) or pg_password == redis_password:
        raise ValueError("Dedicated data-service passwords required")
    if pg_password == backend.get("SECRET_KEY") or redis_password == backend.get("SECRET_KEY"):
        raise ValueError("Signing key must not be reused")
    db = urlsplit(backend["DATABASE_URL"])
    cache = urlsplit(backend["REDIS_URL"])
    if (db.scheme != "postgresql+asyncpg" or db.hostname != "postgres"
            or db.port not in (None, 5432) or unquote(db.username or "") != pg["POSTGRES_USER"]
            or unquote(db.password or "") != pg_password
            or unquote(db.path) != "/" + pg["POSTGRES_DB"] or db.query or db.fragment):
        raise ValueError("Database URL must match local production service")
    if (cache.scheme != "redis" or cache.hostname != "redis" or cache.port not in (None, 6379)
            or cache.username not in (None, "", "default")
            or unquote(cache.password or "") != redis_password or cache.path not in ("", "/", "/0")
            or cache.query or cache.fragment):
        raise ValueError("Redis URL must match authenticated local production service")
    # Compose JSON may retain escaped dollars for round-tripping the model.
    # Accept only the two exact encodings of the intended shell variable.
    def normalize_expansion(parts):
        if not isinstance(parts, list) or not all(isinstance(part, str) for part in parts):
            raise ValueError("Invalid Redis command structure")
        return [part.replace("$$REDIS_PASSWORD", "$REDIS_PASSWORD") for part in parts]

    command = normalize_expansion(services["redis"]["command"])
    health = normalize_expansion(services["redis"]["healthcheck"]["test"])
    if command != ["sh", "-ec", 'exec redis-server --requirepass "$REDIS_PASSWORD"']:
        raise ValueError("Redis authentication command missing")
    if health != ["CMD-SHELL", 'REDISCLI_AUTH="$REDIS_PASSWORD" redis-cli ping | grep -qx PONG']:
        raise ValueError("Authenticated Redis healthcheck missing")


class AuthContractTests(unittest.TestCase):
    def fixture(self):
        p = "ci-only-pg-0123456789ABCDEFxyz123456"
        r = "ci-only-redis-0123456789ABCDEFxyz123"
        return {"services":{
            "postgres":{"environment":{"POSTGRES_USER":"postgres","POSTGRES_DB":"aiplatform","POSTGRES_PASSWORD":p}},
            "redis":{"environment":{"REDIS_PASSWORD":r},"command":["sh","-ec",'exec redis-server --requirepass "$REDIS_PASSWORD"'],
                     "healthcheck":{"test":["CMD-SHELL",'REDISCLI_AUTH="$REDIS_PASSWORD" redis-cli ping | grep -qx PONG']}},
            "backend":{"environment":{"DATABASE_URL":f"postgresql+asyncpg://postgres:{p}@postgres:5432/aiplatform",
                                      "REDIS_URL":f"redis://:{r}@redis:6379/0","SECRET_KEY":"ci-signing-key-only"}}}}

    def test_valid(self):
        validate(self.fixture())

    def test_weak_passwords(self):
        for name,key in (("postgres","POSTGRES_PASSWORD"),("redis","REDIS_PASSWORD")):
            for value in ("postgres","", "a"*40, " "*40):
                with self.subTest(name=name), self.assertRaises(ValueError):
                    c=self.fixture()
                    c["services"][name]["environment"][key]=value
                    validate(c)

    def test_wrong_database_url(self):
        for value in ("postgresql+asyncpg://postgres:wrong@postgres/aiplatform",
                      "postgresql+asyncpg://postgres:wrong@elsewhere/aiplatform"):
            with self.assertRaises(ValueError):
                c=self.fixture()
                c["services"]["backend"]["environment"]["DATABASE_URL"]=value
                validate(c)

    def test_unauthenticated_redis_rejected(self):
        c=self.fixture()
        c["services"]["backend"]["environment"]["REDIS_URL"]="redis://redis:6379/0"
        with self.assertRaises(ValueError):
            validate(c)

    def test_password_reuse_rejected(self):
        c=self.fixture()
        c["services"]["redis"]["environment"]["REDIS_PASSWORD"]=c["services"]["postgres"]["environment"]["POSTGRES_PASSWORD"]
        with self.assertRaises(ValueError):
            validate(c)

    def test_compose_escaped_dollar_representation(self):
        c = self.fixture()
        service = c["services"]["redis"]
        service["command"] = [part.replace("$REDIS_PASSWORD", "$$REDIS_PASSWORD") for part in service["command"]]
        service["healthcheck"]["test"] = [part.replace("$REDIS_PASSWORD", "$$REDIS_PASSWORD") for part in service["healthcheck"]["test"]]
        validate(c)

    def test_missing_auth_command_rejected(self):
        c=self.fixture()
        c["services"]["redis"]["command"]=["redis-server"]
        with self.assertRaises(ValueError):
            validate(c)

    def test_missing_authenticated_healthcheck_rejected(self):
        c=self.fixture()
        c["services"]["redis"]["healthcheck"]["test"]=["CMD","redis-cli","ping"]
        with self.assertRaises(ValueError):
            validate(c)


if __name__ == "__main__":
    if sys.argv[1:] == ["--rendered"]:
        try:
            validate(json.load(sys.stdin))
        except (ValueError, KeyError, TypeError, AttributeError):
            raise SystemExit("Production Compose authentication contract failed") from None
        print("PRODUCTION COMPOSE AUTH CONTRACT: PASS")
    else:
        unittest.main()
