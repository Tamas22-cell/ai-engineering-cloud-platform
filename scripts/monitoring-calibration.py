"""Read-only local Prometheus calibration evidence; never changes alert rules."""
import argparse
from datetime import datetime, timezone
import json
import math
import time
from urllib.parse import urlencode
from urllib.request import build_opener, HTTPRedirectHandler, ProxyHandler

BASE = "http://127.0.0.1:9090"
STEP = 60
MAX_BYTES = 4 * 1024 * 1024
MIN_TRAFFIC_RPS = 0.1
MIN_COVERAGE = 0.95
QUERIES = {
    "up": 'min(up{job="ai-engineering-cloud"})',
    "cpu_percent_of_one_core": 'max(rate(process_cpu_seconds_total{job="ai-engineering-cloud"}[5m]) * 100)',
    "ram_bytes": 'max(process_resident_memory_bytes{job="ai-engineering-cloud"})',
    "p95_seconds": 'histogram_quantile(0.95,sum by(le)(rate(ai_cloud_http_request_duration_seconds_bucket{job="ai-engineering-cloud"}[5m])))',
    "error_fraction": '(sum(rate(ai_cloud_http_requests_total{job="ai-engineering-cloud",status=~"5.."}[5m])) or vector(0)) / sum(rate(ai_cloud_http_requests_total{job="ai-engineering-cloud"}[5m]))',
    "requests_per_second": 'sum(rate(ai_cloud_http_requests_total{job="ai-engineering-cloud"}[5m]))',
}
THRESHOLDS = {
    "cpu_percent_of_one_core":80, "ram_bytes":536870912,
    "p95_seconds":1, "error_fraction":0.05,
}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def strict_json(raw):
    def unique_pairs(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate JSON key")
            result[key] = value
        return result

    def reject_constant(value):
        raise ValueError("Invalid JSON number")

    return json.loads(raw, object_pairs_hook=unique_pairs, parse_constant=reject_constant)


def validate_window(start, end):
    if (type(start) is not int or type(end) is not int
            or start < 0 or end < start or (end-start) % STEP
            or end-start > 168*3600):
        raise ValueError("Invalid observation window")


def parse_matrix(payload, start, end):
    validate_window(start, end)
    if not isinstance(payload, dict) or payload.get("status") != "success" or payload.get("warnings") or payload.get("infos"):
        raise ValueError("Incomplete query")
    data = payload.get("data")
    if not isinstance(data, dict) or data.get("resultType") != "matrix":
        raise ValueError("Expected matrix result")
    rows = data.get("result")
    if not isinstance(rows, list) or len(rows) > 1:
        raise ValueError("Expected at most one aggregated series")
    points = {}
    if not rows:
        return points
    if not isinstance(rows[0], dict) or not isinstance(rows[0].get("values"), list):
        raise ValueError("Invalid sample series")
    samples = rows[0]["values"]
    if len(samples) > (end-start)//STEP + 1:
        raise ValueError("Too many samples")
    for sample in samples:
        if not isinstance(sample, list) or len(sample) != 2:
            raise ValueError("Invalid sample shape")
        stamp, raw = sample
        if type(stamp) not in (int,float) or not math.isfinite(stamp) or stamp != int(stamp):
            raise ValueError("Unexpected timestamp")
        stamp = int(stamp)
        if stamp < start or stamp > end or (stamp-start)%STEP or stamp in points:
            raise ValueError("Unexpected or duplicate sample timestamp")
        # Prometheus sample values are JSON strings, including NaN and +/-Inf.
        if not isinstance(raw, str) or not raw or len(raw)>128 or raw != raw.strip():
            raise ValueError("Invalid sample value")
        value = float(raw)
        points[stamp] = value if math.isfinite(value) else None
    return points


def query_range(expression, start, end):
    query = urlencode({"query":expression,"start":start,"end":end,"step":STEP})
    opener = build_opener(ProxyHandler({}), NoRedirect())
    with opener.open(BASE+"/api/v1/query_range?"+query, timeout=15) as response:
        raw = response.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:
        raise ValueError("Response exceeds size limit")
    return parse_matrix(strict_json(raw),start,end)


def valid(key,value):
    return type(value) in (int,float) and math.isfinite(value) and value>=0 and (
        key not in {"up","error_fraction"} or value<=1
    ) and (key!="up" or value in {0,1})


def exceedance_runs(points, threshold):
    """Count consecutive above-threshold samples; never bridge missing data."""
    runs = []
    previous = None
    length = 0
    for stamp, value in sorted(points.items()):
        if value > threshold:
            if length and stamp == previous + STEP:
                length += 1
            else:
                if length:
                    runs.append(length)
                length = 1
        else:
            if length:
                runs.append(length)
            length = 0
        previous = stamp
    if length:
        runs.append(length)
    return {
        "above_threshold_runs": len(runs),
        "longest_consecutive_above_threshold_samples": max(runs, default=0),
    }


def safe_median(values):
    if not values:
        return None
    ordered = sorted(values)
    middle = len(ordered)//2
    if len(ordered)%2:
        return ordered[middle]
    # Nonnegative finite samples: avoid overflow from summing two large values.
    low, high = ordered[middle-1], ordered[middle]
    return low + (high-low)/2


def build_report(series,start,end):
    validate_window(start, end)
    stamps = set(range(start,end+1,STEP))
    total = len(stamps)
    usable = {key:{t:v for t,v in series[key].items() if t in stamps and valid(key,v)} for key in QUERIES}
    healthy = {t for t,v in usable["up"].items() if v==1}
    traffic = {t for t,v in usable["requests_per_second"].items() if v>=MIN_TRAFFIC_RPS}
    metrics = {}
    for key, threshold in THRESHOLDS.items():
        http = key in {"p95_seconds","error_fraction"}
        applicable = healthy & traffic if http else healthy
        points = {t:usable[key][t] for t in applicable if t in usable[key]}
        values = list(points.values())
        coverage = len(values)/len(applicable) if applicable else 0
        enough = len(values)>=100 and coverage>=MIN_COVERAGE and len(healthy)/total>=MIN_COVERAGE
        if http:
            enough = enough and len(healthy & usable["requests_per_second"].keys())/max(1,len(healthy))>=MIN_COVERAGE
        metrics[key] = {
            "current_threshold":threshold, "eligible_samples":len(applicable), "valid_samples":len(values),
            "coverage_fraction":round(coverage,4),
            "p50":safe_median(values),
            "p95":sorted(values)[math.ceil(.95*len(values))-1] if values else None,
            "maximum":max(values) if values else None,
            "samples_above_threshold":sum(v>threshold for v in values),
            **exceedance_runs(points, threshold),
            "review_status":"baseline_available" if enough else "insufficient_evidence",
        }
    return {
        "scope":"local_prometheus_operator_selected_environment",
        "start_utc":datetime.fromtimestamp(start,timezone.utc).isoformat(),
        "end_utc":datetime.fromtimestamp(end,timezone.utc).isoformat(),
        "step_seconds":STEP, "expected_samples":total,
        "up_valid_samples":len(usable["up"]),
        "up_missing_or_invalid_samples":total-len(usable["up"]),
        "up_down_samples":sum(v==0 for v in usable["up"].values()),
        "healthy_samples":len(healthy),
        "healthy_window_fraction":round(len(healthy)/total,4),
        "healthy_low_traffic_samples":sum(t in healthy and v<MIN_TRAFFIC_RPS for t,v in usable["requests_per_second"].items()),
        "healthy_unknown_traffic_samples":len(healthy-usable["requests_per_second"].keys()),
        "min_traffic_rps_for_http_review":MIN_TRAFFIC_RPS,
        "metrics":metrics,"threshold_changes_applied":False,"production_calibration_verified":False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hours",type=int,default=24,choices=range(24,169),metavar="24..168")
    args = parser.parse_args()
    end = int(time.time())//STEP*STEP
    start = end-args.hours*3600
    try:
        series = {key:query_range(expr,start,end) for key,expr in QUERIES.items()}
        report = build_report(series,start,end)
        output = json.dumps(report,indent=2,allow_nan=False)
    except (OSError,ValueError,TypeError,KeyError,OverflowError,AttributeError,RecursionError):
        raise SystemExit("Calibration evidence unavailable: check local Prometheus and query responses. No thresholds changed.") from None
    print(output)


if __name__ == "__main__":
    main()
