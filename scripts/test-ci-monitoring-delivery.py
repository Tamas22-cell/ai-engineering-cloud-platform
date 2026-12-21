"""Exercise actual monitoring delivery with disposable, network-isolated containers."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = r'''
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from uuid import uuid4

state = Path("/fixture")
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics" or self.headers.get("Authorization") != "Bearer ci-monitoring-fixture":
            self.send_error(403)
            return
        if (state / "outage").exists():
            (state / "outage-observed").touch()
            self.send_error(503)
            return
        (state / "healthy-observed").touch()
        body = b"# TYPE ci_fixture_metric gauge\nci_fixture_metric 1\n"
        self.send_response(200)
        self.send_header("Content-Type","text/plain; version=0.0.4")
        self.send_header("Content-Length",str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        if self.path != "/alerts":
            self.send_error(404)
            return
        n = int(self.headers.get("Content-Length","0"))
        if not 0 < n <= 65536:
            self.send_error(400)
            return
        data = json.loads(self.rfile.read(n))
        path = state / ("notification-" + uuid4().hex)
        path.with_suffix(".tmp").write_text(json.dumps(data))
        path.with_suffix(".tmp").replace(path.with_suffix(".json"))
        self.send_response(200)
        self.end_headers()

ThreadingHTTPServer(("0.0.0.0",8080),Handler).serve_forever()
'''


def docker(*args, check=True, timeout=90):
    return subprocess.run(["docker",*args],check=check,timeout=timeout,
                          text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT).stdout


def wait_for(predicate, seconds, description):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        result = predicate()
        if result:
            return result
        time.sleep(1)
    raise RuntimeError("Timed out: " + description)


def main():
    if os.getenv("GITHUB_ACTIONS") != "true" or os.getenv("CI_MONITORING_DRILL") != "disposable-containers-only":
        raise RuntimeError("Refusing to run outside explicitly opted-in GitHub Actions")
    if os.getenv("DOCKER_HOST"):
        raise RuntimeError("Refusing non-default Docker endpoint")
    endpoint = docker("context","inspect","--format","{{.Endpoints.docker.Host}}").strip()
    if endpoint != "unix:///var/run/docker.sock":
        raise RuntimeError("Expected local CI Docker socket")
    suffix = "ci-alert-" + uuid4().hex
    network = suffix
    fixture, alertmanager, prometheus = [suffix+"-"+name for name in ("fixture","am","prom")]
    images = ["python:3.12-alpine","prom/alertmanager:v0.28.1","prom/prometheus:v3.5.0"]
    # Pull before making the isolated network. No production container names,
    # credentials, ports, volumes or configured external receivers are reused.
    for image in images:
        docker("pull",image,timeout=120)
    with tempfile.TemporaryDirectory(prefix=suffix) as directory:
        folder = Path(directory)
        folder.chmod(0o755)
        (folder/"fixture.py").write_text(FIXTURE)
        (folder/"token").write_text("ci-monitoring-fixture")
        config = (ROOT/"monitoring/prometheus/prometheus.yml").read_text(encoding="utf-8-sig")
        for old,new in [("host.docker.internal:8000","fixture:8080"),("ai-cloud-alertmanager:9093","alertmanager:9093"),("15s","2s")]:
            assert old in config
            config = config.replace(old,new)
        (folder/"prometheus.yml").write_text(config)
        # Keep the actual alert rules, including their hold periods, unchanged.
        # Exercise the actual opt-in routing and secret-file configuration.
        # Only test grouping durations and the isolated HTTP destination differ.
        alert_config = (ROOT/"monitoring/alertmanager/alertmanager.webhook.yml").read_text(encoding="utf-8")
        alert_config = alert_config.replace("group_wait: 10s","group_wait: 2s").replace("group_interval: 1m","group_interval: 2s")
        (folder/"alertmanager.yml").write_text(alert_config)
        (folder/"webhook-url").write_text("http://fixture:8080/alerts")
        def notifications(status):
            for path in folder.glob("notification-*.json"):
                body = json.loads(path.read_text())
                if body.get("receiver") != "external-webhook" or body.get("status") != status:
                    continue
                for item in body.get("alerts",[]):
                    labels = item.get("labels",{})
                    if item.get("status")==status and labels.get("alertname")=="BackendDown" and labels.get("job")=="ai-engineering-cloud" and labels.get("severity")=="critical" and labels.get("instance")=="fixture:8080":
                        return item
            return None

        def query_up():
            raw = docker("exec",fixture,"python","-c","import urllib.request; print(urllib.request.urlopen('http://prometheus:9090/api/v1/query?query=up',timeout=2).read().decode())",check=False,timeout=10)
            try:
                result = json.loads(raw)["data"]["result"]
                return next(float(row["value"][1]) for row in result if row["metric"].get("job")=="ai-engineering-cloud")
            except (ValueError,KeyError,StopIteration):
                return None

        try:
            docker("network","create","--internal",network)
            docker("run","-d","--name",fixture,"--network",network,"--network-alias","fixture","-v",f"{folder}:/fixture",images[0],"python","/fixture/fixture.py")
            docker("run","-d","--name",alertmanager,"--network",network,"--network-alias","alertmanager","-v",f"{folder/'alertmanager.yml'}:/etc/alertmanager/alertmanager.yml:ro","-v",f"{folder/'webhook-url'}:/run/secrets/alertmanager_webhook_url:ro",images[1],"--config.file=/etc/alertmanager/alertmanager.yml","--cluster.listen-address=")
            docker("run","-d","--name",prometheus,"--network",network,"--network-alias","prometheus","-v",f"{folder/'prometheus.yml'}:/etc/prometheus/prometheus.yml:ro","-v",f"{ROOT/'monitoring/prometheus/alerts.yml'}:/etc/prometheus/alerts.yml:ro","-v",f"{folder/'token'}:/run/secrets/prometheus_token:ro",images[2],"--config.file=/etc/prometheus/prometheus.yml")
            wait_for(lambda: (folder/"healthy-observed").exists() and query_up()==1,45,"authenticated healthy metrics scrape")
            assert notifications("firing") is None
            started = time.monotonic()
            (folder/"outage").touch()
            wait_for(lambda: (folder/"outage-observed").exists() and query_up()==0,30,"failed scrape")
            wait_for(lambda: notifications("firing"),100,"BackendDown firing webhook")
            firing_seconds = round(time.monotonic()-started,3)
            assert firing_seconds >= 59, "Alert fired before configured hold period"
            started = time.monotonic()
            (folder/"outage").unlink()
            wait_for(lambda: query_up()==1,30,"healthy scrape after recovery")
            wait_for(lambda: notifications("resolved"),90,"BackendDown resolved webhook")
            resolved_seconds = round(time.monotonic()-started,3)
            report = {"status":"passed","scope":"isolated_ci_network","authenticated_scrape":True,"actual_backend_down_rule":True,"opt_in_webhook_config":True,"firing_webhook_received":True,"resolved_webhook_received":True,"outage_to_firing_seconds":firing_seconds,"recovery_to_resolved_seconds":resolved_seconds,"external_delivery_verified":False,"production_thresholds_calibrated":False}
            Path("monitoring-delivery-results.json").write_text(json.dumps(report,indent=2))
            print(json.dumps(report,indent=2))
        except BaseException:
            for name in (fixture,alertmanager,prometheus):
                print(docker("logs","--tail","30",name,check=False,timeout=10))
            raise
        finally:
            for name in (prometheus,alertmanager,fixture):
                docker("rm","-f","-v",name,check=False,timeout=30)
            docker("network","rm",network,check=False,timeout=30)


if __name__ == "__main__":
    main()
