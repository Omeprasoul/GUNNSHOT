# GUNNSHOT

**v0.6.0 · Alpha 06 · Stereo VST2 effect for Akai MPC standalone**

GUNNSHOT adds vocal ad-libs to a track. Trigger a sample by hand or let the effect place it in time with the sequence. For isolated “AYO” recordings, playback starts before the downbeat so that the “YO” lands on beat one.

## Requirements

- A standalone MPC with a touchscreen and MPC OS 3.10.1 or later.
- **External Plugin Support** enabled under **Preferences → Enhancements (Beta)**.
- An SD card or USB drive and the **MPC ZIP** from [Releases](../../releases). The package includes ARM32 and ARM64 builds and the sample bank. The source archives are for development.

## Installation

1. On your computer, create a folder named exactly `VST2 Plugins` at the root of the card or drive if it does not already exist.
2. If upgrading, unload GUNNSHOT and back up the previous plugin folder outside `VST2 Plugins`. Replace the whole folder to avoid mixing versions.
3. Extract the MPC ZIP into `VST2 Plugins`. Check that the manifest is exactly one folder below it at `VST2 Plugins/OMEPRASOUL - VST - GUNNSHOT/plugin.json`.
4. Safely eject the drive and insert it into the MPC. Open a test project and load **GUNNSHOT** in a stereo **FX insert** slot on a track.

> **Level check** — Start with your monitors turned down. VOLUME affects the ad-libs and their delay only. Its default is 100%. A project saved at maximum volume in Alpha 03 can reopen at 400% (+12 dB) in this version.

## First session

1. Leave **AUTO** off. Tap **XS** for a short clip or **RANDOM FIRE** to choose across all lengths. Adjust **VOLUME** against the track.
2. To hear the pickup clearly, use an eight-bar sequence in 4/4. Turn **AYO MODE** on, set **DENSITY** to 100%, **CHAOS** to 0% and **DRIP** to 0%.
3. Enable **AUTO** and start playback from bar 1. Listen across bars 4 and 5. The first planned single AYO starts near the end of bar 4. The “YO” should land on beat one of bar 5. Repeated AYOs may play elsewhere.
4. Lower **DENSITY** for fewer entries. Raise **CHAOS** to allow single AYOs on other downbeats. Switch **AYO MODE** off to use the full bank.
5. Tap **PANIC / STOP** to silence the ad-libs, clear both delay taps and turn AUTO off. The track keeps playing and AYO MODE retains its setting.

If the screen shows **NO CLOCK**, try a manual trigger. AUTO needs a running transport and timing information from the host. Starting halfway through a bar can leave too little time to plan the next pickup.

![GUNNSHOT interface with AYO MODE enabled](reference/ayo_mode_on.png)

## Controls

| Control | What it does |
| --- | --- |
| XS · S · M · L · XL | Triggers a clip from the selected duration range immediately. |
| RANDOM FIRE | Picks a clip across eligible ranges, weighted by LENGTH. |
| LENGTH | Favors shorter or longer recordings without changing playback speed. |
| DENSITY | Sets the probability of automatic entries. Zero disables new automatic triggers. |
| CHAOS | Allows more off-phrase entries and reduces the preference for quieter passages. |
| BAR SYNC | Checks four evenly spaced positions per bar for ordinary ad-libs and favors the second half. |
| BEAT SYNC | Checks every eighth note for ordinary ad-libs. Single AYOs retain their downbeat timing in both modes. |
| DRIP | Adds two tempo-synced repeats, one and two 32nd notes after the dry vocal. |
| AYO MODE | Limits new manual, MIDI and automatic selections to 29 isolated or repeated AYO clips. Existing voices and echoes finish normally. |

Where the host routes MIDI to effects, notes 36–40 select XS through XL. Other note-on messages select across ranges. Manual and MIDI triggers play without automatic quantization.

## The Gunnian Anacrusis Engine

An *anacrusis* is a pickup that leads into a strong beat. Starting an entire “AYO” recording on beat one puts the second syllable late. GUNNSHOT instead uses a separate timing marker for each isolated AYO.

### Measuring the pickup

