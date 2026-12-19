"""Offline routing cards. No HAL, network or controller imports."""

from dataclasses import dataclass
from html import escape
import re


@dataclass(frozen=True)
class Route:
    name: str
    connector: str
    pins: str
    endpoint: str
    net: str
    device: str
    stages: str
    detail: str
    aliases: str = ""
    output: bool = True

    def terminals(self):
        return re.findall(r"\d+", self.pins)

    @property
    def host(self):
        return "hm2_7i97.0." + self.endpoint if self.endpoint else ""

    def trace(self):
        fields = [self.device, self.connector + "   " + self.pins, self.host, self.net]
        return [
            x
            for x in (
                (self.stages.split("|") + fields[::-1]) if self.output else fields + self.stages.split("|")
            )
            if x
        ]

    def source(self):
        page = {"TB1": 13, "TB3": 15, "TB4": 16, "TB5": 17}.get(self.connector)
        refs = [
            "machine.ini • [MESA] BOARD = 7i97 • hm2_eth",
            "hal/motion.hal → hal/hardware.hal → hal/phc.hal → hal/phc_io_mesa.hal → hal/postgui.hal",
        ]
        if page:
            refs.append(f"Mesa 7I97T V1.2 PDF p. {page} • {self.connector} connector table")
        if self.connector == "TB5":
            refs.append("Sensor PHC 806150 r1 pp. 29–32 • CNC DB25 • SW6 p. 41")
        if self.connector in ("TB1", "TB3"):
            refs.append("Burny MAN-13448-0 rev AA • drawing CO-90314 sheet 5 • retrofit plan only")
        return "<br>".join(refs)

    def article(self, translate=str):
        rows = "".join(
            f'<tr><td style="color:#63e2e1">{i:02}</td><td>{escape(translate(step))}</td></tr>'
            for i, step in enumerate(self.trace(), 1)
        )
        commands = [f"halcmd show sig {self.net}"] if self.net else []
        if self.host:
            commands.append("halcmd show pin " + self.host)
        if self.aliases.startswith("M65"):
            bit = self.aliases[5]
            commands.insert(0, "halcmd show pin motion.digital-out-0" + bit)
            commands.insert(1, "halcmd show sig " + self.stages.split("|")[2])
        warning = translate(
            "Configured / planned • cabinet continuity and electrical state unverified."
        )
        note = translate(
            "HAL Show → Watch → Pins / Signals. Compare upstream and final states. "
            "The display can miss short pulses. A software bit cannot prove terminal voltage, "
            "relay position or torch state. On a mismatch stop work and follow site isolation procedures. "
            "Never force a pin, bridge protection or test by firing."
        )
        return (
            f"<h2>{escape(translate(self.name))}</h2><p>{translate(self.detail)}</p>"
            f'<p style="color:#ffb347">{warning}</p>'
            f'<table cellspacing="4">{rows}</table>'
            f"<h3>{translate('Observe only')}</h3>{note}"
            f"<pre>{chr(10).join(commands)}</pre><p>{self.source()}</p>"
        )


