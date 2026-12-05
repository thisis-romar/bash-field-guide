# A field guide to Bash

An original course from the first shell command to a tested reporting script. The sixteen lessons include runnable labs. Six more audio chapters index all 767 mentions of Bash in 308 lessons across 115 LinkedIn Learning courses.

- [Read the guide and try the labs](https://thisis-romar.github.io/bash-field-guide/)
- [Play the 22 chapters individually](https://thisis-romar.github.io/bash-field-guide/chapters.html)
- [Read the illustrated, timestamped transcript](https://thisis-romar.github.io/bash-field-guide/transcript.html)
- [Play the complete recording](https://thisis-romar.github.io/bash-field-guide/bash-course.m4a)
- [Browse the timestamped course references](https://thisis-romar.github.io/bash-field-guide/#sources)

The guide and transcript show 47 selected frames from 31 courses alongside the passages they illustrate. Each figure opens at full resolution and links to the source lesson at the displayed second. [Figure sources and frame timestamps](https://thisis-romar.github.io/bash-field-guide/figures.json)

The second review covered the 100 courses that had no figures in the first edition. Footage was available for 92 of them. The review added 19 figures from 16 courses, including examples of shell permissions, environment inheritance, stream handling, and testing. [Course-by-course review (CSV)](https://thisis-romar.github.io/bash-field-guide/figure-review.csv)

The narration was produced with [SpeechKit](https://github.com/EMBLEM-NLP/speechkit-voice-tts-offline-pipeline/tree/22fd8b99e4e3e5d787e9cdfe31b680684a98d9b2). References point to the [pinned transcript vault](https://github.com/thisis-romar/linkedin-learning-vault/tree/a5cc0c7ac9d740049aa6f4552b299e38132abfda).

The original offline narration, text, and labs are available in the [study kit](https://github.com/thisis-romar/bash-field-guide/releases/download/bash-study-kit-v1/bash-study-kit.zip).

## Publishing

The Pages workflow downloads the edition from this repository’s release, checks its SHA-256, and builds the chapter players and transcript with Python. The guide, audio files, and captions are served together on GitHub Pages. Changes to the site builder deploy from `main`. To redeploy the same edition, run **Publish the Bash field guide** in Actions.
