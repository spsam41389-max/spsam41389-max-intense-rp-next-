import os
import glob

DRIVERS_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
driver_files = glob.glob(os.path.join(DRIVERS_DIR, "*_driver.py"))

for filepath in driver_files:
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()
    
    if "keepalive_expiry=10.0" in content:
        content = content.replace("keepalive_expiry=10.0", "keepalive_expiry=120.0")
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(content)
        print(f"Bumped keepalive to 120.0 in {os.path.basename(filepath)}")
