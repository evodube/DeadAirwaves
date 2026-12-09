# Dead Airwaves

Two new radio stations for Fallout 4, playing original music on the Pip-Boy and on every radio that can tune into them:

| Station | Frequency | Music |
| --- | --- | --- |
| **Afterglow Radio** | 83.37 | Synthwave: 16 songs from *Electric Fallout* and *Synthwave Burnout* |
| **Dead Air Alternative** | 85.71 | Alternative rock: 17 songs from *In The Making* and *Sevenfold* |

Both stations are on the air from the start of a new game, and as soon as you load an existing save.

## Compatibility

- **ESL-flagged plugin** (`DeadAirwaves.esp`): it doesn't use a load order slot. Its only master is Fallout4.esm, and
  it needs no F4SE, so it works on every version from 1.10.163 on (OG, next-gen and Anniversary Edition).
- **No vanilla records changed.** Each station is its own quest, scene and transmitter. The transmitters sit in the
  Commonwealth's persistent cell next to the vanilla ones, so the plugin carries the Commonwealth worldspace and that
  cell, as every mod that places something in the Commonwealth does. Both are unchanged copies of Fallout4.esm's.
- **Free frequencies.** 83.37 and 85.71 aren't used by the base game, the DLCs, Creation Club content or the popular
  radio mods (Diamond City Radio is 98.0, Classical Radio 91.0, Creation Club uses 88.0 and 94.5–96.0, the base
  game's distress signals sit at 86.0–87.8). Radio mods only clash when two stations share a frequency.
- **No scripts.** Each station is set up the same way as the vanilla Atom Cats station: one looping scene that plays
  its songs through Radio actions. Mods that change radios, tune in-game radios (Tuneable Radios, Turn that Dial)
  or add more stations work alongside it.
- The songs play through the game's Radio sound category, so the **Radio** volume slider controls them.

## Shuffle

Each station plays a shuffled playlist: three different random orders of all its songs, back to back (48 songs,
about 3.5 hours, on Afterglow Radio; 51 on Dead Air Alternative), with no song coming back within four songs of
itself. Then the playlist starts again from the top. The order is set when the plugin is built (`seed` in
`stations.json`), so it's the same every playthrough.

## Building

The plugin and the sound files are made from `stations.json`:

```
python tools/build_esp.py                                              # -> dist/Data/DeadAirwaves.esp
python tools/convert_songs.py --albums "C:\Users\Dan\Desktop\Albums"   # -> dist/Data/Sound/...
```

`convert_songs.py` needs [ffmpeg](https://ffmpeg.org/) on PATH. It turns every song into a 16-bit stereo WAV at
48 kHz and matches their loudness (-16 LUFS, `loudness_target_lufs`), so the stations and their songs play at the
same level. They're written to `Data\Sound\FX\MUS\Radio\DeadAirwaves\Afterglow\` and `...\DeadAir\`, named after the
song with no spaces (`Neon Nights` → `NeonNights.wav`). The song files aren't in the repo (about 1.5 GB); `dist/Data`
ends up holding the whole mod.

In `stations.json` you can change a station's name, frequency, `attenuation_db` (how much quieter than the file it
plays; vanilla radio songs use about 10 to 13), the number of shuffled rounds and the songs. Add a song by putting it in
one of the station's album folders and adding a line for it.

## How it's built

`tools/build_esp.py` writes the plugin directly. Per station:

- **SNDR** per song: AudioCategoryRadio, SOMStereo output, the WAV path (as Diamond City Radio's songs).
- **MESG**: the station name the Pip-Boy shows (the transmitter alias's display name, as Classical Radio).
- **REFR**: a `RadioTransmitter` in the Commonwealth persistent cell, with the station's frequency and Ignores
  Distance Checks, so it's heard everywhere.
- **QUST**: Start Game Enabled, the transmitter in a forced reference alias.
- **SCEN**: Begin on Quest Start and Repeat Conditions While True, one phase with a Radio action per playlist slot.

`tools/vanilla/` holds the Commonwealth WRLD record (without its OFST/CLSZ offset tables) and its persistent CELL
record, copied from Fallout4.esm.
