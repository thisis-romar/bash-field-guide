# Motion and graph design for the Bash films

The 16 teaching chapters animate 95 diagrams and 36 verified terminal demonstrations. In the six source-index chapters, a moving ruler locates each cited timestamp in the original lesson. The videos share the continuous SpeechKit recording's chapter boundaries and contain 47 timestamped source figures.

## Tool selection

BRAG's classic workflow develops a short storyboard and passes it to Hyperframes for composition and rendering. We used its approach of putting one visible action on each beat. We made a six-second Hyperframes prototype of Bash routing output into a log. The CLI rendered 180 frames at 720p and 30 fps, and its browser check passed. [BRAG](https://github.com/latent-spaces/brag) · [Hyperframes compositions](https://hyperframes.heygen.com/concepts/compositions)

| Tool | Fit for this guide |
| --- | --- |
| **GSAP and D3 Shape** | The selected pairing. A seekable GSAP timeline makes reusable easing curves, and D3 supplies the same cubic link geometry for a cable and the value travelling along it. The picture can evolve while the original voice controls the cuts. [GSAP timeline](https://gsap.com/docs/v3/GSAP/gsap.timeline/) · [D3 links](https://d3js.org/d3-shape/link) |
| **Hyperframes** | An effective option for a bespoke scene or short trailer made with HTML and SVG. It uses headless Chrome to capture a composition. Converting the full guide would add a new composition pipeline for the existing scenes, subtitles and source links. [Capture engine](https://hyperframes.heygen.com/packages/engine) |
| **Motion Canvas** | A TypeScript authoring editor for hand-directed vector work. Time markers and animated code edits fit individual tutorials when those scenes are being authored from scratch. [Time events](https://motioncanvas.io/docs/time-events/) · [Code animations](https://motioncanvas.io/docs/code/) |
| **Remotion** | A frame-addressable React renderer that fits a codebase already using React for the diagrams or preview UI. [Frame controls](https://www.remotion.dev/docs/api) · [Rendering](https://www.remotion.dev/docs/render) |
| **ELK or Graphviz** | Automatic layout for a larger process graph. ELK supports fixed ports and orthogonal edges. Graphviz `dot` supplies hierarchical layout. In these lessons, the same positions make it easier to track a pipe or descriptor across a state change. [ELK Layered](https://eclipse.dev/elk/reference/algorithms/org-eclipse-elk-layered.html) · [Graphviz dot](https://www.graphviz.org/docs/layouts/dot/) |

## What moves

- Reversing redirections changes the connection from stdout or stderr one operator at a time. The row and warning travel along their resulting paths. [Chapter 4 at 0:43](https://thisis-romar.github.io/bash-field-guide/video-04.html#t=43.265)
- The words in an argument arrive together or in separate slots depending on quotation. The service tokens in a data pipeline swap physical positions before the counts appear. [Chapter 3 at 1:00](https://thisis-romar.github.io/bash-field-guide/video-03.html#t=59.974) · [Chapter 9 at 0:23](https://thisis-romar.github.io/bash-field-guide/video-09.html#t=23.341)
- A freed slot takes the next worker. A new report moves from its staging path to the published path only after validation. [Chapter 14 at 2:38](https://thisis-romar.github.io/bash-field-guide/video-14.html#t=158.224) · [Chapter 10 at 0:30](https://thisis-romar.github.io/bash-field-guide/video-10.html#t=30.071)

`compile-motion.mjs` samples the pinned GSAP timeline and D3 curves. Python and libass place those samples on the existing caption clock. FFmpeg retains the full 30 fps during motion and uses held frames for settled diagrams so readers have time to read commands and labels. The terminal types and displays captured Bash input and output. Source figures enter briefly and hold long enough to inspect their contents and source.

## Rebuilding and checking

Regenerate the motion curves with `npm ci` and `npm run build:primitives` from this directory. Commit the updated `motion-primitives.json` with any changes to the presets. A local video rebuild can use those checked-in samples directly. [Runtime and narration build](../terminal/README.md)

The Pages workflow checks the dependency lock and curve samples, runs the Bash examples in Chromium and renders the films. It decodes the outputs, checks each source image, caption track and narration edit, then samples visible diagram or source-ruler motion in each exported MP4. The full recording includes a chapter mark for each of the 22 videos. [Published motion checks](https://thisis-romar.github.io/bash-field-guide/motion-checks.json)
