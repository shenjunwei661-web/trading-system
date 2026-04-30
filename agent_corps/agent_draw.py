#!/usr/bin/env python3
"""
🎨 免费AI生图兵 — 基于 Pollinations.ai (无需API Key)
"""
import requests
import json
import os
from datetime import datetime
from pathlib import Path

# Pollinations.ai 免费API
TEXT2IMG_URL = "https://image.pollinations.ai/prompt/"

def generate_image(prompt, width=1024, height=768, model=None):
    """生成图片，返回本地文件路径"""
    # URL编码prompt
    import urllib.parse
    encoded = urllib.parse.quote(prompt)
    
    params = f"{encoded}"
    if model:
        params += f"&model={model}"
    params += f"&width={width}&height={height}&nologo=true"
    
    url = f"{TEXT2IMG_URL}{params}"
    
    output_dir = Path.home() / ".hermes" / "cache" / "images"
    output_dir.mkdir(parents=True, exist_ok=True)
    
    filename = f"gen_{datetime.now().strftime('%Y%m%d_%H%M%S')}.jpg"
    filepath = output_dir / filename
    
    try:
        resp = requests.get(url, timeout=60)
        if resp.status_code == 200:
            filepath.write_bytes(resp.content)
            return str(filepath)
        else:
            return f"Error: {resp.status_code}"
    except Exception as e:
        return f"Error: {e}"

if __name__ == "__main__":
    import sys
    prompt = " ".join(sys.argv[1:]) or "a cute cat"
    print(generate_image(prompt))
