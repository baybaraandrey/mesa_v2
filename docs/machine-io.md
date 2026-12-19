# Help / Machine I/O

**M65 P0** clears the CycleStart request. **M65 P1** clears the program’s CornerHold request. Manual or automatic hold can keep CornerHold active during a valid cut. Neither command proves electrical state.

Select a route on the left. Type a command, signal, indicator or terminal in the search box. Try **m65p0**, **M65 P1**, **Motion Ready**, **TB5 terminal 13**, **TB4 pin 1** or **phc-auto-corner-hold**. Choose a result to see the signal flow. Clear the search to see all physical routes. Signal-only matches include simulation alternatives.

## Evidence

The route cards describe the prepared machine profile even when viewed in simulation. The HAL files define the configured software endpoints. Mesa connector numbers come from the 7I97T V1.2 connector tables. The archived HOSTMOT2 pinout separately identifies SSR bank 0 Out-00, Out-01 and Out-02 on TB5 pairs 13/14, 15/16 and 17/18. Its PWM enable is shared. Its multiplexed inputs do not individually name the field terminals. The installed board, current bitstream, terminal polarity, cabinet conductors and isolation circuits have no signed verification here.

Read the [PHC sequence](phc-interface.md), [connector references](mesa-wiring.md) and [operator instructions](operator-manual.md). Inspect software only. Never change an output to identify wiring.
