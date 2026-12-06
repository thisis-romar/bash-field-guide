# The GNU Bash browser lab

This edition supports the Bash command set exposed by the shipped interpreter. The guest runs GNU Bash 5.3.3 on Alpine Linux 6.18.60 in v86. xterm.js supplies the terminal and forwards keys to a real serial TTY. The VM uses memory on the visitor’s device. The public pages serve the JavaScript, WebAssembly, firmware, kernel and guest filesystem from the same origin. [v86 and its serial examples](https://github.com/copy/v86#examples) · [xterm.js](https://xtermjs.org/)

The 36 video demonstrations cover the 61 builtins and 22 reserved words returned by the guest’s own `compgen -b` and `compgen -k`. Standard utilities used in the examples, including awk, grep, sort and uniq, come from the guest. The same terminal can run each of the 16 original labs and five advanced experiments. [Command index](https://thisis-romar.github.io/bash-field-guide/command-index.html) · [Run Bash](https://thisis-romar.github.io/bash-field-guide/terminal/lab.html)

## Bash typing game

The 36 demonstrations supply 79 typing rounds. Copy mode shows the example and Recall mode starts with a clue. The game checks spaces, punctuation and line breaks, then shows the expected output, active time, speed and accuracy. Each round earns up to three stars. Two stars require 90% accuracy, and three require 95%. A new star earns 20 XP towards the next level.

The keyboard coach shows the next key, Shift combinations and finger placement. Its layouts include US and Canadian English, British ISO, Dvorak and Colemak. Settings control the keyboard, one-hand cues, animation, live scores, key sounds, read-aloud and the daily practice goal. **Warm up** introduces symbols from the current command. **Problem keys** opens a focused drill based on missed keystrokes.

The practice library lists every builtin and reserved word from the guest. Progress, settings, best scores and daily practice time stay in the browser. To execute a demonstration with its setup and fixtures, use **Open Bash lab**. [Play the typing game](https://thisis-romar.github.io/bash-field-guide/terminal/)

The typing loop uses the public Typing.com lesson as a behavior reference. The Chromium checks follow the same observable sequence from opening a round through a mistake, practice, a score summary and the next round. [Reference lesson](https://www.typing.com/student/lesson/33075/j-f-and-space) · [REA browser scenario format](https://github.com/morluto/rea/blob/cff9edbfbcf4bc859a0e17e847ef05b960271c61/docs/guides/web/browser-scenario-contract.md)

## How the recordings are validated

The Pages workflow boots the published lab with Chromium, opens a demonstration through the user interface and sends a real Tab keystroke through Readline. It compares the builtin and keyword inventories with the pinned study kit and requires every listed term to have a spoken demonstration. The shell records stdout, stderr and exit status for every step. Publication stops on unexpected output. Tests cover process substitution, dedicated descriptors, a named coprocess, a foregrounded worker, a retained nameref and the Bash 5.3 current-shell substitution. [Captured results](https://thisis-romar.github.io/bash-field-guide/terminal/validation.json)

The film animates the exact input and observed output at a reading pace set by SpeechKit. Each of the 79 explanations is a complete utterance. The mixer inserts it between complete sentences in the original voice track. Chapter video transcripts and captions use the expanded film clock. Source links keep their original lesson clocks. All 47 source figures are composited into the movies for standalone playback. The export check decodes every MP4, compares the embedded and WebVTT captions, checks the picture against each source frame and measures the audio at both sides of every insertion.

## Reproduction

Use the two pinned releases and SHA-256 checks in the Pages workflow. Extract the original study kit into `public`. Extract the terminal assets to a separate directory containing `inputs` and `narration`. Install Pillow, FFmpeg with libass/libx264 and the DejaVu core fonts, and install the workflow’s pinned Playwright in a Python environment with Chromium available.

```sh
python3 site/terminal/prepare.py terminal-assets/inputs public
python3 site/terminal/verify.py public
BASH_NARRATION=terminal-assets/narration python3 site/motion/render.py public public/videos
python3 site/motion/verify_media.py public
python3 site/motion/verify_motion.py public
python3 site/build.py public
```

The optional `CHROME_BIN` environment variable selects an existing Chromium or Chrome executable. The immutable release contains lossless speech assets. To regenerate the voice, run `voice_pack.py --help` with the pinned SpeechKit checkout, installed offline runtime and its Python interpreter. Updating the narration requires a matching voice manifest and a new version of the asset release. [SpeechKit revision](https://github.com/EMBLEM-NLP/speechkit-voice-tts-offline-pipeline/tree/22fd8b99e4e3e5d787e9cdfe31b680684a98d9b2) · [Asset release](https://github.com/thisis-romar/bash-field-guide/releases/tag/bash-terminal-assets-v1)