POLICY = (
    "<p>P is a logical motion channel. M64 sets it and M65 clears it immediately on receipt "
    "by motion. M62 and M63 synchronize with the next motion. The abort hook "
    "nc_files/phc_on_abort.ngc also clears P0 and P1. M66 reads separate inputs.</p>"
)
P0 = (
    "<b>M65 P0 drops the CycleStart request to OUT0, TB5 13− / 14+.</b> "
    "During a live cut it removes the sustained output. Retraction can still be pending. "
    "If the request remains high, check which block actually executed and whether a later M64 set it. "
    "A continuing physical signal with a low software output needs electrical investigation."
    "<pre>Request   qualified live start   OUT0\n0         either                 0\n1         no                     0\n1         yes                    1</pre>"
    "RESET / ARM needs a fresh press while idle, clear and permitted. Torch mode freezes at arm. "
    "A new rising request needs Ready low, Error clear, no pending cycle or recovery, armed permission, "
    "Interlock, valid reference and no latched fault. The cycle latch then permits continuation while "
    "requested. Pause, Error or lost permission blocks it. live-command also requires live-job, "
    "torch-enabled and gui-alive (1.5 s watchdog). Dry Ready cannot sustain OUT0. "
    "The CycleStart LED reads mesav2.status-cycle-start. Waits are 30 s for Ready and 10 s for return. "
    "Loss of Ready, timeout, invalid start or mode fault can latch a fault, disarm and abort. "
    "A cut never resumes on its own. See Motion Ready and Retract Complete." + POLICY
)
P1 = (
    "<b>M65 P1 clears only the program request for CornerHold, OUT1, TB5 15− / 16+.</b> "
    "MANUAL CORNER HOLD or the automatic latch can keep it on during a valid live cut."
    "<pre>Valid cut   P1   GUI   Auto   OUT1\n0           *    *     *      0\n1           0    0     0      0\n1           1    *     *      1\n1           0    1     *      1\n1           0    0     1      1</pre>"
    "Valid requires phc-cycle-start, phc-ready-established and a valid speed reference. "
    "mesav2.manual-corner-hold drives phc-gui-manual-corner-request. Automatic hold compares "
    "motion.current-vel to phc-reference-velocity (material or nominal feed ÷ 60). "
    "Below 90% sets phc-auto-corner-hold. Above 95% for 100 ms releases it. "
    "Invalid cut resets the automatic latch. Override changes actual speed. "
    "Compare Auto hold, the manual toggle and mesav2.status-corner-hold. "
    "M66 P1 is Error input, independent of this output." + POLICY
)


