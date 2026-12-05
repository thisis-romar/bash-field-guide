# How the Bash chapter videos are drawn

The sixteen taught chapters use 95 authored scenes. Each scene has three states tied to specific sentences in the released SpeechKit captions. The other six chapters animate the guide's spoken source index. They follow all 115 courses through 308 lessons and 439 cited caption times. A timestamp with a multiplier accounts for multiple mentions in one block.

## Tooling choice

For this edition, use Python to define the drawings, libass to animate them, and FFmpeg to export H.264 MP4 with the original SpeechKit AAC. The input already has the voice, 1,323 timed captions and a separate audio file for each chapter. Using that clock keeps the diagram, captions, figure citation and audio aligned after seeking. The renderer runs on a standard Linux Actions runner. The resulting videos play through the browser's native controls. [FFmpeg ASS filter](https://ffmpeg.org/ffmpeg-filters.html#ass) · [libass](https://github.com/libass/libass) · [FFmpeg stream copying](https://ffmpeg.org/ffmpeg.html#Stream-copy)

| Tool | What it draws or records | Fit for this guide |
| --- | --- | --- |
| Python, libass and FFmpeg | Vector paths, timed text, moving objects and separate audio, caption and video streams | Selected. Bash uses discrete states such as an argument splitting, a file descriptor changing destination, or a process completing. These are straightforward to author and inspect against the existing sentence clock. Complex easing and freehand editing require more authoring work. [Drawing, movement and transforms](https://aegisub.org/docs/latest/ass_tags/) |
| Motion Canvas | TypeScript scenes, tweened shapes, and audio-synchronized time events in a visual editor | Best alternative for an illustrator refining curved paths or gesture timing by hand. Its editor is valuable when the timing is still being developed. This guide already has a published timeline. [Audio timing](https://motion-canvas.io/docs/time-events/) · [Rendering](https://motion-canvas.io/docs/rendering/) |
| Manim Community | Programmatic geometric transformations with Python and optional voiceover timing | A strong choice for mathematical derivations or geometrically complex lessons. The Bash examples chiefly need legible code, data movement, and absolute cue times. [Manim animation examples](https://docs.manim.community/en/stable/examples.html) · [Voiceover support](https://docs.manim.community/en/stable/guides/add_voiceovers.html) |
| Remotion | React compositions, browser layout and command-line video rendering | Fits a React-based interactive editor or a team reusing React components for video. Here the existing publisher is Python and the player is native HTML. Check the current licensing terms for the organization using it. [Rendering](https://www.remotion.dev/docs/render) · [License FAQ](https://www.remotion.dev/docs/license/faq) |
| asciinema and agg | Real terminal sessions with timestamped terminal output and a renderer for GIFs | Useful for capturing an actual lab. Terminal output alone cannot show a descriptor's destination, a subshell's copy of a variable, or the instant a rename becomes visible to a reader. [Terminal recording format](https://docs.asciinema.org/manual/asciicast/v3/) · [agg exporter](https://docs.asciinema.org/manual/agg/) |

The comparison is based on the projects' documentation. The published films exercise the selected stack. No comparative speed or quality benchmark was run against the other tools.

## How actions on screen follow the lesson

- In chapter 3, the same variable passes through single quotes, double quotes and an unquoted expansion. The number and contents of the drawn argument slots change.
- In chapter 4, the two output descriptors point to the terminal or the log. Changing the redirection order rewires their destinations.
- In chapter 9, sorting brings identical service names together so the subsequent counts make sense.
- In chapter 14, separate worker lanes show a freed slot picking up another task. In chapter 16, each input row updates the appropriate report counter before publication.
- In the six index chapters the clock shown inside a drawing belongs to the source lesson. When one spoken sentence lists several timestamps, all of its markers are highlighted together. The player exposes each exact lesson URL below the picture.
- The 47 reviewed course figures appear alongside the corresponding video passages on Pages. Their original lesson clocks are separate from the SpeechKit playback clock.

## Rebuilding

Extract the published study kit into a directory called `public`. On Ubuntu install FFmpeg with libass and libx264, Python 3, Pillow, and the DejaVu core fonts. An alternative FFmpeg executable or DejaVu font directory can be selected through `FFMPEG` and `MOTION_FONTS`.

```sh
python3 site/motion/render.py public public/videos --jobs 2
python3 site/build.py public
```

For a single chapter, append `--chapters 4` to the render command. For an inspectable drawing timeline, use `--boards-only` with a scratch destination. Timings in `lessons.txt` are global SpeechKit cue numbers. The player and the rendered file both use chapter-relative milliseconds. The videos contain selectable English subtitles and the site also supplies a WebVTT track for browser playback.
