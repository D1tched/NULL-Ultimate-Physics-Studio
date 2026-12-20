# NULL Ultimate Physics Studio

**Create material-comparison physics animations locally, from project generation to the final MP4.**

![MIT code license](https://img.shields.io/badge/code-MIT-2ea44f)
![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776ab)
![Blender](https://img.shields.io/badge/Blender-rendering-f5792a)
![Status: experimental](https://img.shields.io/badge/status-experimental-orange)

NULL is a Windows-first desktop application for independent creators and students. It combines procedural experiment generation, bounded simulation recipes, Blender rendering and contact-driven audio. It is an animation-production tool, **not a general-purpose engineering simulator**. The project was developed through AI-assisted coding with iterative creator testing and direction.

<p align="center">
  <img src="docs/evidence/workflow-brush/proof/Bristle-Stiffness-0-percent.png" width="31%" alt="Historical Blender render: soft rectangular brush bed">
  <img src="docs/evidence/material-titles-auto-final/PROOF/Material-Title-Still.png" width="31%" alt="Actual draft render with material title and percentage">
  <img src="docs/evidence/workflow-brush/proof/Bristle-Stiffness-100-percent.png" width="31%" alt="Historical Blender render: stiff rectangular brush bed">
</p>

*Actual draft Blender renders from development. Brush images show the earlier typography; center image demonstrates the later title patch. These are not UI mockups or production-quality claims.* [One-second material title motion proof](docs/evidence/material-titles-auto-final/PROOF/Glass%20Ball%20on%20Steel%20-%20Ball%20Drop%20-%20PREVIEW.mp4).

## Features

- **500 distinct, validated JSON configurations** in ten experiment families; durations are 12, 24 and 36 seconds. Browse, multi-select, search, filter by status, generate variations or build a custom project from the supported vocabulary.
- **66 material presets and 2,211 unordered material-pair definitions.** The registry is a routing and compatibility catalogue, not 2,211 calibrated physics engines.
- Five standard relative levels: 0 / 25 / 50 / 75 / 100 for ascending comparisons; viscosity, cloth and elastic stiffness are reversed. Custom levels are supported for manual generation.
- Offline text-to-project composer; optional local Ollama JSON generation (validated against supported schema).
- Full-FPS solver and audio preflight, full-length low-resolution audiovisual previews, exact-project approval, 1080 × 1920 / 60 FPS final presets, ETA and persistent queue.
- Persistent preview/final history with green ticks and counters. Optional five-minute automatic final countdown, pause/resume, review/exclude and cancellation.
- Contact-driven Foley mixing, rolling envelopes and audio-only remixes using cached or recomputed telemetry. Defaults 35% intensity / 65% exaggeration / Balanced frequency.
- Manrope typography, automatic material-specific titles and descriptive output filenames. 4–10 minute compilation builder, landscape output with pillarboxing.

## Quick start

1. Install [Python](https://www.python.org/downloads/) 3.11+ with Tkinter, [Blender](https://www.blender.org/download/), and [FFmpeg](https://ffmpeg.org/download.html) (including FFprobe). No Python packages are required for the ordinary GUI; Blender supplies its own NumPy.
2. Clone or extract this repository to a new directory. On Windows run **CHECK.bat** and **LAUNCH.bat**. On other systems use `python3 cli.py --check` and `python3 studio.py`; graphical desktop and external tool paths are required.
3. Open **Settings** and select executable paths/output folder if necessary. Open **Generator / library**, check a short project and queue its preview.
4. Start the queue. Watch and listen to the complete preview before approving the full render. Test one short final before running a large batch.
5. For unattended rendering, explicitly enable **Auto-final after 5 min** before starting the queue. It begins after all previews have completed. Pause, review/exclude or cancel as needed. This opt-in bypasses per-video visual approval, not preflight checks.

See [installation and migration](docs/INSTALLATION.md), [workflow](docs/WORKFLOW.md), [limitations](docs/LIMITATIONS.md) and [test evidence](docs/TESTING.md).

## Experiment coverage

| Family | Projects | Implementation scope |
|---|---:|---|
| Rigid | 80 | Bullet sphere/box contacts, drops, ramps, cascades |
| Jelly | 60 | Constraint lattice and legacy torus models |
| Brush | 60 | Rectangular bristle beds with prescribed probe travel |
| Elastic | 50 | Lattice or membrane stretch/press |
| Liquid | 60 | Native Mantaflow path; successful bake not yet verified in test environment |
| Granular | 40 | Coarse particle contacts and relative compaction |
| Magnetic | 30 | Approximate attraction, not electromagnetic simulation |
| Cloth | 30 | Pinned spring membrane, no full self-collision |
| Compression | 40 | Prescribed load proxy and contact constraints |
| Mixed | 50 | Bounded one-way interactions; some liquid cases route to Mantaflow |

The library has 167 twelve-second, 167 twenty-four-second and 166 thirty-six-second projects. All 500 are schema-validated; not all have been individually rendered, listened to or physically validated.

## Architecture

```text
studio.py / generator_ui.py         Tkinter UI, project generation and queue
ultimate_generator.py / director.py   deterministic and optional local AI plans
scene_schema.py / lab_schema.py      schema validation and supported recipes
studio_render.py / core.py           rendering, preflight, media verification
scene_worker.py / lab_worker.py      Blender scenes and bounded solvers
fluid_worker.py / blender_worker.py   native liquid and legacy experiments
acoustics.py / continuous_audio.py   material-based Foley and rolling sound
approval.py / auto_final.py          exact-plan approval and countdown
render_history.py / compilation.py   persistent results and video compilation
projects/                            500 reusable JSON projects + index
tests/                               automated tests
docs/                                technical guides and evidence
```

## Verification

The merged code passed **45 automated unit and headless workflow tests**. A fresh static scan evaluated **500 projects and 4,515 shot records: 440 PASS, 60 LIMITED (brush recipes), 0 FAIL** for the initial-geometry check. This is not a full motion audit. All 500 short synthetic audio cue tests and all 2,211 pair routing checks passed. A [fresh rigid-body draft render](docs/evidence/current-render/Glass-on-Steel-Smoke-Preview.mp4) also passed media verification and an audio-only remix retained the exact video stream. Historical proof includes representative solver runs, actual Blender draft renders, successful audio remux with matching H.264 stream hashes, and a retained native-fluid failure report.

Windows GUI installation, sustained RTX 5060/OptiX render performance, full native liquid bake, Ollama integration and all 500 final videos have not been verified in the release test environment. See the [test report](docs/TESTING.md) for the precise scope.

## Contribute

Bug reports with a project JSON, Blender version, failure log and short preview are particularly useful. Read [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md) and [CHANGELOG.md](CHANGELOG.md).

## License and credits

Original project code and documentation are offered under the [MIT License](LICENSE). Third-party sample audio is CC0; Manrope is SIL OFL 1.1. These assets retain their separate licenses. Blender, FFmpeg, NumPy, Python and Ollama are installed separately and governed by their own licenses. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for all source recording links and derivations.

No cloud API keys, model weights, personal rendering history or third-party executable binaries are bundled.
