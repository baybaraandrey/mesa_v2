// Mesa V2 XY plasma. Original Autodesk CAM post configuration.
description = "Mesa V2 XY plasma (G54, mm)";
vendor = "Mesa V2";
extension = "ngc";
capabilities = CAPABILITY_JET;
minimumRevision = 45702;
setCodePage("ascii");
tolerance = spatial(0.001, MM);
minimumCircularRadius = spatial(0.001, MM);
minimumChordLength = spatial(0.001, MM);
maximumCircularRadius = spatial(100000, MM);
minimumCircularSweep = toRad(0.001);
maximumCircularSweep = toRad(360);
// Receive helices and all planes so unsupported arcs can be rejected explicitly.
allowHelicalMoves = true;
allowedCircularPlanes = undefined;

properties = {
  nominalFeed: {
    title: "Nominal feed (mm/min)",
    description: "Zero reads the operation cutting feed. Supply it here if unavailable.",
    type: "number", value: 0, scope: "post"
  }
};

var postVersion = "1.0.0";
var blocks, failed, nominal, jobId, toolId, contour, active, lastFeed, position, sectionStart;

function requireValid(valid, message) {
  if (!valid) {
    failed = true;
    error("Mesa V2: " + message);
    throw new Error(message);
  }
}

function decimal(value) {
  requireValid(typeof value == "number" && isFinite(value) && Math.abs(value) < 1e7,
    "Invalid coordinate or feed.");
  var s = value.toFixed(6).replace(/0+$/, "").replace(/\.$/, "");
  return s == "-0" ? "0" : s;
}

function feedWord(value) {
  var s = decimal(value);
  requireValid(value > 0 && value <= 6000 && s != "0", "Expected feed above zero through 6000 mm/min.");
  return s;
}

function xy(x, y) {
  return "X" + decimal(x) + " Y" + decimal(y);
}

function onOpen() {
  failed = active = false;
  contour = 0;
  nominal = jobId = toolId = position = sectionStart = undefined;
  requireValid(unit == MM, "Choose millimeters for NC output.");
  blocks = ["(MESA V2 XY 1)", "(MACHINE: MESA V2)", "(POST: FUSION 360)",
            "(POST VERSION: " + postVersion + ")", "(GCODE CONTRACT: 1)"];
}

function onSection() {
  requireValid(!active && sectionStart === undefined, "Unfinished previous section.");
  requireValid(currentSection.getType() == TYPE_JET && tool.type == TOOL_PLASMA_CUTTER &&
    currentSection.jetMode == JET_MODE_THROUGH, "Select a through-cut plasma operation.");
  requireValid(currentSection.getFeedMode() == FEED_PER_MINUTE, "Use feed per minute.");
  requireValid(jobId === undefined || currentSection.getJobId() == jobId, "Post separate jobs for each setup.");
  jobId = currentSection.getJobId();
  var plane = currentSection.workPlane;
  requireValid(!currentSection.isMultiAxis() && isSameDirection(plane.forward, new Vector(0, 0, 1)),
    "Only fixed XY cutting is supported.");
  requireValid(currentSection.workOffset == 1, "Set the setup WCS offset to 1 (G54).");
  requireValid(typeof tool.number == "number", "Missing tool number.");
  var id = [tool.number, tool.diameter, tool.description].join("|");
  requireValid(toolId === undefined || id == toolId, "Post each tool and material separately.");
  toolId = id;
  var configured = getProperty("nominalFeed");
  var f = feedWord(currentSection.getParameter("operation:tool_feedCutting", configured));
  requireValid((!configured || feedWord(configured) == f) && (!nominal || nominal == f),
    "Nominal feed mismatch. Post separate jobs.");
  if (!nominal) {
    nominal = f;
    blocks.push("(NOMINAL FEED: " + f + " MM/MIN)", "G21 G17 G40 G49 G80 G90 G91.1 G94 G61 G54",
      "M65 P0", "M65 P1", "M48", "F" + f);
  }
  sectionStart = contour;
  setRotation(plane);
  var start = getFramePosition(currentSection.getInitialPosition());
  onRapid(start.x, start.y, start.z);
}

function onRapid(x, y, z) {
  var dest = xy(x, y);
  decimal(z);
  if (dest == position) {
    return; // clearance/retract height only
  }
  requireValid(sectionStart !== undefined && !active, "Unexpected XY rapid.");
  blocks.push("G0 " + dest);
  position = dest;
}

