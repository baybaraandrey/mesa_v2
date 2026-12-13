import json
import re
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class ConfigurationTests(unittest.TestCase):
    def read(self, relative):
        return (ROOT / relative).read_text(encoding="utf-8")

    def test_no_custom_realtime_sources_or_binaries(self):
        forbidden = {".c", ".cc", ".cpp", ".comp", ".ko", ".so"}
        found = [str(path.relative_to(ROOT)) for path in ROOT.rglob("*")
                 if path.is_file() and path.suffix.lower() in forbidden]
        self.assertEqual([], found)

    def test_simulation_and_machine_share_common_logic(self):
        simulation = self.read("simulation.ini")
        machine = self.read("machine.ini")
        self.assertIn("HALFILE = hal/phc.hal", simulation)
        self.assertIn("HALFILE = hal/phc.hal", machine)
        self.assertNotIn("hm2_eth", simulation)
        self.assertIn("HALFILE = hal/hardware.hal", machine)
        self.assertIn("HALFILE = hal/phc_io_mesa.hal", machine)

    def test_dry_isolation_is_simulation_only(self):
        self.assertIn("sets dry-isolated false", self.read("hal/phc_io_mesa.hal"))
        self.assertIn("sets dry-isolated true", self.read("hal/sim_phc.hal"))
        hal = self.read("hal/phc.hal")
        self.assertIn("net phc-cycle-start <= live-command.and", hal)
        for signal, gate in (("dry-isolated", "dry-safe"), ("live-job", "live-permit"),
                             ("torch-enabled", "live-permit"), ("gui-alive", "live-permit"),
                             ("live-qualified", "live-command"), ("dry-job", "dry-permit"),
                             ("torch-off", "dry-permit")):
            self.assertIn(f"net {signal} => {gate}.in-", hal)

    def test_physical_phc_mapping_is_preserved(self):
        adapter = self.read("hal/phc_io_mesa.hal")
        expected = {
            "phc-cycle-start": "ssr.00.out-00",
            "phc-corner-hold": "ssr.00.out-01",
            "phc-interlock": "ssr.00.out-02",
            "phc-motion-ready-raw": "inmux.00.input-08",
            "phc-error-raw": "inmux.00.input-09",
            "phc-retract-complete-raw": "inmux.00.input-10",
        }
        for signal, pin in expected.items():
            self.assertRegex(adapter, rf"net\s+{re.escape(signal)}[^\n]*{re.escape(pin)}")

    def test_no_z_axis_or_custom_interpreter(self):
        for filename in ("machine.ini", "simulation.ini"):
            text = self.read(filename)
            self.assertIn("COORDINATES = X Y", text)
            self.assertNotIn("AXIS_Z", text)
            self.assertNotIn("JOINT_2", text)
        self.assertFalse(any(path.name.endswith(".py") and "interpreter" in path.name.lower()
                             for path in ROOT.rglob("*")))

    def test_gcode_handshake_and_real_abort_syntax(self):
        normal = [
            "single_contour.ngc", "multiple_contours.ngc", "circles_arcs.ngc",
            "corner_hold.ngc", "feed_override.ngc", "complex_cutting.ngc",
            "runtime_smoke.ngc",
        ]
        for filename in normal:
            text = self.read(f"nc_files/{filename}")
            self.assertIn("M64 P0", text, filename)
            self.assertIn("M66 P0 L3 Q30", text, filename)
            self.assertIn("M66 P0 L0", text, filename)
            self.assertIn("M65 P0", text, filename)
            self.assertIn("M66 P2 L3 Q10", text, filename)
            self.assertRegex(text, r"\(abort,\s*[^)]+\)", filename)

    def test_material_schema(self):
        required = {
            "id", "name", "material", "thickness_mm", "cutting_velocity_mm_min",
            "kerf_width_mm", "recommended_current_a",
            "recommended_arc_voltage_v", "recommended_pierce_height_mm",
            "recommended_cut_height_mm", "recommended_pierce_delay_s", "notes",
        }
        for filename in ("profiles.json", "machine_profiles.json"):
            with self.subTest(filename=filename):
                data = json.loads(self.read("materials/" + filename))
                self.assertEqual(1, data["schema_version"])
                profiles = data["profiles"]
                self.assertTrue(profiles)
                self.assertEqual(len(profiles), len({p["id"] for p in profiles}))
                for profile in profiles:
                    self.assertTrue(required.issubset(profile))
                    self.assertGreater(profile["cutting_velocity_mm_min"], 0)

    def test_ui_has_stable_fixed_operator_allocations(self):
        root = ET.parse(ROOT / "qtvcp/screens/mesav2/mesav2.ui").getroot()
        names = {node.attrib.get("name") for node in root.iter("widget")}
        critical = {
            "btn_estop", "btn_estop_reset", "btn_machine", "btn_home", "btn_load",
            "btn_run", "btn_pause", "btn_abort", "graphics", "gcodeEditor",
            "jogXMinus", "jogXPlus", "jogYMinus", "jogYPlus", "phcArm",
            "manualCornerHold", "clearanceAck",
        }
        self.assertTrue(critical.issubset(names))
        self.assertNotIn("zDRO", names)

    def test_main_screen_uses_native_xy_displays_and_vertical_overrides(self):
        root = ET.parse(ROOT / "qtvcp/screens/mesav2/mesav2.ui")
        widgets = {w.get("name"): w for w in root.iter("widget")}
        for name, cls in (("graphics", "GCodeGraphics"), ("gcodeEditor", "GcodeDisplay"),
                          ("droX", "DROLabel"), ("droY", "DROLabel")):
            self.assertEqual(cls, widgets[name].get("class"))
        self.assertEqual("z", widgets["graphics"].findtext("property[@name='_view']/string"))
        self.assertEqual(["droX", "droY"], [name for name, widget in widgets.items()
                                            if widget.get("class") == "DROLabel"])
        for name, values in (("feedOverride", (0, 120, 100)), ("rapidOverride", (0, 100, 100)),
                             ("jogRate", (100, 6000, 1500))):
            slider = widgets[name]
            self.assertEqual("QSlider", slider.get("class"))
            self.assertEqual("Qt::Vertical", slider.findtext("property[@name='orientation']/enum"))
            self.assertEqual(values, tuple(int(slider.findtext(f"property[@name='{key}']/number"))
                                           for key in ("minimum", "maximum", "value")))
            self.assertIn(name + "Value", widgets)
        self.assertEqual(5, len(widgets["jogIncrement"].findall("item")))

    def test_geometry_reports_pass_when_present(self):
        for size in ("1366x768", "1920x1080"):
            path = ROOT / "screenshots" / f"geometry_{size}.json"
            if path.exists():
                report = json.loads(path.read_text(encoding="utf-8"))
                self.assertTrue(report["pass"], report.get("moved"))
                self.assertEqual({}, report["moved"])
                self.assertEqual(list(map(int, size.split("x"))), report["window"])
                self.assertEqual(72, report["critical_widget_count"])
                self.assertTrue(report["tabs_stable"])
                self.assertTrue(report["displays_registered"])


if __name__ == "__main__":
    unittest.main()
