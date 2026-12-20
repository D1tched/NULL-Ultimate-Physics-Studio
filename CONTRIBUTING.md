# Contributing

Thank you for helping improve NULL. This experimental project welcomes small, reproducible changes.

1. Fork/clone, create a feature branch, and set up dependencies in docs/INSTALLATION.md.
2. Use one short project and CPU draft previews while iterating; don't rely on GPU-specific behavior without a test.
3. Run `python run_tests.py` and relevant QA. For solver changes, include before/after endpoint comparisons, contact checks and a short actual video if possible; clearly distinguish simulation, visual and audio validation. Don't claim all 500 projects passed based on a single sample.
4. Preserve backwards-compatible JSON loading, stable catalogue identifiers and separate personal data. Don't change percentages or replace native solvers silently.
5. Submit a focused pull request describing the issue, tests, platform and limitations. Add changelog notes for user-visible changes. Use licensed assets with source, author, license and transformations recorded.
6. By contributing original code, you agree to its distribution under the project MIT license; third-party assets must retain their own terms.

Bug reports: attach the smallest JSON reproducer, exact application/Blender/FFmpeg versions, renderer/device, relevant log excerpt, expected/actual behavior and optional low-resolution preview. Remove private paths, credentials, personal recordings and account data.