function onPower(power) {
  requireValid(sectionStart !== undefined && typeof power == "boolean", "Invalid power transition.");
  if (active == power) {
    return;
  }
  if (power) {
    requireValid(position && ++contour <= 49949, "Missing approach or too many contours.");
    var start = "G0 " + position;
    if (blocks[blocks.length - 1] == start) {
      blocks.pop();
    }
    var ready = "o" + (100 + 2 * contour);
    blocks.push("(MESA CONTOUR " + contour + ")", start, "M64 P0", "M66 P0 L3 Q30",
      ready + " if [#5399 EQ -1]", " M65 P0", " (abort, Ready timeout)", ready + " endif");
    lastFeed = undefined;
  } else {
    requireValid(lastFeed, "Empty plasma contour.");
    var retract = "o" + (101 + 2 * contour);
    blocks.push("M66 P0 L0", "M65 P0", "M66 P2 L3 Q10", retract + " if [#5399 EQ -1]",
      " (abort, Retract timeout)", retract + " endif");
  }
  active = power;
}

function cut(code, dest, z, offsets, feed) {
  var p = getCurrentPosition();
  requireValid(active && xy(p.x, p.y) == position, "Discontinuous or unpowered cut.");
  requireValid(Math.abs(z - p.z) < 1e-7, "3D cutting is unsupported.");
  var f = feedWord(feed);
  blocks.push(code + " " + dest + offsets + (lastFeed == f ? "" : " F" + f));
  lastFeed = f;
  position = dest;
}

function onLinear(x, y, z, feed) {
  var dest = xy(x, y);
  decimal(z);
  var p = getCurrentPosition();
  if (x == p.x && y == p.y) {
    return; // virtual plunge or a feed-only record
  }
  requireValid(dest != position, "Move below coordinate resolution.");
  cut("G1", dest, z, "", feed);
}

function onCircular(clockwise, cx, cy, cz, x, y, z, feed) {
  requireValid(getCircularPlane() == PLANE_XY && !isHelical(), "Only planar XY arcs are supported.");
  var p = getCurrentPosition();
  var dest = xy(x, y);
  var i = cx - p.x, j = cy - p.y;
  var r = Math.sqrt(i*i + j*j);
  var dx = x - cx, dy = y - cy;
  requireValid(r >= 0.001 && Math.abs(r - Math.sqrt(dx*dx + dy*dy)) < 0.0001 &&
    (isFullCircle() == (dest == position)), "Invalid arc or ambiguous full circle.");
  var code = clockwise ? "G2" : "G3";
  var offsets = " I" + decimal(i) + " J" + decimal(j);
  if (isFullCircle()) {
    // Avoid double-length full-circle previews after work-offset changes.
    cut(code, xy(p.x + 2*i, p.y + 2*j), z, offsets, feed);
    blocks.push(code + " " + dest + " I" + decimal(-i) + " J" + decimal(-j));
    position = dest;
  } else {
    cut(code, dest, z, offsets, feed);
  }
}

function onRadiusCompensation() {
  requireValid(radiusCompensation == RADIUS_COMPENSATION_OFF, "Select In computer kerf compensation.");
}

function onCommand(command) {
  // These notifications accompany onPower or ordinary section boundaries.
  switch (command) {
  case COMMAND_POWER_ON:
  case COMMAND_POWER_OFF:
  case COMMAND_LOCK_MULTI_AXIS:
  case COMMAND_UNLOCK_MULTI_AXIS:
  case COMMAND_END:
    return;
  default:
    requireValid(false, "Unsupported command " + getCommandStringId(command));
  }
}

function onRapid5D() { requireValid(false, "Rotary motion is unsupported."); }
function onLinear5D() { requireValid(false, "Multi-axis motion is unsupported."); }
function onCycle() { requireValid(false, "Drilling and probing cycles are unsupported."); }
function onManualNC() { requireValid(false, "Remove manual NC operations."); }
function onPassThrough() { requireValid(false, "Remove manual NC code."); }
function onDwell() { requireValid(false, "Remove dwell. The standalone PHC handles piercing."); }
function onComment() {} // never relay CAM text or file names

function onSectionEnd() {
  requireValid(!active && contour > sectionStart, "Unbalanced power or empty plasma section.");
  sectionStart = undefined;
}

function onClose() {
  requireValid(!failed && !active && contour && sectionStart === undefined, "No complete job available.");
  blocks.push("M65 P0", "M65 P1", "M2");
  for (var n = 0; n < blocks.length; ++n) {
    writeln(blocks[n]);
  }
}
