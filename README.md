# A field guide to Bash

The Bash Learning Path follows one reporting CLI from the first log line to validated concurrent processing. The sixteen main chapters, six vault-audit chapters, and a supplemental inline-input chapter use SpeechKit narration, timestamped transcripts, animated diagrams, and Bash browser labs.

- [Start the Bash Learning Path](https://thisis-romar.github.io/bash-field-guide/learn/v2/)
- [Listen to the complete recording or read the transcript](https://thisis-romar.github.io/bash-field-guide/learn/v2/recording.html)
- [Find a Bash command or reserved word](https://thisis-romar.github.io/bash-field-guide/learn/v2/commands.html)
- [Download and test the reporting CLI](https://thisis-romar.github.io/bash-field-guide/learn/v2/project.html)
- [See the 28 additions from the full-vault audit](https://thisis-romar.github.io/bash-field-guide/learn/v2/coverage.html)
- [Practice here-documents and here-strings](https://thisis-romar.github.io/bash-field-guide/learn/v2/chapter-23.html)
- [Review the timestamped lesson sources](https://thisis-romar.github.io/bash-field-guide/learn/v2/sources.html)

## Earlier edition

An original course from the first shell command to a tested reporting script. The sixteen lessons include runnable labs. Six more audio chapters index all 767 mentions of Bash in 308 lessons across 115 LinkedIn Learning courses.

- [Read the earlier guide and try its labs](https://thisis-romar.github.io/bash-field-guide/previous-guide.html)
- [Watch the 22 animated chapter videos](https://thisis-romar.github.io/bash-field-guide/videos.html)
- [Listen to the complete video narration with synchronized figures](https://thisis-romar.github.io/bash-field-guide/videos.html#complete-recording)
- [Read its full timestamped transcript with commands and output](https://thisis-romar.github.io/bash-field-guide/videos/guide.txt)
- [Play the Bash typing game](https://thisis-romar.github.io/bash-field-guide/terminal/)
- [Run the GNU Bash browser lab](https://thisis-romar.github.io/bash-field-guide/terminal/lab.html)
- [Find a builtin or reserved word in the videos](https://thisis-romar.github.io/bash-field-guide/command-index.html)
- [Play the 22 chapters individually](https://thisis-romar.github.io/bash-field-guide/chapters.html)
- [Read the illustrated, timestamped transcript](https://thisis-romar.github.io/bash-field-guide/transcript.html)
- [Play the complete SpeechKit recording with synchronized figures](https://thisis-romar.github.io/bash-field-guide/transcript.html#recording)
- [Browse the timestamped course references](https://thisis-romar.github.io/bash-field-guide/previous-guide.html#sources)

The full recording and all 22 chapter players show 47 figures from 31 courses as the relevant passages play. **Hear this figure** starts the narration at that image. **Previous figure** and **Next figure** move between images, and each source link opens the original lesson at the displayed second.

The figure index records the SpeechKit caption cue numbers and start and end times in milliseconds from the beginning of the complete recording. Chapter players subtract the start time of their audio file. The LinkedIn Learning timestamp is measured from the start of the source lesson. [Figure sources and timings](https://thisis-romar.github.io/bash-field-guide/figures.json)

The chapter videos animate command arguments, streams, processes and report publication against the original SpeechKit audio. The six index videos follow the recorded course and lesson citations. The teaching films add 36 browser-verified terminal demonstrations and 79 spoken explanations. All 47 source figures appear inside the exported videos. Every movie has selectable English captions and its own timestamped transcript. [Animation tooling and rebuild instructions](site/motion/README.md)

The second review covered the 100 courses that had no figures in the first edition. Footage was available for 92 of them. The review added 19 figures from 16 courses, including examples of shell permissions, environment inheritance, stream handling, and testing. [Course-by-course review (CSV)](https://thisis-romar.github.io/bash-field-guide/figure-review.csv)

The narration was produced with [SpeechKit](https://github.com/EMBLEM-NLP/speechkit-voice-tts-offline-pipeline/tree/22fd8b99e4e3e5d787e9cdfe31b680684a98d9b2). References point to the [pinned transcript vault](https://github.com/thisis-romar/linkedin-learning-vault/tree/a5cc0c7ac9d740049aa6f4552b299e38132abfda).

The original offline narration, text, and labs are available in the [study kit](https://github.com/thisis-romar/bash-field-guide/releases/download/bash-study-kit-v1/bash-study-kit.zip).

## Publishing

The Pages workflow verifies the checksums of the study kit, emulator and narration inputs, then runs the Bash examples in Chromium. FFmpeg renders the films with the recorded results. Media checks verify the audio edits, source images and captions before the site deploys from `main`. To redeploy the same edition, run **Publish the Bash field guide** in Actions. [Browser lab and narration build](site/terminal/README.md)

The [Learning Path build instructions](site/learn/README.md) cover the new edition, including the pinned vault audit and narration pack. The original chapter URLs continue to use their original playback clocks.
