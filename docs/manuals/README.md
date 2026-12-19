# Original Manuals

These links use the HELP / MACHINE I/O reader. PDFs open in the local viewer. Text notes open read-only in this pane. To return from a note select another chapter then Original Manuals. The application first looks in `docs/manuals` for each listed filename, then in the existing installation. Keep licensed originals in place. On another workstation provide permitted copies using the exact names.

## Manufacturers

- [Mesa 7I97T Ethernet Analog Servo Interface](7i97tman.pdf) V1.2. PDF pages 11, 13, 15–17, 19 and 46 cover P3, TB1, TB3–5, grouped enables and electrical ratings.
- [Hypertherm Sensor PHC Operation & Set Up Guide](IM_806150r1.pdf), 806150, r1 filename, copyright 2008. Pages 29–32 cover the CNC connector and examples. Page 41 covers SW6. [Product catalog](https://partners.hypertherm.com/resources/resources-by-product/?ProductCode=SENSOR+PHC) is optional.
- [Burny Phantom ST Technical Manual](burny_manual_book.pdf), MAN-13448-0 revision AA, 526-page scan. Project references identify scan sheets 281–283, 336 and 339 for the legacy interfaces. Verify against the installed drive variant.
- **Kjellberg** — no model-specific manual or approved process table located. Obtain the matching source and consumable documentation before use.

## Project records

- [Drive and encoder connection list](drivers_encoder_mesa_wiring.txt)
- [Burny retrofit and Mesa cross-reference](mesa_7i97t_burny_encoder_drive_wiring.txt)
- [Proposed PHC and Mesa circuits](hypertherm_phc_mesa_7i97t_wiring_steps.txt)

These are unpaginated working notes without a verified revision or as-built sign-off. The Burny and Mesa files are under ~/Laser. PHC sources are in the sibling burny_7i97t_test/docs folder.

## LinuxCNC

[LinuxCNC Documentation 2.9.4](LinuxCNC_Documentation.pdf) at /usr/share/doc/linuxcnc. PDF pages 942, 980, 1227 and 1298 cover offset programming, waits, QtVCP actions and status. Use installed section 9 man pages for realtime components. Online [Python interface](https://linuxcnc.org/docs/2.9/html/config/python-interface.html) is optional.
