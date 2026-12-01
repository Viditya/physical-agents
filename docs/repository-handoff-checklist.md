# Repository separation and review checklist

Updated: 2026-09-11. Checkmarks mean the stated outcome was verified; they do
not imply live-service validation or production readiness.

## Verified foundations

- [x] Private [complex-document-grounding-poc](https://github.com/M-Files-AI/complex-document-grounding-poc)
  created for document-service comparisons, separate from physical-agent research.
- [x] Document repository Python scaffold and Copilot/Claude guidance committed
  and pushed (`b354492`); no DI implementation claimed by that bootstrap.
- [x] Physical-research guidance and corrected proposal merged in
  [PR #8](https://github.com/M-Files-AI/physical-agents-research/pull/8).
- [x] Follow-up work isolated in a fresh topic-branch worktree, leaving the
  existing demo worktree's pending changes untouched.

## This follow-up

- [x] Canonical guidance requires topic branches, PR review, and user-controlled merge.
- [x] PR template requests verification, evidence, limitations, and progress updates.
- [x] Claude role wrappers reference the same detailed role definitions as Copilot.
- [ ] User reviews and merges this follow-up PR.
- [ ] End-to-end role/skill discovery exercised in both Copilot and Claude Code.

## Document experiment handoff (tracked there)

Use the [document evaluation plan](https://github.com/M-Files-AI/complex-document-grounding-poc/blob/main/docs/evaluation-plan.md)
for implementation and validation status. Pending PRs may carry newer checklist
updates than `main`.

The document repository owns DI (Azure Document Intelligence), CU (Azure Content
Understanding), Gemini comparisons, and local metadata setup discovery. Its
first implementation PR covers DI extraction and offline verification; live
service validation, LLM reasoning, and downstream metadata consumption are
distinct milestones, not implied by a working parser.

Do not move customer files or publish raw results as part of this handoff.
Extract a shared module only after both repositories demonstrate a concrete
need; no cross-repository runtime dependency is currently required.

## KALKI headless inspection replay

- [x] Synthetic fixture, read-only Gazebo-to-ROS bridge, and two-lane cloud
  workflow prepared in [the replay directory](../kalki-replay-phase2/).
- [x] 12 offline tests passed, including the expected record / hold / hold
  decisions and rejection of missing or misframed poses.
- [x] Verified live Gazebo-to-ROS transport on ROS 2 Lyrical / Gazebo Jetty.
- [x] Verified the ROS 2 Jazzy / Gazebo Harmonic compatibility lane.
- [x] [Replay PR #1](https://github.com/Viditya/physical-agents/pull/1) merged at the user’s request after both [live CI lanes](https://github.com/Viditya/physical-agents/actions/runs/46564182657) passed.

## KALKI camera grounding

- [x] Camera benchmark merged as [PR #2](https://github.com/Viditya/physical-agents/pull/2).
- [x] [Live Gazebo Jetty capture](https://github.com/Viditya/physical-agents/actions/runs/46565313771)
  verified the six fixture cases: color-only matched four, and color plus shape matched all six.
- [x] [Official RoboBrain comparison](https://github.com/Viditya/physical-agents/actions/runs/46566602882) merged in [PR #3](https://github.com/Viditya/physical-agents/pull/3): 4/6 decisions, with two false accepts (no target and green decoy).

## KALKI physical camera handoff

- [x] Conservative board identity, four-reference calibration, workspace margin,
  restricted-footprint, target-size, and three-frame stability policy implemented
  in `kalki-field/`.
- [x] Thirteen synthetic camera fixtures and the ROS 2 image-to-evidence smoke
  test pass locally. The fixtures are software evidence and do not represent a
  physical camera acceptance.
- [ ] Lyrical and Jazzy cloud workflow passes on the hardware-handoff branch.
- [ ] User prints and mounts the marker kit, rigidly mounts a rectified camera,
  and surveys the four reference centers.
- [ ] Physical acceptance sequence records one valid target and each required
  `HOLD` fault with robot motion disabled.
