# Physical release gates

**Production is locked out.** The hardware adapter holds iocontrol.0.emc-enable-in false. No verified external permissive, hardwired E-stop feedback or ignition inhibit design has been provided. No production launch is authorized here.

## Before any production launch

1. Assign qualified electrical, safety, motion and plasma personnel. Identify exact equipment revisions, approved drawings, risk assessment, test limits and emergency procedures. Isolate energy, verify isolation and inhibit ignition independently.
2. Check protective bonding, supply ratings, protection, polarity, field commons, isolation and all terminal pairs against manufacturer documents. Record as-built continuity. Resolve drive enable grouping, drive fault returns and the PHC contact circuit.
3. Prove hardwired emergency stopping, drive energy removal, independent ignition prevention and prevention of restart with controller absent or failed. Verify watchdog and loss-of-permission behavior. A software E-stop test cannot release this gate.
4. Verify Mesa model, firmware, host interface, IP and diagnostics under an approved isolated bench procedure. Verify all NC switch states, travel directions, clearance and physical stops with drives inhibited.
5. Independently check encoder supply, quadrature, direction and counts per measured travel, particularly Y. Verify drive type, command polarity, scaling, neutral voltage and enable behavior without uncontrolled motion.
6. Document a reviewed external safety interface and test plan before engineering changes replace the production lockout. Obtain authorization for controlled commissioning. Never substitute a software loopback.

## Controlled plasma-off acceptance

- Keep the source physically inhibited. With limited authority and independent emergency stop supervision, confirm one axis at a time, feedback sign, following error, velocity, tuning, limits and stop distance.
- Verify negative home direction, shared NC home/limit, positive protection while homing, offsets and X then Y sequence. Confirm actual table travel before coordinated motion.
- Check Sensor PHC signal directions and polarity, SW6, IHS and retraction permissions using approved test facilities. Prove Error, Pause and Abort end CycleStart independently of Interlock. Prove hard stops and link loss produce safe electrical states and require deliberate recovery.
- Reproduce stale Ready, lost Ready, missing retract and interrupted-cycle tests without ignition. Verify clearance holds and separate jogging permission.
- Dry-run translated geometry and limit rejection. Measure independent actual speed at permitted overrides and compare CornerHold thresholds and release time. Test manual hold, rapid and controlled stops.
- Verify realtime latency under load, watchdog margins and independent E-stop in every operating state. Record results, residual risks and signed acceptance. Resolve all failures before any further stage.

Live-process approval requires separate site authorization and verified PHC and Kjellberg process documentation. Simulation establishes none of these physical conditions.

## Additional release gates

Physical dry-isolated remains false. Verify an independent monitored ignition inhibit that also covers local PHC operation, feedback failure, loss of power, stale requests and controller shutdown. Verify real clearance throughout travel. A low CNC output alone is insufficient. FRAME and contour recovery also have explicit simulation guards. Releasing any of these features requires reviewed engineering changes and tests of the actual isolation, feedback and operating procedure. Prove full travel including rapid approaches and leads, registration, material process settings, scrap clearance and deliberate restart controls before physical acceptance.
