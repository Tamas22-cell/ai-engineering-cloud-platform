"""Offline contract check for rendered production Compose configuration."""
import json
import sys
import unittest


def validate(config):
    services = config["services"]
    for name in ("postgres", "redis", "backend"):
        service = services[name]
        if service.get("network_mode") == "host":
            raise ValueError(f"{name}: host networking forbidden")
        if service.get("privileged", False) or service.get("publish_all_ports", False):
            raise ValueError(f"{name}: privileged or unrestricted publishing forbidden")
    for name in ("postgres", "redis"):
        if services[name].get("ports"):
            raise ValueError(f"{name}: published host ports forbidden")
    if services["backend"].get("user") != "10001:10001":
        raise ValueError("Backend must run as UID/GID 10001")
    backend = services["backend"]
    if "ALL" not in (backend.get("cap_drop") or []) or backend.get("cap_add"):
        raise ValueError("Backend must drop all capabilities without adding any")
    if not any(option in ("no-new-privileges:true", "no-new-privileges=true") for option in (backend.get("security_opt") or [])):
        raise ValueError("Backend must forbid privilege escalation")
    ports = backend.get("ports")
    if not isinstance(ports, list) or len(ports) != 1:
        raise ValueError("Expected exactly one backend host port")
    port = ports[0]
    if (port.get("host_ip") != "127.0.0.1" or str(port.get("published")) != "8000"
            or port.get("target") != 8000 or port.get("protocol", "tcp") != "tcp"):
        raise ValueError("Backend must publish TCP port 8000 on IPv4 loopback only")


class NetworkContractTests(unittest.TestCase):
    def fixture(self):
        return {"services": {"postgres": {}, "redis": {},
                "backend": {"user": "10001:10001", "cap_drop": ["ALL"], "security_opt": ["no-new-privileges:true"], "ports": [{"host_ip":"127.0.0.1", "published":"8000", "target":8000, "protocol":"tcp"}]}}}

    def test_safe_configuration(self):
        validate(self.fixture())

    def test_root_backend_rejected(self):
        for user in ("0:0", "root", None):
            with self.subTest(user=user), self.assertRaises(ValueError):
                config = self.fixture()
                config["services"]["backend"]["user"] = user
                validate(config)

    def test_backend_security_options_required(self):
        for key, value in (("cap_drop", []), ("cap_add", ["NET_ADMIN"]), ("security_opt", [])):
            with self.subTest(key=key), self.assertRaises(ValueError):
                config = self.fixture()
                config["services"]["backend"][key] = value
                validate(config)

    def test_data_service_ports_rejected(self):
        for name in ("postgres", "redis"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                config = self.fixture()
                config["services"][name]["ports"] = [{"target":5432}]
                validate(config)

    def test_public_and_unspecified_backend_bind_rejected(self):
        for host in ("0.0.0.0", "::", "::1", None):
            with self.subTest(host=host), self.assertRaises(ValueError):
                config = self.fixture()
                config["services"]["backend"]["ports"][0]["host_ip"] = host
                validate(config)

    def test_additional_backend_port_rejected(self):
        config = self.fixture()
        config["services"]["backend"]["ports"].append({"target":8001})
        with self.assertRaises(ValueError):
            validate(config)

    def test_wrong_protocol_or_target_rejected(self):
        for key, value in (("protocol","udp"), ("target",8001), ("published","9000")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                config = self.fixture()
                config["services"]["backend"]["ports"][0][key] = value
                validate(config)

    def test_host_network_and_publish_all_rejected(self):
        for name in ("postgres","redis","backend"):
            for key, value in (("network_mode","host"), ("publish_all_ports",True), ("privileged",True)):
                with self.subTest(name=name,key=key), self.assertRaises(ValueError):
                    config = self.fixture()
                    config["services"][name][key] = value
                    validate(config)


if __name__ == "__main__":
    if sys.argv[1:] == ["--rendered"]:
        try:
            validate(json.load(sys.stdin))
        except (ValueError, KeyError, TypeError, AttributeError):
            raise SystemExit("Production Compose network contract failed") from None
        print("PRODUCTION COMPOSE NETWORK CONTRACT: PASS")
    else:
        unittest.main()
