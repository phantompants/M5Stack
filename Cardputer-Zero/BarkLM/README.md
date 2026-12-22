# BarkLM for CardputerZero (2026.12.01)

Point the CardputerZero at a dog and press **SPACE**. It records a 2 second clip,
picks one of 27 phrases from how the bark sounds, says it in the voice you choose,
and shows a guess at the intent with a confidence, or **not sure**. It runs
entirely on the device. There is no account, API key or network use, and nothing
is worn by the dog.

> **No voice audio is included yet.** Phrases show on screen, but stay silent
> until you add the sound files (see [Voices](#voices)).

> **The results are unproven. This is not a vet check.** The guesses come from
> hand-written rules about how a bark sounds. They have never been tested
> against real dogs. If you are worried about your dog, see a vet, whatever the
> screen says.

## Source and credit

Ported from [GudevPatrik/BarkLM](https://github.com/GudevPatrik/BarkLM) at commit
`2b1b0fd`, MIT licence, Copyright (c) 2026 GudevPatrik. The licence is kept in
[LICENSE](LICENSE).

| From BarkLM | Here | Change |
|---|---|---|
| `audio/detector.py` | `barklm/detector.py` | fixed: high pitches were read an octave low |
| `infer/streaming.py` | `barklm/streaming.py` | returns a 2 s clip; handles a time-out |
| `translate/decoder.py` | `barklm/decoder.py` | lexicon path, engine name |
| `translate/lexicon.yaml` | `barklm/lexicon.yaml` | unchanged apart from a note |

Left out: the OpenAI call, the PyTorch model, camera and face tracking, training,
fleet hub, dashboard, Docker and Kubernetes. No BarkLM model or checkpoint file
is used. `barklm/classify.py` (the rules and learning) is new in this port.

## Keys

| Key | Action |
|---|---|
| SPACE or ENTER | listen (up to 8 s) |
| Y | the guess was right |
| N, then 1-8 | wrong: pick the real answer |
| N, then 0 | it was not a bark |
| V | change voice: Aussie, High Aussie, Kiwi, Gruff Aussie, Posh Brit, French, Pirate, Signal Eng, Cyber Eng, Proj Manager |
| R | say the phrase again |
| 1-8 or 0 | answer directly when the guess is not sure |
| ESC or Q | cancel, go back, or quit |

1 alert, 2 play, 3 attention, 4 hunger, 5 walk, 6 anxiety, 7 greeting, 8 pain.

Y, N and the numbers mark the intent **guess**, not the phrase.

## Phrases

The phrase depends only on the sound: pitch (low, mid, high), volume (quiet,
normal, loud) and length (short, medium, long), giving 27. The words are in
[barklm/phrases.yaml](barklm/phrases.yaml); edit them as you like. The Kiwi,
British, French, Pirate, Signal Eng, Cyber Eng and Proj Manager voices have their own wording. Because the phrase comes from the sound and the guess from
the rules, the two will not always agree.

Volume depends on the mic and how far away the dog is. If every bark comes out
quiet or loud, change `quiet_db` and `loud_db` in the settings.

## Voices

Sound files go in `voices/<voice>/<pitch>-<volume>-<length>.wav`, where voice is
`normal`, `high`, `gruff`, `kiwi`, `british`, `french`, `pirate`, `engineer`, `cyber` or `manager`. You only need to record eight voices:

1. Print the lines, in order, for an Australian, a New Zealand, a British, a French-accented, a pirate, a signalling engineer, a cybersecurity engineer and a project manager reader:

```bash
python barklm_cp0.py --script au
```

```bash
python barklm_cp0.py --script nz
```

```bash
python barklm_cp0.py --script uk
```

```bash
python barklm_cp0.py --script fr
```

```bash
python barklm_cp0.py --script pirate
```

```bash
python barklm_cp0.py --script engineer
```

```bash
python barklm_cp0.py --script cyber
```

```bash
python barklm_cp0.py --script manager
```

2. Each reads all 27 lines into one 16-bit WAV file, pausing for at least a second
   between lines and not pausing that long within one.
3. Cut each reading into files:

```bash
python barklm_cp0.py --split aussie-take.wav normal
```

```bash
python barklm_cp0.py --split kiwi-take.wav kiwi
```

```bash
python barklm_cp0.py --split british-take.wav british
```

```bash
python barklm_cp0.py --split french-take.wav french
```

```bash
python barklm_cp0.py --split pirate-take.wav pirate
```

```bash
python barklm_cp0.py --split engineer-take.wav engineer
```

```bash
python barklm_cp0.py --split cyber-take.wav cyber
```

```bash
python barklm_cp0.py --split manager-take.wav manager
```

4. Make the gruff and high-pitched voices from the Australian one:

```bash
python barklm_cp0.py --derive
```

These two are the same reading played slower (deeper) or faster (higher), so they
sound like cartoon versions of that person, not different people. To use separate
readers, split their recordings into `gruff` and `high` instead.

On an installed app, you can also copy the files to `~/barklm/voices/`, which
takes priority over the installed ones.

## Install on the CardputerZero

Get the code and the packages (the device needs a network for this step only):

```bash
git clone --depth 1 https://github.com/phantompants/M5Stack.git
```

```bash
sudo apt update && sudo apt install -y python3-numpy python3-pil python3-yaml python3-evdev alsa-utils fonts-dejavu-core
```

```bash
cd M5Stack/Cardputer-Zero/BarkLM
```

Check the microphone first. The levels should jump when you clap:

```bash
./run.sh --mic-test
```

Run it from a shell:

```bash
./run.sh
```

If it reports no keyboard or cannot open the screen, add your user to the groups,
then log out and in:

```bash
sudo usermod -aG video,input,audio "$USER"
```

To add it to the launcher, build and install the package:

```bash
git clone --depth 1 https://github.com/CardputerZero/AppBuilder.git ~/AppBuilder
```

```bash
~/AppBuilder/scripts/pack-deb.sh "$PWD" --output-dir /tmp/barklm-build
```

```bash
sudo apt install /tmp/barklm-build/barklm-cp0_*_arm64.deb
```

The launcher version writes errors to `~/barklm/app.log`.

## Your results

Everything stays in `~/barklm/` on the device:

- `clips/*.wav`: each 2 second clip
- `results.jsonl`: each guess and each mark; a mark never overwrites the guess
- `results.csv`: written by the report below

```bash
./run.sh --report
```

To judge accuracy fairly, mark every result, including the ones you think are
right, and note what the dog was doing before you read the screen. Compare the
score with guessing: with eight answers, chance is about 1 in 8, and always
picking your dog's most common reason will do better than that.

Clips are never deleted automatically. Each is about 64 KB.

## How it decides

1. The bark detector finds short, loud bursts.
2. It measures pitch, loudness, harshness, spacing, count and length.
3. Fixed rules score the eight intents. Fast, low, harsh barking leans to
   alert; high, clear, spaced-out barking leans to anxiety. The other six are
   guesses.
4. Once an intent has 5 marked clips, similar marked clips are blended in, and
   their say grows as you mark more.
5. Below 0.45 the screen says NOT SURE. The number is a score, not the chance of
   being right.

## Limits

- The detector reacts to any short, loud sound. A clap, door or cough can count
  as a bark. Mark these **0** so it learns to doubt them.
- It cannot tell dogs apart, or your dog from the dog next door.
- Recording happens only after you press SPACE or ENTER, with a red RECORDING
  screen. Clips can still pick up people talking.

## Settings

Copy [config.example.ini](config.example.ini) to `~/barklm/config.ini`.

## Test on a PC (no device needed)

```bash
python -m pip install numpy pyyaml pillow
```

```bash
python -I -m unittest discover
```

Judge a 16 kHz, 16-bit WAV file, or redraw the screenshots:

```bash
python barklm_cp0.py --data ./scratch --wav your-clip.wav
```

```bash
python barklm_cp0.py --screenshots screenshots
```

## Not tested on hardware

This has never run on a CardputerZero. Check:

- **Microphone:** that `arecord` opens it, the level, and whether `on_db` or
  `abs_floor_db` need changing. M5Stack's AppBuilder has only a skeleton capture
  example.
- **Screen and keyboard:** the screen code is copied from the GPS logger in this
  repo and the key code adapted from it. SPACE, Y, N and the digits 0-8 need checking.
- **Speaker:** that `aplay` is heard. M5Stack's notes mention an amplifier
  enable pin (GPIO 24) that this app does not set.
- **Speed and memory** on the CM0.
- **Launcher install**, and whether the launcher also reacts to ESC.
- **Real barks.** All tests use made-up tone bursts.

Before `czdev publish`: set `store.share_code` and replace the desktop-drawn
screenshots. M5Stack's own documentation site was not reachable while this was
written, so hardware details come from their AppBuilder examples.