The bank contains 79 manually classified recordings. Two decisions matter for playback. The label determines whether a clip is eligible, and the timing marker determines when an isolated AYO starts.

| Recording type | Clips | Automatic placement | Available in AYO MODE |
| --- | ---: | --- | --- |
| Single AYO, including soft takes | 25 | Anticipated downbeat | Yes |
| Repeated AYO | 4 | Regular rhythmic grid | Yes |
| AYO combined with another ad-lib | 7 | Regular rhythmic grid | No |
| Other ad-libs | 43 | Regular rhythmic grid | No |

During preparation, PocketSphinx estimated the onset of the second syllable on a 10 ms grid using forced alignment. The [25 measured offsets](reference/ayo_offsets.csv) range from 50 to 440 ms, with a median of 160 ms. The plugin reads these stored markers during playback. It runs no speech recognizer and applies no time stretching or pitch shifting.

For a clip with a 160 ms offset, the engine starts playback **160 ms before the target downbeat**. At 120 BPM that is about a third of a beat. At 93 BPM it is about a quarter of a beat. The recording stays at its original speed.

### Choosing a downbeat

At the start of each bar, the engine considers the next downbeat. It counts four-bar groups from the host’s musical timeline origin (PPQ zero). With bars numbered from one, phrase boundaries fall at bars 1, 5, 9 and so on.

| Target | Probability of planning a single AYO | Example with DENSITY 80% and CHAOS 25% |
| --- | --- | ---: |
| First bar of a four-bar group | DENSITY | 80% |
| Any other bar | DENSITY × CHAOS | 20% |

These probabilities describe a scheduling decision. The engine selects a clip whose pickup fits within the final two beats of the preceding bar, weights the choice by LENGTH and avoids immediate repetition when possible. It limits other automatic clips to leave room for the pickup. A manual trigger still playing at the scheduled start can cause the entry to be skipped.

The four-bar grid is fixed. It cannot infer a verse or chorus from the audio. Short loops may never reach an eligible boundary at zero CHAOS. Seeking or changing tempo after a clip starts can move its second syllable away from the intended beat.

### Validation

The [native regression log](reference/test_log.txt) covers marker placement at 93 and 120 BPM, different audio block sizes and playback across four-bar loop boundaries. With AYO MODE enabled, tests identified all 29 eligible recordings across 600 manual triggers and checked another 60 MIDI and 67 automatic events. No excluded clips played in those tests.

The timing tests verify alignment to the stored markers. The perceived onset of a syllable can differ from its estimate. Earlier hardware listening tests used Alpha 05. The Alpha 06 AYO MODE switch still needs verification on a physical MPC.

## Building from source

Use Linux or WSL with Bash, Clang, LLD, Python 3, NumPy and Pillow. The skin scripts expect Inter and Noto Sans Display Condensed Black Italic at the paths in [make_skin.py](tools/make_skin.py) and [make_comic.py](tools/make_comic.py). The prepared PCM bank and marker index are included, so rebuilding requires no speech alignment tools.

Run these commands from the repository root.

```bash
python3 tools/make_skin.py
bash build.sh
python3 tests/test_native.py
python3 tools/package.py dist
```

The build produces a native test library and two ARM plugins. The packaging script writes the MPC and source archives to `dist/`.

## License — Research purposes only

To the extent that the project contributors hold the relevant rights, they grant permission to copy, build, run, study and modify the original software and documentation solely for research purposes. This includes testing timing, sample selection and playback behavior. This permission does not extend to redistribution or use in released music.

The project claims no ownership of any sampled audio, vocal performance, underlying musical work or original sound recording. All rights in those materials remain with their respective rights holders. This applies to the samples in the PCM bank and to copies embedded in compiled plugins. No license to those materials is granted or implied. Their inclusion does not imply authorization, affiliation or endorsement.

This notice does not limit rights available under applicable law.

### Warranty and liability

The software is provided as is, without warranty of any kind. Automatic playback is probabilistic. Vocal samples may trigger unexpectedly, vary in level or play at unintended times. Check monitoring levels and test the software before any live use.

To the extent permitted by applicable law, the contributors accept no liability for loss or damage arising from use of the software, including unexpected vocal playback, audio peaks or interruptions to a performance.