def routes():
    yield Route(
        "CycleStart • M65 P0",
        "TB5",
        "13− 14+",
        "ssr.00.out-00",
        "phc-cycle-start",
        "CNC DB25 11+ 23− • PHC Cycle Start",
        "M64 P0 / M65 P0|motion.digital-out-00|phc-cycle-start-request|phc-request-rising → phc-fresh-start-pulse|phc-cycle-active → phc-command-window|phc-logical-start + live-qualified|live-command.and",
        P0,
        "M65 P0 M64 P0 OUT0 Cycle Start RESET ARM",
    )
    yield Route(
        "CornerHold • M65 P1",
        "TB5",
        "15− 16+",
        "ssr.00.out-01",
        "phc-corner-hold",
        "CNC DB25 10+ 22− • PHC Auto Disable",
        "M64 P1 / M65 P1|motion.digital-out-01|phc-manual-corner-request|OR phc-gui-manual-corner-request|phc-manual-hold-any.out|OR automatic • phc-auto-corner-hold|Both gated by phc-valid-cut-condition|phc-corner-hold-any.out",
        P1,
        "M65 P1 M64 P1 OUT1 Manual Corner Hold",
    )
    yield Route(
        "Interlock • PHC permission",
        "TB5",
        "17− 18+",
        "ssr.00.out-02",
        "phc-interlock",
        "PHC DB25 14 / 1 • contact design unknown",
        "POWER → motion.motion-enabled|machine-enabled AND phc-communication-ok|phc-operating-permission.out",
        "OUT2 requires Machine ON and healthy Mesa communication. Non-inverted like OUT0 and OUT1. "
        "Ordinary process trips leave permission available for powered retraction. "
        "mesav2.status-interlock indicates the command. No verified contact feedback. "
        "Required contact isolation and wiring unresolved.",
        "OUT2",
    )
    for n, pins, db, name, net, steps, detail in (
        (
            8,
            "1 • COM 3",
            "17+ 4−",
            "Motion Ready",
            "phc-motion-ready-raw",
            "mesav2.status-motion-ready • raw LED|phc-ready-valid.out → phc-motion-ready-valid|ready-select.or → job-ready|motion.digital-in-00 • M66 P0",
            "TB5 pin 1 goes to the raw Motion Ready LED. A high before a new request blocks the start. "
            "For a live cut it must rise with CycleStart present within 30 s. job-ready sets phc-ready-established. "
            "Ready loss during live cutting faults the cycle. In isolated dry mode dry-ready supplies the job input.",
        ),
        (
            9,
            "2 • COM 3",
            "15+ 2−",
            "Error",
            "phc-error-raw",
            "mesav2.status-error • Error LED|motion.digital-in-01 • M66 P1|phc-fault-or-1 → phc-fault-latched",
            "High indicates PHC Error. It inhibits arm, removes the cycle and can latch fault and abort. "
            "Clearing the input alone cannot restart. Check SW6 reporting scope against documentation.",
        ),
        (
            10,
            "4 • COM 6",
            "16+ 3−",
            "Retract Complete",
            "phc-retract-complete-raw",
            "mesav2.status-retract-complete • raw LED|live-return → job-retracted|phc-retract-low-seen → phc-valid-retract|phc-retract-confirmed → motion.digital-in-02",
            "M66 P2 waits up to 10 s. After request removal, pending return needs low then fresh high. "
            "An early high alone is insufficient. Confirmation latches until arm, fresh start or torch acceptance. "
            "Dry return is separate. Unresolved clearance inhibits motion. TORCH CLEAR ACKNOWLEDGE requires "
            "idle, request low, recovery pending and Interlock. Follow the clearance procedure.",
        ),
    ):
        yield Route(
            name,
            "TB5",
            pins,
            f"inmux.00.input-{n:02}",
            net,
            f"PHC DB25 {db} • {name}",
            steps,
            detail
            + " Direct active high. InMux address/data firmware lines do not identify individual field wires.",
            f"IN{n}",
            False,
        )
    for j, axis in enumerate("xy"):
        tag = axis.upper()
        for pos in (0, 1):
            n = j * 2 + pos
            switch = "positive limit" if pos else "home / negative limit"
            yield Route(
                f"{tag} {switch}",
                "TB4",
                f"{j * 3 + 1 + pos} • COM {j * 3 + 3}",
                f"inmux.00.input-{n:02}-not",
                axis + ("-pos-limit" if pos else "-home-neg-limit"),
                f"{tag} NC switch • proposed",
                f"joint.{j}."
                + ("pos-lim-sw-in" if pos else f"neg-lim-sw-in + joint.{j}.home-sw-in")
                + "|HOME ALL / HOMED • limit diagnostics",
                "Inverted NC input. Active limits restrict travel. HOME_IGNORE_LIMITS is YES. "
                + (
                    f"During homing {axis}-home-pos-limit-gate also drives joint.{j}.amp-fault-in."
                    if pos
                    else "Shared home and limit input. Negative search and latch. No index homing."
                ),
                f"IN{n}",
                False,
            )
        yield Route(
            f"{tag} drive reference",
            "TB3",
            f"{4 * j + 4} • GND {4 * j + 3}",
            f"pwmgen.{j:02}.value",
            f"joint-{j}-output",
            f"{tag} CMC drive J1 4/5 planned",
            f"Program / JOG → joint.{j}.motor-pos-cmd|joint-{j}-pos-cmd → pid.{axis}.command|pid.{axis}.output",
            "PID compares command and encoder feedback. 75 kHz PWM, offset mode, dither, scale 10. "
            "The displayed command cannot confirm voltage or actual direction.",
            f"AOUT{j} PWM{j}",
        )
        yield Route(
            f"{tag} enable",
            "TB3",
            f"{4 * j + 1}− {4 * j + 2}+",
            f"pwmgen.{j:02}.enable",
            f"joint-{j}-enable",
            "Grouped ENA • drive circuit unknown",
            f"POWER / joint enable|joint.{j}.amp-enable-out",
            f"Also enables pid.{axis}.enable. ENA0–3 share switching (Mesa PDF p. 19). "
            "Firmware shows one shared /Enable line. Individual HAL enables do not prove independent "
            "drive isolation. No verified feedback.",
            f"ENA{j}",
        )
        b = 8 * j
        yield Route(
            f"{tag} encoder",
            "TB1",
            f"{b + 1}/{b + 2} A • {b + 4}/{b + 5} B • {b + 7}/{b + 8} IDX • {b + 3} GND • {b + 6} supply",
            f"encoder.{j:02}.position",
            f"joint-{j}-pos-fb",
            f"{tag} differential encoder",
            f"pid.{axis}.feedback + joint.{j}.motor-pos-fb|Motion feedback → {tag} DRO",
            f"Quadrature, filter enabled, scale −1688. Y provisional. Muxed A/B and index pairs. "
            f"joint-{j}-index-enable links joint.{j}.index-enable, pid.{axis}.index-enable and "
            f"hm2_7i97.0.encoder.{j:02}.index-enable. HOME_USE_INDEX = NO. Check the feedback direction "
            "against approved records. No independent index indication.",
            f"QA{j} QB{j} IDX{j}",
            False,
        )
    yield Route(
        "Mesa communication",
        "Ethernet",
        "",
        "packet-error-exceeded",
        "phc-communication-fault",
        "Mesa 7I97T • 10.10.10.10",
        "phc-not-comm-fault → phc-communication-ok|Interlock / comm-seen",
        "High indicates a packet error threshold trip. Interlock drops and disarm follows. "
        "Configured hardware watchdog 5 ms. No automatic restart.",
        "hm2_eth watchdog",
        False,
    )
    yield Route(
        "E-stop / ignition isolation",
        "Software",
        "",
        "",
        "",
        "Unassigned safety returns",
        "iocontrol.0.emc-enable-in|dry-isolated",
        "Production holds emc-enable-in false. No assigned E-stop feedback, drive disconnect feedback "
        "or independent ignition isolation return. dry-isolated is false. Physical dry run and framing "
        "are unavailable. Simulation alone uses estop-loop and simulated isolation. "
        "A GUI indicator cannot verify removal of power.",
        "POWER RESET E-STOP Torch Enable",
        False,
    )


