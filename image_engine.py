"""Generate labeled, procedural automotive dashboard PNG datasets.
Optional diffusion backend is deliberately opt-in and downloads model weights.
"""
from __future__ import annotations
import csv
import json
import random
import time
from pathlib import Path

CODES = ['P0301', 'P0302', 'P0420', 'P0171', 'P0442', 'P0138', 'P0135', 'P0100']


def generate_procedural_images(folder, count=5, seed=7):
    from PIL import Image, ImageDraw, ImageFont
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    records = []
    for i in range(count):
        code = CODES[i % len(CODES)]
        w, h = 512, 320
        image = Image.new('RGB', (w, h), (rng.randint(7,25), rng.randint(12,27), rng.randint(20,40)))
        d = ImageDraw.Draw(image)
        d.rounded_rectangle((22, 20, 490, 300), radius=25, fill=(29, 38, 55), outline=(103, 124, 151), width=3)
        d.ellipse((45, 75, 225, 255), outline=(90, 109, 131), width=9)
        d.arc((61, 90, 209, 239), 210, 330, fill=(255, 172, 58), width=7)
        angle = rng.randint(200, 320)
        import math
        x = int(135 + 62 * math.cos(math.radians(angle)))
        y = int(165 + 62 * math.sin(math.radians(angle)))
        d.line((135, 165, x, y), fill=(230, 235, 242), width=6)
        d.ellipse((126, 156, 144, 174), fill=(248, 192, 74))
        d.rounded_rectangle((259, 94, 468, 244), radius=10, fill=(6, 15, 20), outline=(67, 97, 107), width=2)
        d.text((282, 118), 'ENGINE DIAGNOSTIC', fill=(123, 193, 200))
        d.text((288, 159), code, fill=(255, 183, 64), stroke_width=1)
        d.text((283, 210), 'SERVICE REQUIRED', fill=(224, 104, 83))
        filename = f'panel_{i+1:04d}.png'
        image.save(folder / filename)
        records.append({'id': f'image_{i+1:04d}', 'modality':'image', 'path': filename,
                        'label': code, 'caption': f'Synthetic automotive instrument panel displaying diagnostic code {code}.',
                        'engine': 'Pillow procedural renderer', 'verification': 'synthetic_label_matches_rendered_text',
                        'factual_status':'not_assessed', 'synthetic': True})
    _write_metadata(folder, records)
    return records


def generate_diffusion_images(folder, prompts, model_id='runwayml/stable-diffusion-v1-5'):
    """Optional real text-to-image diffusion. Requires compatible GPU, torch, diffusers and model license."""
    import torch
    from diffusers import StableDiffusionPipeline
    if not torch.cuda.is_available():
        raise RuntimeError('Diffusion backend requires CUDA for this configuration. Use procedural image mode instead.')
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    pipe = StableDiffusionPipeline.from_pretrained(model_id, torch_dtype=torch.float16, safety_checker=None)
    pipe.enable_attention_slicing()
    pipe = pipe.to('cuda')
    rows=[]
    for i, prompt in enumerate(prompts):
        img = pipe(prompt, num_inference_steps=20, width=512, height=512).images[0]
        name=f'diffusion_{i+1:04d}.png'
        img.save(folder/name)
        rows.append({'id':f'diffusion_{i+1:04d}', 'modality':'image', 'path':name, 'caption':prompt,
                     'engine':model_id, 'verification':'unverified', 'factual_status':'not_assessed','synthetic':True})
    _write_metadata(folder,rows)
    return rows


def _write_metadata(folder, records):
    with (folder/'metadata.jsonl').open('w', encoding='utf8') as f:
        for row in records:
            f.write(json.dumps(row, ensure_ascii=False)+'\n')
    if records:
        with (folder/'metadata.csv').open('w', newline='', encoding='utf8') as f:
            writer=csv.DictWriter(f, fieldnames=sorted(set().union(*(r.keys() for r in records))), extrasaction='ignore')
            writer.writeheader()
            writer.writerows(records)
