import contextlib
import io
import logging
import os
import shlex
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

import shamash as sh
from tests.worlds import quiet_logging

GOLDEN = Path(__file__).parent / "data" / "export_earth.sh"
ORDER = [
    "tectonics", "refresh", "terrain", "climate", "erosion", "hydrology", "deserts", "networks", "texture",
    "export", "georeference", "qgis-inputs", "qgis", "blender-inputs", "blender",
]


class Build(unittest.TestCase):
    def setUp(self):
        quiet_logging(self)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name) / "earth"
        scope = sh.god.scope()
        scope.__enter__()
        self.addCleanup(scope.__exit__, None, None, None)
        sh.services.Worldloader().load(sh.services.BaseService.default_world_path())
        with contextlib.redirect_stdout(io.StringIO()):
            sh.services.CartographyService().init_project("earth", self.directory, width=720, moon_width=360)
        self.manifest = sh.services.cartography.read_manifest(self.directory)
        self.ran = []
        self.env = {**os.environ, **{variable: sys.executable for variable in sh.services.build.PROGRAMS}}

    def record(self, command, cwd, env):
        self.ran.append((command, cwd, env))

    def service(self, **changes):
        return sh.services.BuildService(run=self.record, env={**self.env, **changes})

    def test_the_steps_are_build_sh_s_in_its_order(self):
        self.assertEqual([name for name, _, _ in self.service().steps()], ORDER)
        self.assertEqual(set(sh.services.build.LAYERS) - set(ORDER), set())

    def test_each_step_announces_itself_and_runs_in_order(self):
        service, called = self.service(), []
        service.steps = lambda incremental=False: [(name, "do " + name, lambda d, n=name: called.append(n)) for name in ORDER]
        logging.disable(logging.NOTSET)
        with self.assertLogs(sh.logger, "INFO") as logs:
            service.build(self.directory, sh.services.build.LAYERS)
        self.assertEqual(called, list(sh.services.build.LAYERS))
        markers = [line.split("INFO:shamash.utils.logger:")[1] for line in logs.output]
        total = len(sh.services.build.LAYERS)
        self.assertEqual(markers, ["[{}/{}] do {}".format(i, total, n) for i, n in enumerate(called, 1)])

    def test_a_whole_build_leaves_out_the_steps_of_other_programs(self):
        service, called = self.service(), []
        service.steps = lambda incremental=False: [(name, "do " + name, lambda d, n=name: called.append(n)) for name in ORDER]
        service.build(self.directory)
        self.assertEqual(called, ORDER[:9])


    def test_an_unknown_step_is_refused_with_the_known_ones(self):
        with self.assertRaisesRegex(ValueError, "no build step paint.*tectonics"):
            self.service().build(self.directory, ["paint"])

    def test_the_export_is_the_one_export_sh_held(self):
        golden = [shlex.split(line) for line in GOLDEN.read_text(encoding="utf-8").splitlines() if line.startswith("inkscape ")]
        commands = sh.services.build.export_commands(self.directory, self.manifest, "inkscape")
        self.assertEqual(commands, golden)

    def test_only_a_map_whose_svg_is_newer_than_its_pngs_is_exported(self):
        later = time.time() + 60
        for png in sh.services.build.service.exported(self.directory, "earth"):
            png.write_bytes(b"")
            os.utime(png, (later, later))
        bodies = {command[1] for command in sh.services.build.export_commands(self.directory, self.manifest, "inkscape")}
        self.assertEqual(bodies, {"earth_moon_1/inkscape/map.svg"})

    def test_the_export_runs_each_command_in_the_project(self):
        self.service().export(self.directory)
        self.assertEqual(len(self.ran), 10)
        self.assertEqual({(cwd, command[0]) for command, cwd, _ in self.ran}, {(self.directory, sys.executable)})

    def test_qgis_waits_for_each_bodys_first_export_then_runs_offscreen(self):
        self.service().qgis(self.directory)
        self.assertEqual(self.ran, [])
        (self.directory / "earth" / "map.png").write_bytes(b"")
        self.service().qgis(self.directory)
        self.assertEqual(
            [command[1:] for command, _, _ in self.ran],
            [["earth/qgis/build_project.py", "--overwrite"]],
        )
        self.assertEqual(self.ran[0][2]["QT_QPA_PLATFORM"], "offscreen")

    def outputs_newer_than_their_inputs(self) -> float:
        inputs = ["blender/scene.json", "blender/build_scene.py"]
        outputs = ["blender/scene.blend"]
        for body_id in ("earth", "earth_moon_1"):
            inputs += [body_id + "/map.png", body_id + "/qgis/project.json", body_id + "/qgis/build_project.py"]
            outputs.append("{0}/qgis/{0}.qgz".format(body_id))
        for path in inputs:
            (self.directory / path).parent.mkdir(exist_ok=True)
            (self.directory / path).write_bytes(b"")
        later = time.time() + 60
        for path in outputs:
            (self.directory / path).write_bytes(b"")
            os.utime(self.directory / path, (later, later))
        return later

    def test_the_layer_build_skips_qgis_and_blender_newer_than_what_they_read(self):
        later = self.outputs_newer_than_their_inputs()
        statistics = self.directory / "earth" / "map.png.aux.xml"
        statistics.write_bytes(b"")
        os.utime(statistics, (later + 60, later + 60))
        self.service().qgis(self.directory, incremental=True)
        self.service().blender(self.directory, incremental=True)
        self.assertEqual(self.ran, [])
        self.service().qgis(self.directory)
        self.service().blender(self.directory)
        self.assertEqual(len(self.ran), 3)

    def test_a_changed_input_rebuilds_them_in_the_layer_build(self):
        later = self.outputs_newer_than_their_inputs()
        os.utime(self.directory / "earth_moon_1" / "inkscape" / "map.svg", (later + 60, later + 60))
        self.service().qgis(self.directory, incremental=True)
        self.service().blender(self.directory, incremental=True)
        self.assertEqual(len(self.ran), 3)

    def test_a_missing_program_is_named_with_its_variable(self):
        service = self.service(PATH="", QGIS_PYTHON="no-such-qgis-python")
        with self.assertRaisesRegex(FileNotFoundError, "QGIS_PYTHON"):
            service.program("QGIS_PYTHON")

    def test_run_logged_logs_each_line_and_fails_on_a_non_zero_exit(self):
        logging.disable(logging.NOTSET)
        with self.assertLogs(sh.logger, "INFO") as logs:
            sh.services.build.run_logged([sys.executable, "-c", "print('one'); print('two')"], self.directory, dict(os.environ))
        self.assertEqual([line.rsplit(":", 1)[1] for line in logs.output], ["one", "two"])
        with self.assertRaises(subprocess.CalledProcessError):
            sh.services.build.run_logged([sys.executable, "-c", "raise SystemExit(3)"], self.directory, dict(os.environ))


if __name__ == "__main__":
    unittest.main()
