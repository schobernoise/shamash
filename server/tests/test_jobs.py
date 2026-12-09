import unittest

import shamash_server as srv

LINES = [
    "2026-12-09 14:00:00,000 - - - - - INFO - [1/2] build the terrain - -",
    "2026-12-09 14:00:00,100 - - - - - DEBUG - read map.yml - -",
    "wrote /p/earth/terrain/dem.png",
    "2026-12-09 14:00:01,000 - - - - - INFO - (3/20) Myr of ranges grown - -",
    "2026-12-09 14:00:02,000 - - - - - ERROR - terrain failed - -",
    "Traceback (most recent call last):",
    '  File "dem.py", line 1',
]


class Events(unittest.TestCase):
    def test_a_quiet_job_leaves_out_debug_and_printed_lines(self):
        events = list(srv.jobs.events(LINES, verbose=False))
        self.assertEqual(
            [e["type"] for e in events], ["step", "progress", "log", "log", "log"]
        )
        self.assertEqual(
            [e["message"] for e in events if e["type"] == "log"],
            ["terrain failed", "Traceback (most recent call last):", '  File "dem.py", line 1'],
        )
        self.assertTrue(all(e.get("level") == "ERROR" for e in events if e["type"] == "log"))
        self.assertEqual(
            events[1], {"type": "progress", "done": 3, "total": 20, "label": "Myr of ranges grown"}
        )

    def test_a_verbose_job_keeps_every_line(self):
        events = list(srv.jobs.events(LINES, verbose=True))
        logs = [(e["level"], e["message"]) for e in events if e["type"] == "log"]
        self.assertIn(("DEBUG", "read map.yml"), logs)
        self.assertIn(("DEBUG", "wrote /p/earth/terrain/dem.png"), logs)
        self.assertEqual(len(events), len(LINES))


if __name__ == "__main__":
    unittest.main()
