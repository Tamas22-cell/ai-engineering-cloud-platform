import math
from pathlib import Path
import runpy
import unittest

mod = runpy.run_path(str(Path(__file__).with_name("monitoring-calibration.py")))
parse = mod["parse_matrix"]
report = mod["build_report"]


class CalibrationTests(unittest.TestCase):
    def fixture(self):
        stamps = range(0,1440*60+1,60)
        return {key:{t:value for t in stamps} for key,value in {
            "up":1, "cpu_percent_of_one_core":20, "ram_bytes":100000000,
            "p95_seconds":.2, "error_fraction":.01, "requests_per_second":1,
        }.items()}

    def test_baseline_and_threshold_exceedance(self):
        s = self.fixture()
        s["cpu_percent_of_one_core"][0] = 90
        s["up"][60] = 0
        result = report(s,0,1440*60)
        self.assertEqual(result["up_down_samples"],1)
        self.assertEqual(result["metrics"]["cpu_percent_of_one_core"]["samples_above_threshold"],1)
        self.assertEqual(result["metrics"]["cpu_percent_of_one_core"]["p95"],20)
        self.assertTrue(all(x["review_status"]=="baseline_available" for x in result["metrics"].values()))
        self.assertFalse(result["production_calibration_verified"])

    def test_no_traffic_does_not_certify_http_baseline(self):
        s = self.fixture()
        s["requests_per_second"] = {t:0 for t in s["up"]}
        result = report(s,0,1440*60)
        self.assertEqual(result["metrics"]["p95_seconds"]["review_status"],"insufficient_evidence")
        self.assertEqual(result["metrics"]["error_fraction"]["valid_samples"],0)

    def test_missing_and_invalid_data(self):
        s = self.fixture()
        s["up"] = {}
        s["ram_bytes"][0] = math.inf
        result = report(s,0,1440*60)
        self.assertEqual(result["up_missing_or_invalid_samples"],1441)
        self.assertTrue(all(x["review_status"]=="insufficient_evidence" for x in result["metrics"].values()))

    def test_partial_http_traffic_series(self):
        s = self.fixture()
        s["requests_per_second"] = {t:v for t,v in s["requests_per_second"].items() if t<10000}
        result = report(s,0,1440*60)
        self.assertGreater(result["healthy_unknown_traffic_samples"],0)
        self.assertEqual(result["metrics"]["error_fraction"]["review_status"],"insufficient_evidence")

    def test_downtime_does_not_certify_representative_baseline(self):
        s = self.fixture()
        for stamp in list(s["up"])[200:]:
            s["up"][stamp] = 0
        result = report(s,0,1440*60)
        self.assertEqual(result["up_valid_samples"],1441)
        self.assertEqual(result["healthy_samples"],200)
        self.assertTrue(all(x["review_status"]=="insufficient_evidence" for x in result["metrics"].values()))

    def test_exceedance_runs_break_at_missing_down_and_equal_threshold(self):
        s = self.fixture()
        cpu = s["cpu_percent_of_one_core"]
        for stamp in (0,60,120,180,240,300,360,420,480,540):
            cpu[stamp] = 90
        del cpu[120]
        s["up"][240] = 0
        cpu[360] = 80
        result = report(s,0,1440*60)["metrics"]["cpu_percent_of_one_core"]
        self.assertEqual(result["samples_above_threshold"],7)
        self.assertEqual(result["above_threshold_runs"],4)
        self.assertEqual(result["longest_consecutive_above_threshold_samples"],3)

    def test_http_exceedances_do_not_bridge_idle_or_invalid_samples(self):
        s = self.fixture()
        for stamp in (0,60,120,180,240,300):
            s["p95_seconds"][stamp] = 2
        s["requests_per_second"][120] = 0
        s["p95_seconds"][240] = math.nan
        result = report(s,0,1440*60)["metrics"]["p95_seconds"]
        self.assertEqual(result["samples_above_threshold"],4)
        self.assertEqual(result["above_threshold_runs"],3)
        self.assertEqual(result["longest_consecutive_above_threshold_samples"],2)

    def test_no_exceedance_runs(self):
        result = report(self.fixture(),0,1440*60)
        for metric in result["metrics"].values():
            self.assertEqual(metric["above_threshold_runs"],0)
            self.assertEqual(metric["longest_consecutive_above_threshold_samples"],0)

    def test_nan_and_duplicate_timestamp(self):
        payload = {"status":"success","data":{"resultType":"matrix","result":[{"values":[[0,"NaN"],[60,"1"]]}]}}
        self.assertEqual(parse(payload,0,60),{0:None,60:1})
        payload["data"]["result"][0]["values"].append([60,"2"])
        with self.assertRaises(ValueError):
            parse(payload,0,60)

    def test_reject_partial_or_multi_series(self):
        p = {"status":"success","warnings":["partial"],"data":{"resultType":"matrix","result":[]}}
        with self.assertRaises(ValueError):
            parse(p,0,60)
        del p["warnings"]
        p["data"]["result"] = [{"values":[]},{"values":[]}]
        with self.assertRaises(ValueError):
            parse(p,0,60)


    def test_reject_nonstring_sample_values(self):
        for value in (True, False, 1, None, [], {}, " 1", "1 ", ""):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse({"status":"success","data":{"resultType":"matrix","result":[{"values":[[0,value]]}]}},0,60)

    def test_reject_malformed_matrix(self):
        for rows in ({}, "invalid", [None], [{"values":{}}], [{"values":[[0]]}], [{"values":[{"stamp":0}]}]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                parse({"status":"success","data":{"resultType":"matrix","result":rows}},0,60)

    def test_reject_info_annotation(self):
        with self.assertRaises(ValueError):
            parse({"status":"success","infos":["partial aggregation"],"data":{"resultType":"matrix","result":[]}},0,60)

    def test_reject_ambiguous_json(self):
        for raw in ('{"status":"error","status":"success"}','{"value":NaN}','{"value":Infinity}'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                mod["strict_json"](raw)

    def test_reject_invalid_observation_windows(self):
        for start,end in ((60,0),(0,61),(-60,60),(0,169*3600),(False,60),(0,60.0)):
            with self.subTest(start=start,end=end), self.assertRaises(ValueError):
                report({},start,end)

    def test_nonfinite_strings_are_missing_not_zero(self):
        p={"status":"success","data":{"resultType":"matrix","result":[{"values":[[0,"+Inf"],[60,"-Inf"],[120,"NaN"]]}]}}
        self.assertEqual(parse(p,0,120),{0:None,60:None,120:None})

    def test_boolean_measurement_is_not_healthy_evidence(self):
        s=self.fixture()
        s["up"]={t:True for t in s["up"]}
        result=report(s,0,1440*60)
        self.assertEqual(result["healthy_samples"],0)
        self.assertTrue(all(x["review_status"]=="insufficient_evidence" for x in result["metrics"].values()))

    def test_even_sample_median_stays_finite(self):
        s=self.fixture()
        s["ram_bytes"]={0:1e308,60:1e308}
        result=report(s,0,1440*60)
        self.assertEqual(result["metrics"]["ram_bytes"]["p50"],1e308)
        self.assertEqual(result["metrics"]["ram_bytes"]["review_status"],"insufficient_evidence")


if __name__ == "__main__":
    unittest.main()
