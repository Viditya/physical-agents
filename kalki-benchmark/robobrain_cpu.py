"""Run the official RoboBrain checkpoint on CPU against digest-verified camera frames."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
from time import perf_counter

from PIL import Image

from benchmark import CASE_MARKERS
from robobrain_export import MODEL, PROMPT

REVISION = "dc2235050da60d0edbdc47e0c756a596f8d48814"


def verified_frames(directory):
    """Validate all frame bytes before loading model weights."""
    for case in CASE_MARKERS:
        path = directory / f"{case}.png"
        digest = sha256(path.read_bytes()).hexdigest()
        meta = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
        if meta.get("source") != "live_gazebo_camera_and_poses" or meta.get("image_sha256") != digest:
            raise ValueError(f"Capture provenance failed for {case}")
        yield case, path, digest


def run(directory, output, threads):
    import torch
    from transformers import AutoModelForImageTextToText, AutoProcessor, GenerationConfig

    frames = list(verified_frames(directory))
    torch.set_num_threads(threads)
    torch.set_num_interop_threads(1)
    print(f"Loading {MODEL}@{REVISION} on CPU (bfloat16, {threads} threads)", flush=True)
    options = {"revision": REVISION, "trust_remote_code": False}
    processor = AutoProcessor.from_pretrained(MODEL, **options)
    model = AutoModelForImageTextToText.from_pretrained(
        MODEL, dtype=torch.bfloat16, device_map={"": "cpu"}, low_cpu_mem_usage=True,
        use_safetensors=True, attn_implementation="sdpa", **options,
    ).eval()
    eos = processor.tokenizer.eos_token_id
    kwargs = GenerationConfig(max_new_tokens=56, do_sample=False, eos_token_id=eos,
                              pad_token_id=processor.tokenizer.pad_token_id or eos)
    message = [{"role": "user", "content": [{"type": "image"}, {"type": "text", "text": PROMPT}]}]
    template = processor.apply_chat_template(message, tokenize=False, add_generation_prompt=True)
    results = {}
    output.parent.mkdir(parents=True, exist_ok=True)
    for case, path, digest in frames:
        started = perf_counter()
        with Image.open(path) as raw:
            image = raw.convert("RGB")
        inputs = processor(text=[template], images=[image], return_tensors="pt")
        with torch.inference_mode():
            sequence = model.generate(**inputs, generation_config=kwargs)
        answer = processor.batch_decode(sequence[:, inputs.input_ids.shape[1]:],
                                        skip_special_tokens=True, clean_up_tokenization_spaces=False)[0]
        elapsed = round(1000 * (perf_counter() - started), 1)
        results[case] = {"model": MODEL, "revision": REVISION, "backend": "transformers-cpu-bf16",
                         "image_sha256": digest, "answer": answer, "latency_ms": elapsed}
        # Write recoverable progress before running the next image.
        tmp = output.with_suffix(".tmp.json")
        tmp.write_text(json.dumps(results, indent=2, ensure_ascii=False)+"\n", encoding="utf-8")
        tmp.replace(output)
        print(f"Ran official checkpoint on {case}: {elapsed:.1f} ms; {len(answer)} response characters",
              flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture_directory", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--threads", type=int, choices=range(1,9),
                        default=max(1, min(4, len(os.sched_getaffinity(0)))))
    args = parser.parse_args()
    run(args.capture_directory, args.output, args.threads)
