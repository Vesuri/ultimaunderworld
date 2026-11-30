# Release icon assets

Copied from Wing Commander 2's `release/icons` at `bd4f356` (the same files as X-Wing's at
`871ea0a`; `manifest/references.tsv`), which has them from Secret Weapons of the Luftwaffe,
which took them from Pokeri and Slicks.

Base64 keeps the binary icons as text; packaging decodes them into standard .info files.
No image data is changed.

- `drawer.info.b64`: WHDLoad Install Template / `Xxx Install.info`.
- `install.info.b64`: Rescue on Fractalus / whdload / `RoF Install/Install.info`.
- `game.inf.b64`: the same release's `RoF.inf`, packaged as `UltimaUnderworld.inf`.
- `readme.info.b64`: the same release's `ReadMe.info` (MultiView default tool).

The released reference archive is https://whdload.de/games/RescueOnFractalus.lha.
Installer copies the game icon to `UltimaUnderworld.info` (default tool
`data/UltimaUnderworld`) and to `UltimaUnderworld(WHDLoad).info` (WHDLoad, Slave,
PreLoad), each with a 16 KiB stack. Packaging changes only the Install icon's
length-prefixed APPNAME field. Default tool Installer, LOG=FALSE, PRETEND=FALSE, no SCRIPT.
