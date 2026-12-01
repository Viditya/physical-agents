# Evidence confirmation experiment

Replay the same six camera observations using the official RoboBrain measurements.
The existing color-and-shape decision has authority. A valid model prediction can only
confirm that decision if it passes the existing inspection gate and is within 15 normalized
units of the image detector's point (about 7.7 px on the fixed 512 px image). This
threshold is a fixture policy, about a quarter of a marker diameter, not a production calibration.
Where both agree, the recorded point still comes from the image detector. A primary hold
always wins. A missing, invalid, ambiguous, restricted, or spatially different model response
cannot allow a record.

The confirmation workflow downloads the verified Jetty camera and official model runs, scores
them without another inference call, and uploads the per-case decision trace. A model-only
false accept is an evidence record where ground truth required a hold. A guarded false hold is
a hold where ground truth permitted recording. This is a replay on the same six fixtures used
to design the policy, not an independent safety or reliability claim. Both detectors can fail
together. Leave the policy experimental until it is evaluated on separate fixtures and then on
appropriate production data; the code sends no actuation commands.

```sh
python -m unittest discover -s kalki-guard -v
python kalki-guard/confirm.py captures model/raw-responses.json evidence/confirmation.json
```
