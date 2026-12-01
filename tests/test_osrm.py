"""OSim automated tests: valid, invalid, boundary and integration cases."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from osrm import analysis, bash_bridge, deadlock, memory, scheduler, storage  # noqa: E402
from osrm.validators import (ValidationError, parse_int_list, validate_banker, validate_disk,  # noqa: E402
                             validate_frames, validate_processes, validate_quantum,
                             validate_reference_string, validate_request)

TEXT_PROCS = [{"pid": "P1", "arrival": 0, "burst": 24}, {"pid": "P2", "arrival": 0, "burst": 3},
              {"pid": "P3", "arrival": 0, "burst": 3}]
REFS = [7, 0, 1, 2, 0, 3, 0, 4, 2, 3, 0, 3, 2, 1, 2, 0, 1, 7, 0, 1]
BELADY = [1, 2, 3, 4, 1, 2, 5, 1, 2, 3, 4, 5]
AV = [3, 3, 2]
MX = [[7, 5, 3], [3, 2, 2], [9, 0, 2], [2, 2, 2], [4, 3, 3]]
AL = [[0, 1, 0], [2, 0, 0], [3, 0, 2], [2, 1, 1], [0, 0, 2]]
DQ = [98, 183, 37, 122, 14, 124, 65, 67]


def proc(pid, a, b, pr=1):
    return {"pid": pid, "arrival": a, "burst": b, "priority": pr}


# ============================== VALID: textbook values ==============================
class TestValidCPU(unittest.TestCase):
    def test_fcfs_average(self):
        self.assertAlmostEqual(scheduler.fcfs(TEXT_PROCS)["avg_waiting"], 17.0)

    def test_sjf_average(self):
        self.assertAlmostEqual(scheduler.sjf(TEXT_PROCS)["avg_waiting"], 3.0)

    def test_rr_average(self):
        self.assertAlmostEqual(scheduler.round_robin(TEXT_PROCS, 4)["avg_waiting"], 17 / 3, places=2)

    def test_srtf_equals_sjf_when_all_arrive_together(self):
        self.assertAlmostEqual(scheduler.srtf(TEXT_PROCS)["avg_waiting"], 3.0)

    def test_priority_lower_number_first(self):
        r = scheduler.priority([proc("A", 0, 5, 3), proc("B", 0, 5, 1), proc("C", 0, 5, 2)])
        self.assertEqual([g[0] for g in r["gantt"]], ["B", "C", "A"])

    def test_srtf_preempts(self):
        r = scheduler.srtf([proc("A", 0, 8), proc("B", 1, 2)])
        self.assertEqual([g[0] for g in r["gantt"]], ["A", "B", "A"])

    def test_turnaround_equals_wait_plus_burst(self):
        for p in scheduler.fcfs(TEXT_PROCS)["processes"]:
            self.assertEqual(p["turnaround"], p["waiting"] + p["burst"])

    def test_response_time_fcfs(self):
        self.assertEqual([p["response"] for p in scheduler.fcfs(TEXT_PROCS)["processes"]], [0, 24, 27])

    def test_run_all_returns_five_algorithms(self):
        self.assertEqual(len(scheduler.run_all(TEXT_PROCS)), 5)

    def test_cpu_utilization_full_when_no_gap(self):
        self.assertAlmostEqual(scheduler.fcfs(TEXT_PROCS)["cpu_utilization"], 100.0)

    def test_gantt_covers_total_burst(self):
        g = scheduler.round_robin(TEXT_PROCS, 4)["gantt"]
        self.assertEqual(sum(e - s for _, s, e in g), 30)


class TestValidMemory(unittest.TestCase):
    def test_paging_three_frames(self):
        self.assertEqual([f(REFS, 3)["faults"] for f in (memory.fifo, memory.lru, memory.opt)], [15, 12, 9])

    def test_paging_four_frames(self):
        self.assertEqual([f(REFS, 4)["faults"] for f in (memory.fifo, memory.lru, memory.opt)], [10, 8, 8])

    def test_opt_is_lower_bound(self):
        for k in range(1, 8):
            o = memory.opt(REFS, k)["faults"]
            self.assertLessEqual(o, memory.fifo(REFS, k)["faults"])
            self.assertLessEqual(o, memory.lru(REFS, k)["faults"])

    def test_belady_anomaly_fifo(self):
        self.assertEqual((memory.fifo(BELADY, 3)["faults"], memory.fifo(BELADY, 4)["faults"]), (9, 10))

    def test_lru_has_no_anomaly(self):
        s = memory.faults_vs_frames(BELADY, 7)["LRU"]
        self.assertTrue(all(b <= a for a, b in zip(s, s[1:])))

    def test_opt_has_no_anomaly(self):
        s = memory.faults_vs_frames(BELADY, 7)["OPT"]
        self.assertTrue(all(b <= a for a, b in zip(s, s[1:])))

    def test_hits_plus_faults_equals_refs(self):
        r = memory.lru(REFS, 3)
        self.assertEqual(r["hits"] + r["faults"], len(REFS))

    def test_trace_length(self):
        self.assertEqual(len(memory.fifo(REFS, 3)["trace"]), len(REFS))

    def test_best_fit_places_all(self):
        r = memory.allocate("best", [100, 500, 200, 300, 600], [212, 417, 112, 426])
        self.assertEqual((r["unplaced"], r["internal_fragmentation"]), (0, 433))

    def test_first_fit_leaves_one(self):
        self.assertEqual(memory.allocate("first", [100, 500, 200, 300, 600], [212, 417, 112, 426])["unplaced"], 1)

    def test_worst_fit_leaves_one(self):
        self.assertEqual(memory.allocate("worst", [100, 500, 200, 300, 600], [212, 417, 112, 426])["unplaced"], 1)

    def test_best_fit_utilisation(self):
        r = memory.allocate("best", [100, 500, 200, 300, 600], [212, 417, 112, 426])
        self.assertAlmostEqual(r["utilisation"], 68.6, places=1)


class TestValidDeadlock(unittest.TestCase):
    def test_safe_sequence(self):
        self.assertEqual(deadlock.is_safe(AV, MX, AL)["sequence"], ["P1", "P3", "P4", "P0", "P2"])

    def test_need_matrix(self):
        self.assertEqual(deadlock.need_matrix(MX, AL)[0], [7, 4, 3])

    def test_safe_request_granted(self):
        self.assertTrue(deadlock.request_resources(AV, MX, AL, 1, [1, 0, 2])["granted"])

    def test_unsafe_request_refused(self):
        av2, al2 = deadlock.grant(AV, AL, 1, [1, 0, 2])
        r = deadlock.request_resources(av2, MX, al2, 0, [0, 2, 0])
        self.assertFalse(r["granted"])
        self.assertIn("UNSAFE", r["reason"])

    def test_request_beyond_available_waits(self):
        av2, al2 = deadlock.grant(AV, AL, 1, [1, 0, 2])
        self.assertIn("not available", deadlock.request_resources(av2, MX, al2, 4, [3, 3, 0])["reason"])

    def test_request_beyond_need_refused(self):
        self.assertIn("maximum", deadlock.request_resources(AV, MX, AL, 1, [9, 9, 9])["reason"])

    def test_unsafe_state_detected(self):
        r = deadlock.is_safe([0, 0, 0], MX, AL)
        self.assertFalse(r["safe"])

    def test_detection_finds_deadlock(self):
        det = deadlock.detect_deadlock([0, 0, 0], [[0, 1, 0], [2, 0, 0], [3, 0, 3], [2, 1, 1], [0, 0, 2]],
                                       [[0, 0, 0], [2, 0, 2], [0, 0, 1], [1, 0, 0], [0, 0, 2]])
        self.assertEqual(det["processes"], ["P1", "P2", "P3", "P4"])

    def test_detection_no_deadlock(self):
        det = deadlock.detect_deadlock([0, 0, 0], [[0, 1, 0], [2, 0, 0], [3, 0, 3], [2, 1, 1], [0, 0, 2]],
                                       [[0, 0, 0], [2, 0, 2], [0, 0, 0], [1, 0, 0], [0, 0, 2]])
        self.assertFalse(det["deadlocked"])


class TestValidDisk(unittest.TestCase):
    def test_textbook_totals(self):
        got = {n: r["total_movement"] for n, r in storage.run_all(DQ, 53, 200).items()}
        self.assertEqual(got, {"FCFS": 640, "SSTF": 236, "SCAN": 331, "C-SCAN": 382, "LOOK": 299, "C-LOOK": 322})

    def test_sstf_service_order(self):
        self.assertEqual(storage.sstf(DQ, 53, 200)["service_order"], [65, 67, 37, 14, 98, 122, 124, 183])

    def test_look_not_worse_than_scan(self):
        self.assertLessEqual(storage.look(DQ, 53, 200)["total_movement"], storage.scan(DQ, 53, 200)["total_movement"])

    def test_clook_not_worse_than_cscan(self):
        self.assertLessEqual(storage.clook(DQ, 53, 200)["total_movement"], storage.cscan(DQ, 53, 200)["total_movement"])

    def test_head_path_starts_at_head(self):
        self.assertEqual(storage.fcfs(DQ, 53, 200)["head_path"][0], 53)


# ===================================== INVALID =====================================
class TestInvalid(unittest.TestCase):
    def test_empty_process_list(self):
        with self.assertRaises(ValidationError):
            scheduler.fcfs([])

    def test_zero_burst(self):
        with self.assertRaises(ValidationError):
            validate_processes([proc("P1", 0, 0)])

    def test_negative_arrival(self):
        with self.assertRaises(ValidationError):
            validate_processes([proc("P1", -1, 3)])

    def test_duplicate_pid(self):
        with self.assertRaises(ValidationError):
            validate_processes([proc("P1", 0, 3), proc("P1", 1, 2)])

    def test_missing_key(self):
        with self.assertRaises(ValidationError):
            validate_processes([{"pid": "P1", "arrival": 0}])

    def test_float_burst_rejected(self):
        with self.assertRaises(ValidationError):
            validate_processes([proc("P1", 0, 2.5)])

    def test_bool_rejected(self):
        with self.assertRaises(ValidationError):
            validate_processes([proc("P1", 0, True)])

    def test_quantum_zero(self):
        with self.assertRaises(ValidationError):
            validate_quantum(0)

    def test_frames_zero(self):
        with self.assertRaises(ValidationError):
            validate_frames(0)

    def test_frames_65(self):
        with self.assertRaises(ValidationError):
            validate_frames(65)

    def test_empty_reference_string(self):
        with self.assertRaises(ValidationError):
            validate_reference_string([])

    def test_negative_page(self):
        with self.assertRaises(ValidationError):
            validate_reference_string([1, -2])

    def test_cylinder_out_of_range(self):
        with self.assertRaises(ValidationError):
            storage.fcfs([250], 53, 200)

    def test_head_out_of_range(self):
        with self.assertRaises(ValidationError):
            validate_disk([10], 200, 200)

    def test_mismatched_matrices(self):
        with self.assertRaises(ValidationError):
            validate_banker([1, 1], [[1, 1]], [[0, 0], [0, 0]])

    def test_allocation_exceeds_max(self):
        with self.assertRaises(ValidationError):
            validate_banker([1], [[2]], [[3]])

    def test_bad_request_length(self):
        with self.assertRaises(ValidationError):
            validate_request([1, 2], 3)

    def test_unknown_process_in_request(self):
        with self.assertRaises(ValidationError):
            deadlock.request_resources(AV, MX, AL, 9, [0, 0, 0])

    def test_parse_non_integer(self):
        with self.assertRaises(ValidationError):
            parse_int_list("1 two 3")

    def test_parse_empty(self):
        with self.assertRaises(ValidationError):
            parse_int_list("   ")

    def test_corrupt_json(self):
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
            fh.write("{ not json")
        try:
            with self.assertRaises(ValidationError):
                analysis.load_dataset(Path(fh.name))
        finally:
            os.unlink(fh.name)

    def test_missing_file(self):
        with self.assertRaises(ValidationError):
            analysis.load_dataset(Path("/no/such/file.json"))

    def test_missing_section(self):
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
            json.dump({"cpu": {}}, fh)
        try:
            with self.assertRaises(ValidationError):
                analysis.load_dataset(Path(fh.name))
        finally:
            os.unlink(fh.name)

    def test_bad_partition_strategy(self):
        with self.assertRaises(ValueError):
            memory.allocate("random", [100], [50])

    def test_zero_size_partition(self):
        with self.assertRaises(ValidationError):
            memory.allocate("best", [0, 100], [50])


# ===================================== BOUNDARY ====================================
class TestBoundary(unittest.TestCase):
    def test_single_process(self):
        for fn in (scheduler.fcfs, scheduler.sjf, scheduler.srtf, scheduler.priority):
            self.assertEqual(fn([proc("P1", 0, 5)])["avg_waiting"], 0)

    def test_idle_gap_at_start(self):
        r = scheduler.fcfs([proc("P1", 3, 2)])
        self.assertEqual(r["gantt"][0], ("IDLE", 0, 3))
        self.assertEqual(r["processes"][0]["waiting"], 0)

    def test_idle_gap_in_middle(self):
        r = scheduler.fcfs([proc("A", 0, 2), proc("B", 10, 2)])
        self.assertIn(("IDLE", 2, 10), r["gantt"])

    def test_idle_gap_srtf_and_rr(self):
        for fn in (scheduler.srtf, lambda p: scheduler.round_robin(p, 3)):
            r = fn([proc("A", 0, 2), proc("B", 10, 2)])
            self.assertIn(("IDLE", 2, 10), r["gantt"])

    def test_quantum_one(self):
        r = scheduler.round_robin([proc("A", 0, 3), proc("B", 0, 2)], 1)
        self.assertEqual([g[0] for g in r["gantt"]], ["A", "B", "A", "B", "A"])

    def test_quantum_larger_than_all_bursts_is_fcfs(self):
        self.assertAlmostEqual(scheduler.round_robin(TEXT_PROCS, 100)["avg_waiting"],
                               scheduler.fcfs(TEXT_PROCS)["avg_waiting"])

    def test_one_frame(self):
        self.assertEqual(memory.fifo([1, 2, 1, 2], 1)["faults"], 4)

    def test_frames_at_least_distinct_pages(self):
        self.assertEqual(memory.lru(REFS, 8)["faults"], len(set(REFS)))

    def test_single_reference(self):
        self.assertEqual(memory.opt([5], 3)["faults"], 1)

    def test_head_at_zero(self):
        # nothing below the head: SCAN has no reason to reverse, so it stops at the last request
        self.assertEqual(storage.scan([10, 20], 0, 100)["total_movement"], 20)
        self.assertEqual(storage.look([10, 20], 0, 100)["total_movement"], 20)

    def test_head_at_last_cylinder(self):
        r = storage.cscan([5, 10], 99, 100)
        self.assertEqual(r["total_movement"], 99 + 10)

    def test_duplicate_disk_requests(self):
        self.assertEqual(storage.fcfs([10, 10, 10], 10, 100)["total_movement"], 0)

    def test_single_disk_request(self):
        self.assertEqual(storage.sstf([60], 50, 100)["total_movement"], 10)

    def test_zero_resource_request(self):
        self.assertTrue(deadlock.request_resources(AV, MX, AL, 1, [0, 0, 0])["granted"])

    def test_partition_exact_fit(self):
        r = memory.allocate("best", [100], [100])
        self.assertEqual(r["internal_fragmentation"], 0)

    def test_process_larger_than_every_partition(self):
        self.assertEqual(memory.allocate("first", [50, 60], [100])["unplaced"], 1)

    def test_priority_ties_broken_by_arrival(self):
        r = scheduler.priority([proc("A", 0, 2, 1), proc("B", 0, 2, 1)])
        self.assertEqual(r["gantt"][0][0], "A")


# ==================================== INTEGRATION ===================================
class TestIntegration(unittest.TestCase):
    def run_main(self, *args, stdin=""):
        return subprocess.run([sys.executable, str(ROOT / "main.py"), *args], input=stdin,
                              capture_output=True, text=True, cwd=ROOT, timeout=120)

    def test_auto_exit_code_zero(self):
        self.assertEqual(self.run_main("--auto").returncode, 0)

    def test_bad_dataset_exit_code_two(self):
        self.assertEqual(self.run_main("--auto", "--data", "does_not_exist.json").returncode, 2)

    def test_eof_on_stdin_exits_cleanly(self):
        self.assertEqual(self.run_main(stdin="").returncode, 0)

    def test_invalid_menu_choice_then_exit(self):
        r = self.run_main(stdin="abc\n9\n")
        self.assertIn("choose a number", r.stdout)
        self.assertEqual(r.returncode, 0)

    def test_bad_manual_entry_then_recovery(self):
        r = self.run_main(stdin="1\nb\n1\n0 0 1\n0 5 1\n\n9\n")
        self.assertIn("burst time must be an integer > 0", r.stdout)
        self.assertIn("FCFS", r.stdout)

    def test_bash_sysinfo(self):
        self.assertIn("OSim host information", bash_bridge.system_info())

    def test_bash_missing_script(self):
        with self.assertRaises(bash_bridge.BashError):
            bash_bridge.run_script("nope.sh")

    def test_bash_log_summary(self):
        with tempfile.NamedTemporaryFile("w", suffix=".log", delete=False) as fh:
            fh.write("2026-01-01 00:00:00 | INFO    | cpu: ok\n2026-01-01 00:00:01 | ERROR   | bash: boom\n")
        try:
            out = bash_bridge.log_summary(Path(fh.name))
            self.assertIn("Total entries : 2", out)
            self.assertIn("ERROR entries : 1", out)
        finally:
            os.unlink(fh.name)

    def test_bash_log_summary_missing_file(self):
        with self.assertRaises(bash_bridge.BashError):
            bash_bridge.log_summary(Path("/no/such.log"))

    def test_full_analysis_matches_report_table(self):
        data = analysis.load_dataset(ROOT / "data" / "sample_input.json")
        comp = analysis.cpu_comparison(data)
        row = {n: round(m["avg_waiting"], 1) for n, m in comp["B: convoy effect"].items()}
        self.assertEqual(row, {"FCFS": 20.6, "SJF": 20.2, "SRTF": 4.4, "RR(q=4)": 7.0, "PRIORITY": 20.6})
        d = {n: round(m["avg_waiting"], 1) for n, m in comp["D: 30 random (mean)"].items()}
        self.assertEqual(d["SRTF"], 16.0)


if __name__ == "__main__":
    unittest.main()
