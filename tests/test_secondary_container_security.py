"""Offline contract for secondary container entrypoints; not a runtime attestation."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def test_secondary_dockerfiles_use_unprivileged_runtime():
    for name in ("Dockerfile.render", "Dockerfile.mcp"):
        source = (ROOT / name).read_text(encoding="utf-8-sig")
        users = re.findall(r"^USER\s+([^\n]+)", source, re.MULTILINE)
        assert users == ["10001:10001"], name
        assert source.index("USER 10001:10001") < source.index("CMD [")
        assert "useradd --uid 10001 --gid 10001 --create-home" in source
        assert "HOME=/home/appuser" in source


def test_mcp_compose_local_binding_and_security_options():
    import yaml
    config = yaml.safe_load((ROOT / "docker-compose.mcp.yml").read_text(encoding="utf-8-sig"))
    mcp = config["services"]["mcp"]
    assert mcp["user"] == "10001:10001"
    assert mcp["cap_drop"] == ["ALL"]
    assert not mcp.get("cap_add")
    assert "no-new-privileges:true" in mcp["security_opt"]
    assert mcp["ports"] == ["127.0.0.1:8001:8001"]
    assert config["services"]["backend"]["environment"]["BLOCKCHAIN_MCP_URL"] == "http://mcp:8001/mcp"
