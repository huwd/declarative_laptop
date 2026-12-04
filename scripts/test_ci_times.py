import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "ci_times", Path(__file__).with_name("ci-times.py"))
ci_times = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ci_times)


def step(name, start, end, conclusion="success"):
    return {"name": name, "startedAt": start, "completedAt": end, "conclusion": conclusion}


RUN = {"databaseId": 47417063716, "headBranch": "ci/cachix-open-webui",
       "createdAt": "2026-12-04T20:17:20Z", "status": "completed"}

JOB = {
    "name": "Build system closure (framework-13)",
    "startedAt": "2026-12-04T20:17:36Z",
    "completedAt": "2026-12-04T20:30:10Z",
    "conclusion": "success",
    "steps": [
        step("Import cached packages", "2026-12-04T20:18:18Z", "2026-12-04T20:18:39Z"),
        step("Build NixOS closure", "2026-12-04T20:18:39Z", "2026-12-04T20:24:33Z"),
        step("Push cached packages to Cachix", "2026-12-04T20:24:47Z",
             "2026-12-04T20:24:47Z", conclusion="skipped"),
    ],
}


class Duration(unittest.TestCase):
    def test_seconds_between_start_and_end(self):
        self.assertEqual(ci_times.duration(JOB), 754)

    def test_skipped_step_has_no_duration(self):
        self.assertIsNone(ci_times.duration(JOB["steps"][2]))

    def test_missing_times_have_no_duration(self):
        self.assertIsNone(ci_times.duration({"conclusion": "success"}))


class Fmt(unittest.TestCase):
    def test_minutes_and_padded_seconds(self):
        self.assertEqual(ci_times.fmt(354), "5:54")
        self.assertEqual(ci_times.fmt(5), "0:05")

    def test_none_is_a_dash(self):
        self.assertEqual(ci_times.fmt(None), "-")


class JobRow(unittest.TestCase):
    def test_row_holds_job_and_step_durations(self):
        row = ci_times.job_row(RUN, JOB)
        self.assertEqual(row["Job"], "12:34")
        self.assertEqual(row["Import"], "0:21")
        self.assertEqual(row["Build"], "5:54")
        self.assertEqual(row["date"], "2026-12-04 20:17")

    def test_skipped_and_absent_steps_are_dashes(self):
        row = ci_times.job_row(RUN, JOB)
        self.assertEqual(row["Push"], "-")
        self.assertEqual(row["vulnix"], "-")

    def test_table_aligns_columns(self):
        lines = ci_times.table([ci_times.job_row(RUN, JOB)]).splitlines()
        self.assertEqual(len(lines), 3)
        self.assertEqual(len(lines[1]), len(lines[2]))
        self.assertTrue(lines[0].startswith("date"))


if __name__ == "__main__":
    unittest.main()
