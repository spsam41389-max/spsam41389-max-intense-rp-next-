import os
import re

DRIVERS_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILES_TO_PATCH = [
    "glm_driver.py",
    "aistudio_driver.py",
    "qwen_driver.py",
    "deepseek_driver.py",
    "moonshot_driver.py"
]

def patch_file(filename):
    filepath = os.path.join(DRIVERS_DIR, filename)
    if not os.path.exists(filepath):
        print(f"File not found: {filepath}")
        return

    print(f"Patching {filename}...")
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()

    # 1. Update keepalive_expiry=120.0 -> keepalive_expiry=10.0
    original_len = len(content)
    content = content.replace("keepalive_expiry=120.0", "keepalive_expiry=10.0")
    if "keepalive_expiry=120.0" not in content:
        print("  -> keepalive_expiry updated to 10.0 (or was already updated)")

    # 2. Update http2=True -> http2=False
    content = content.replace("http2=True", "http2=False")

    # 3. Add await self._reset_http_client() on exceptions
    # We want to insert 'await self._reset_http_client()' as the first statement in:
    # except httpx.ReadError as e:
    # except Exception as e: (if it's the one inside the route interception block)

    # Let's find all occurrences of:
    # except httpx.ReadError as e:
    # and add a line 'await self._reset_http_client()' with appropriate indentation.
    def replace_read_error(match):
        indent = match.group(1)
        original = match.group(0)
        # Check if already patched
        if "await self._reset_http_client()" in content[match.end():match.end() + 200]:
            return original
        return f"{indent}except httpx.ReadError as e:\n{indent}    await self._reset_http_client()"

    content = re.sub(r"^([ \t]*)except httpx\.ReadError as e:", replace_read_error, content, flags=re.MULTILINE)

    # Let's also do a similar search-and-replace for the specific Exception blocks inside the intercept handlers.
    # Typically, the Exception block follows right after the ReadError block or is adjacent to it.
    # To be extremely safe and precise, we look for:
    # except Exception as e:
    # that is close to the end of the route interceptor stream block.
    # Let's match:
    # except Exception as e:
    # and add the _reset_http_client call.
    def replace_exception_err(match):
        indent = match.group(1)
        original = match.group(0)
        # Check if this except block is part of the generator/route interception (contains aborted, response_queue, etc.)
        # Or if it's already patched
        following_content = content[match.end():match.end() + 250]
        if "await self._reset_http_client()" in following_content:
            return original
        # We only want to patch except Exception blocks inside route handlers or interceptors
        if any(term in following_content for term in ["response_queue", "aborted", "intercepted_request", "intercepted_response"]):
            return f"{indent}except Exception as e:\n{indent}    await self._reset_http_client()"
        return original

    content = re.sub(r"^([ \t]*)except Exception as e:", replace_exception_err, content, flags=re.MULTILINE)

    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"Finished patching {filename}.")

if __name__ == "__main__":
    for f in FILES_TO_PATCH:
        patch_file(f)