def normalize(t):
    return re.sub(r"[^a-zæøå0-9]", "", re.sub(r"\b(pin|terminal)\b", "", t.lower()))


class Index:
    def __init__(self, root, pages=None, translate=str):
        pages = pages or {}
        self.rows = []
        for r in routes():
            key = normalize(" ".join([r.name, translate(r.name), r.aliases, *r.trace()]))
            self.rows.append(
                (r.name, key, normalize(r.detail + " " + translate(r.detail)), r, [normalize(r.connector + n) for n in r.terminals()])
            )
        text = (root / "docs/hal-signals.md").read_text()
        for match in re.finditer(r"^\*\*(\S+)\*\* · (.+)\n(.+)\n(.+)", text, re.M):
            name, kind, pins, rule = match.groups()
            self.rows.append(
                (
                    name,
                    normalize(name),
                    normalize(pins + " " + rule + " " + translate(rule)),
                    f"<h3>{escape(name)}</h3><p>{escape(pins)}</p><p>{escape(translate(rule))}</p>"
                    f"<p>docs/hal-signals.md • {translate('simulation and hardware endpoints are alternatives.')}</p>",
                    [],
                )
            )

        # Also index operator paragraphs. Render matches as inert text.
        for page in (
            "operator-manual",
            "making-parts",
            "job-safety",
            "materials",
            "contour-recovery",
            "troubleshooting",
        ):
            title = page
            text = pages.get(page+".md") or (root / "docs" / (page + ".md")).read_text()
            for paragraph in text.split("\n\n"):
                if paragraph.startswith("#"):
                    title = paragraph.strip("# ")
                elif paragraph.strip():
                    self.rows.append(
                        (
                            title,
                            "",
                            normalize(title + " " + paragraph),
                            "<h3>"
                            + escape(title)
                            + "</h3><p>"
                            + escape(paragraph)
                            + "</p><p>docs/"
                            + page
                            + ".md</p>",
                            [],
                        )
                    )

    def search(self, query):
        q = normalize(query)
        hits = []
        for i, (name, key, body, r, addresses) in enumerate(self.rows):
            terminal = re.fullmatch("tb[1-5][0-9]+", q)
            if terminal and q not in addresses:
                continue
            if (not q and isinstance(r, Route)) or (q and (q in key or q in body or q in addresses)):
                hits.append((0 if q in addresses or q in key else 1, i))
        return [i for _, i in sorted(hits)]
