# AI Cloud Monitoring

## Stack
- Prometheus 3.5.0
- Grafana 12.3.0
- Alertmanager 0.28.1

## Local endpoints
- Prometheus: http://127.0.0.1:9090
- Grafana: http://127.0.0.1:3030
- Alertmanager: http://127.0.0.1:9093

## Metrics
- P95 latency
- Request rate
- HTTP 5xx error rate
- Process CPU usage
- Process RAM usage
- Backend availability

## Alerts
- BackendDown
- HighCPU
- HighRAM
- HighP95Latency
- HighHTTPErrorRate

## Start existing installation
docker compose -p ai-cloud-monitoring -f docker-compose.monitoring.yml up -d

## Tests
python -m pytest backend/tests/test_prometheus_metrics.py -v

## Security and limitations
- Authenticated metrics endpoint
- Local monitoring ports
- Persistent Docker volumes
- Automatic Grafana provisioning
- External network, volumes and token configuration required
- External notification delivery not configured
- Alert thresholds require production calibration

## CI monitoring checks
The existing Docker Compose validation job checks monitoring Compose syntax, Prometheus configuration syntax, PromQL rules and Alertmanager configuration with the pinned monitoring images. The `alerts.test.yml` fixtures exercise backend outage timing, healthy traffic, sustained HTTP 5xx and idle traffic. These are synthetic CI tests, not evidence of production alert delivery or threshold calibration. No real metrics token or external notification receiver is needed for these checks.
