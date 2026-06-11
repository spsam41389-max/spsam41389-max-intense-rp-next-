import os
import re

files = [
    "qwen_driver.py",
    "glm_driver.py",
    "aistudio_driver.py",
    "deepseek_driver.py",
    "moonshot_driver.py",
    "perplexity_driver.py"
]

def process_file(filename):
    with open(filename, "r") as f:
        lines = f.readlines()
    
    out_lines = []
    for line in lines:
        if "async with httpx.AsyncClient() as client:" in line:
            indent = line[:len(line) - len(line.lstrip())]
            out_lines.append(indent + 'if getattr(self, "_http_client", None) is None or self._http_client.is_closed:\n')
            out_lines.append(indent + '    limits = httpx.Limits(max_keepalive_connections=20, max_connections=40, keepalive_expiry=120.0)\n')
            out_lines.append(indent + '    self._http_client = httpx.AsyncClient(http2=True, limits=limits, verify=False)\n')
            out_lines.append(indent + 'client = self._http_client\n')
            out_lines.append(indent + 'if True:\n')
        else:
            out_lines.append(line)
            
    with open(filename, "w") as f:
        f.writelines(out_lines)
    print(f"Processed {filename}")

for f in files:
    if os.path.exists(f):
        process_file(f)
