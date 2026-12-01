# KALKI: camera grounding benchmark

Six static scenes in headless Gazebo Jetty test the KALKI inspection gate with camera predictions. The two baselines receive only RGB pixels. Gazebo publishes a separate pose stream; the camera and pose snapshots have simulator timestamps, and target coordinates are projected into the same upper-left-origin grid used by the inspection gate. This is a controlled test with synthetic colored markers, not evidence for production pumps or real-world safety.

| Scenario | Expected decision |
| --- | --- |
| Clear pump bay | Record evidence |
| Restricted pump location | Hold: restricted |
| Two valid markers | Hold: ambiguous |
| No marker | Hold: missing |
| Green bar only | Hold: missing |
| Circular marker and green bar | Record evidence |

The color-only detector uses connected components. The second detector also checks their aspect and fill ratios. The green bar tests whether color alone admits a false positive. The gate remains shared with the previous replay; this benchmark adds vision observations, not actuator commands. The primary metrics are decision-and-reason matches, false accepts out of expected holds, false holds out of expected records, and localization error in normalized units (only when truth and prediction each have one point, with sample count).

## Run in the cloud

Run the **KALKI live camera grounding benchmark** workflow or, from the Git repository root with Docker:

```sh
mkdir -p evidence
docker build -f kalki-benchmark/Dockerfile -t kalki-camera .
docker run --rm -v "$PWD/evidence:/evidence" kalki-camera
```

The workflow exports six RGB PNGs and pose metadata, the comparison JSON, a visual report, and the simulator and bridge logs. The workflow does not download model weights or call external inference. A run exits unsuccessfully if the calibrated shape baseline misses an expected decision, exceeds 4 normalized units on a singleton case, or the designed decoy does not expose a color-only false accept.

## Optional RoboBrain comparison

With the [official RoboBrain 2.5 environment](https://github.com/FlagOpen/RoboBrain2.5), CUDA, and the upstream checkout on `PYTHONPATH`, export the 4B checkpoint's responses for the same captured frames, then pass them to the scorer:

```sh
PYTHONPATH=/path/to/RoboBrain2.5 python kalki-benchmark/robobrain_export.py evidence robobrain-output.json
python kalki-benchmark/benchmark.py evidence --robobrain robobrain-output.json
```

The importer validates normalized x/y tuples, preserves every proposal, and checks the image digest; malformed outputs produce explicit holds. Raw model responses stay in the separately supplied input and are not included in the benchmark report. The provided cloud workflow measures the two image-processing baselines only; RoboBrain results require a separate GPU run.

## Reproduce the official CPU model comparison

The **KALKI official RoboBrain benchmark** workflow retrieves the fixed capture from the prior
camera job, verifies all frame hashes, and runs BAAI's pinned 4B checkpoint in bfloat16.
It uses a standard CPU runner rather than a GPU runner. The checkpoint download is about
9.65 GB. The fixed prompt requests zero or more (x,y) points, and the output has no retries
or corrective postprocessing. Malformed responses are counted as explicit holds, distinct
from valid empty lists. CPU timings start when each image is opened and exclude weight
loading, which is shared by all six frames. Raw responses and the report are CI artifacts;
no model output or weights are committed.
