# Bash Learning Path

The course lives at `/learn/v2/`. It follows a reporting CLI from reading a single log to checking inputs, collecting bounded worker results, and publishing one complete file. The earlier videos and their timestamp links remain available at their original URLs. Anchors from the old front page open in `previous-guide.html`.

The Watch page plays all chapter films in one video using the same narration clock as the
Listen page. Both pages offer a chapter timeline, a timestamped chapter list, and shareable
chapter links. The video includes the chapter metadata and English captions.

The **English word highlighting** caption track highlights and underlines the current word
on the Watch page and on every chapter video. The Listen page shows the same timed captions.
The transcript paragraphs use the same word timings. Watch and Listen open the current
chapter's transcript as playback moves through the course.

## Author and verify a chapter

- Edit the teaching scenes in `curriculum.toml`. Each scene links the narration, on-screen command, diagram state, and topics. `demo-narration.toml` contains the scripts for the browser demonstrations.
- Run the terminal verification from the root of the repository. The GNU Bash guest captures the demonstrated commands' standard output, standard error, and status. It also runs the project tests.
- Keep the source lesson clock separate from the chapter clock. `sources.json` connects reviewed transcript passages to teaching topics, and `figure-map.json` places source images from `site/figures.json` into specific scenes.
- Render the voice pack with the pinned [SpeechKit adapter](https://github.com/EMBLEM-NLP/speechkit-voice-tts-offline-pipeline/tree/22fd8b99e4e3e5d787e9cdfe31b680684a98d9b2), its local runtime, and an environment that meets its documented requirements. Each clip is generated at its intended cadence, retains a quiet edge, and gets an exact sample range in the pack.

```sh
python site/learn/narrate.py --speechkit /path/to/speechkit \
  --runtime /path/to/runtime --python /path/to/voice/python \
  --cache /path/to/voice-cache --output /path/to/learning-voice
```

The Pages workflow checks the immutable voice pack and the guest inputs. The edition reuses the pinned GSAP easing samples and D3 path geometry from `site/motion`. The renderer composes diagrams and real terminal results, then packages captions and audio with FFmpeg. Install Pillow and the DejaVu fonts for rendering. `FFMPEG` and `MOTION_FONTS` can select local installations.

```sh
python site/learn/media.py public /path/to/learning-voice --jobs 2
python site/learn/verify.py public /path/to/learning-voice --jobs 2
python site/learn/build.py public
```

The word timings in `word-timings.json` come from forced alignment against the existing
SpeechKit audio. Rebuild them when changing the narration or scripts. The alignment tool uses
NumPy and ONNX Runtime and verifies the model and vocabulary before processing audio locally.
Use the quantized ONNX model and `vocab.json` from this revision. [Pinned Wav2Vec2 model files](https://huggingface.co/Xenova/wav2vec2-base-960h/tree/a19f851b3d42865797e410752b4c570c871e4825)

```sh
python site/learn/align_words.py /path/to/learning-voice \
  /path/to/model_quantized.onnx /path/to/vocab.json site/learn/word-timings.json
```

## Recheck the sources

Run the portable-shell course query through the extractor's Graph Ask workflow. Use its `answer.json` and a clean checkout of the vault at the same pinned commit. The audit checks topic-shaped passages throughout the available transcripts and resolves the registry's citations at the corresponding caption lines.

```sh
python site/learn/audit.py /path/to/pinned-vault /path/to/answer.json /path/to/audit.json
```

The retrieval output is a review queue. Inspect the candidate captions before adding citations to `sources.json`. Update a lesson's concept map and keep its source-course title, lesson title, video offset, and pinned caption line together.

## Repeat the coverage audit

The follow-up audit indexes every available caption and the reviewed study notes. It runs the query groups in `coverage-queries.tsv`.
Its findings connect each new teaching scene to a reproduced guest example, earlier related scenes,
and the exact LinkedIn Learning caption anchor. `coverage.json` publishes the reviewed conclusions,
and the retrieval queue is a local review file.

```sh
python site/learn/vault_coverage.py /path/to/pinned-vault /path/to/work/review-queue.json
```

The new lessons are authored in `curriculum-extensions.toml`, and `extension-exercises.json` stores the
guest inputs, expected results, and demo narration. Supply `--reuse /path/to/previous-voice` to the
narrator to preserve verified voice files whose chapter scripts still match. The combined recording
appends the new chapters after the original course clock.

Chapter 23 covers input redirection from inline blocks and values. Its sources are study notes
in the pinned vault with LinkedIn Learning playback times and GNU Bash manual links.
To recheck all of the study-note timestamps against the original lesson captions, add
`--course-exports /path/to/extractor/output` to the audit command. The export directory
contains the two course folders with `toc.json` and SRT files.
