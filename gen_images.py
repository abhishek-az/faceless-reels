# /// script
# requires-python = ">=3.10,<3.14"
# dependencies = [
#   "torch>=2.6",
#   "diffusers>=0.36",
#   "transformers>=4.51",
#   "accelerate",
#   "pillow>=10",
#   "bitsandbytes>=0.45; sys_platform != 'darwin'",
# ]
# [tool.uv.sources]
# torch = [{ index = "pytorch-cu128", marker = "sys_platform != 'darwin'" }]
# [[tool.uv.index]]
# name = "pytorch-cu128"
# url = "https://download.pytorch.org/whl/cu128"
# explicit = true
# ///
"""Generate reel images with Z-Image Turbo through PyTorch (NVIDIA CUDA, or Apple MPS).

usage: uv run gen_images.py jobs.json
jobs.json: [{"prompt": "...", "out": "/abs/s0.jpg", "seed": 7}, ...]
Loads the model once, then prints "ok <k>/<n>" after each image is saved.

render.py calls this on Windows/Linux when nvidia-smi exists. Macs use mflux instead (faster there).
"""
import json, sys

import torch
from diffusers import ZImagePipeline

MODEL = "Tongyi-MAI/Z-Image-Turbo"
WIDTH, HEIGHT = 576, 1024  # multiples of 16; render.py upscales to 1080x1920


def load():
    if torch.cuda.is_available():
        vram = torch.cuda.get_device_properties(0).total_memory / 1e9
        name = torch.cuda.get_device_name(0)
        if vram >= 20:  # desktop cards: whole bf16 model on the GPU
            print(f"GPU {name} {vram:.0f}GB: bf16, all on GPU", flush=True)
            return ZImagePipeline.from_pretrained(MODEL, torch_dtype=torch.bfloat16).to("cuda")
        # laptops (6-16 GB): 4-bit transformer + text encoder (~6 GB total) instead of ~20 GB bf16.
        # ponytail: untested below 6 GB VRAM; enable_sequential_cpu_offload() is the slower fallback.
        from diffusers.quantizers import PipelineQuantizationConfig
        q = PipelineQuantizationConfig(
            quant_backend="bitsandbytes_4bit",
            quant_kwargs={"load_in_4bit": True, "bnb_4bit_quant_type": "nf4",
                          "bnb_4bit_compute_dtype": torch.bfloat16},
            components_to_quantize=["transformer", "text_encoder"])
        print(f"GPU {name} {vram:.0f}GB: 4-bit + CPU offload", flush=True)
        pipe = ZImagePipeline.from_pretrained(MODEL, torch_dtype=torch.bfloat16, quantization_config=q)
        pipe.enable_model_cpu_offload()
        return pipe
    if torch.backends.mps.is_available():
        print("Apple GPU (MPS): bf16", flush=True)
        return ZImagePipeline.from_pretrained(MODEL, torch_dtype=torch.bfloat16).to("mps")
    raise SystemExit("no CUDA or MPS GPU found; render.py should have used Pollinations")


def main(jobs_path):
    jobs = json.load(open(jobs_path, encoding="utf-8"))
    pipe = load()
    for k, j in enumerate(jobs, 1):
        gen = torch.Generator("cpu").manual_seed(int(j["seed"]))
        img = pipe(prompt=j["prompt"], width=WIDTH, height=HEIGHT, num_inference_steps=9,
                   guidance_scale=0.0, generator=gen).images[0]  # Turbo: 9 steps, no CFG
        img.convert("RGB").save(j["out"], quality=95)
        print(f"ok {k}/{len(jobs)}", flush=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
