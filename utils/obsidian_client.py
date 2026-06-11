import httpx
import asyncio
import re
import urllib.parse
from typing import Dict, Any, List, Tuple
from utils.logger import Logger

DEFAULT_TIMEOUT = 30.0
OBSIDIAN_BATCH_SIZE = 50

class ObsidianHostValidationError(Exception):
    pass

class ObsidianClient:
    @staticmethod
    def validate_host(host: str) -> None:
        """SSRF safety check similar to validateObsidianHost in DLE."""
        if not host or not host.strip():
            raise ObsidianHostValidationError("Obsidian host is empty")
        
        raw = host.strip().lower().replace("[", "").replace("]", "")
        blocked_exact = {"169.254.169.254", "metadata.google.internal", "100.100.100.200", "0.0.0.0"}
        if raw in blocked_exact:
            raise ObsidianHostValidationError(f"Obsidian host '{host}' is blocked (metadata/zero address).")
            
        if raw.isdigit() or raw.startswith("0x"):
            raise ObsidianHostValidationError(f"Obsidian host '{host}' uses a numeric/hex IP shorthand.")
            
        if re.search(r"(^|\.)0\d+(\.|$)", raw):
            raise ObsidianHostValidationError(f"Obsidian host '{host}' uses octal IP notation.")
            
        if raw in ("localhost", "localhost.localdomain"):
            return
            
        if raw == "::1":
            return
            
        if raw.startswith("fd") and len(raw) >= 4 and raw[4] == ":":  # ULA
            return
            
        if raw.startswith("fe80:"):  # Link local
            return
            
        if raw.startswith("::ffff:127."):
            return
            
        v4_match = re.match(r"^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})$", raw)
        if v4_match:
            octets = [int(x) for x in v4_match.groups()]
            if any(x > 255 for x in octets):
                raise ObsidianHostValidationError(f"Obsidian host '{host}' is not a valid IPv4 address.")
                
            a, b = octets[0], octets[1]
            if a == 100 and b >= 64 and b <= 127:  # CGNAT
                raise ObsidianHostValidationError(f"Obsidian host '{host}' is in the CGNAT range.")
                
            is_loopback = (a == 127)
            is_rfc1918 = (a == 10) or (a == 172 and b >= 16 and b <= 31) or (a == 192 and b == 168)
            is_link_local = (a == 169 and b == 254)
            
            if is_loopback or is_rfc1918 or is_link_local:
                return
                
            raise ObsidianHostValidationError(f"Obsidian host '{host}' is a public IP — refusing to send API key.")
            
        raise ObsidianHostValidationError(f"Obsidian host '{host}' is not a recognized local address.")

    @staticmethod
    def encode_vault_path(vault_path: str) -> str:
        return "/".join(urllib.parse.quote(segment) for segment in vault_path.split("/"))

    @classmethod
    async def obsidian_fetch(
        cls,
        host: str,
        port: int,
        api_key: str,
        path: str,
        use_https: bool = False,
        method: str = "GET",
        accept: str = "application/json",
        body: bytes = None,
        content_type: str = None,
        timeout: float = DEFAULT_TIMEOUT
    ) -> Tuple[int, str]:
        cls.validate_host(host)
        protocol = "https" if use_https else "http"
        url = f"{protocol}://{host}:{port}{path}"
        
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Accept": accept
        }
        if body is not None and content_type:
            headers["Content-Type"] = content_type
            
        async with httpx.AsyncClient(verify=False) as client:
            try:
                response = await client.request(
                    method=method,
                    url=url,
                    headers=headers,
                    content=body,
                    timeout=timeout
                )
                return response.status_code, response.text
            except Exception as e:
                Logger.warning(f"Obsidian request failed: {e}")
                raise e

    @classmethod
    async def test_connection(cls, host: str, port: int, api_key: str, use_https: bool = False) -> Dict[str, Any]:
        try:
            status, text = await cls.obsidian_fetch(
                host=host,
                port=port,
                api_key=api_key,
                path="/vault/",
                use_https=use_https,
                timeout=5.0
            )
            if status == 200:
                return {"ok": True, "authenticated": True}
            elif status in (401, 403):
                return {"ok": False, "error": f"Authentication failed (HTTP {status}). Check API key."}
            return {"ok": False, "error": f"HTTP {status}"}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    @classmethod
    async def list_all_files(
        cls,
        host: str,
        port: int,
        api_key: str,
        directory: str = "",
        depth: int = 0,
        use_https: bool = False
    ) -> Dict[str, Any]:
        if depth >= 20:
            raise Exception(f"Directory nesting too deep at '{directory}'")
            
        url_path = f"/vault/{cls.encode_vault_path(directory)}/" if directory else "/vault/"
        status, text = await cls.obsidian_fetch(
            host=host,
            port=port,
            api_key=api_key,
            path=url_path,
            use_https=use_https
        )
        
        if status != 200:
            raise Exception(f"Failed to list files at '{directory}': HTTP {status}")
            
        try:
            listing = httpx.json.loads(text)
        except Exception as e:
            raise Exception(f"Failed to parse directory listing: {e}")
            
        files = listing.get("files", [])
        all_files = []
        prefix = f"{directory}/" if directory else ""
        
        dirs = []
        for file in files:
            if file.endswith("/"):
                dirs.append(prefix + file[:-1])
            else:
                all_files.append(prefix + file)
                
        partial = False
        if dirs:
            # Gather files from subdirectories in batches
            DIR_BATCH = 10
            for i in range(0, len(dirs), DIR_BATCH):
                batch = dirs[i:i + DIR_BATCH]
                tasks = [
                    cls.list_all_files(host, port, api_key, d, depth + 1, use_https)
                    for d in batch
                ]
                results = await asyncio.gather(*tasks, return_exceptions=True)
                for res in results:
                    if isinstance(res, dict):
                        all_files.extend(res.get("files", []))
                        if res.get("partial"):
                            partial = True
                    else:
                        partial = True
                        Logger.warning(f"Failed to list directory batch: {res}")
                        
        return {"files": all_files, "partial": partial}

    @classmethod
    async def fetch_all_md_files(
        cls,
        host: str,
        port: int,
        api_key: str,
        use_https: bool = False
    ) -> Dict[str, Any]:
        listing = await cls.list_all_files(host, port, api_key, use_https=use_https)
        all_files = listing.get("files", [])
        partial = listing.get("partial", False)
        md_files = [f for f in all_files if f.endswith(".md")]
        
        results = []
        failed = 0
        
        async def fetch_single(filename: str):
            nonlocal failed
            try:
                status, data = await cls.obsidian_fetch(
                    host=host,
                    port=port,
                    api_key=api_key,
                    path=f"/vault/{cls.encode_vault_path(filename)}",
                    use_https=use_https,
                    accept="text/markdown"
                )
                if status == 200:
                    return {"filename": filename, "content": data}
                failed += 1
                return None
            except Exception as e:
                failed += 1
                Logger.warning(f"Failed to fetch Obsidian file '{filename}': {e}")
                return None

        # Fetch in batches to avoid overwhelming connections
        for i in range(0, len(md_files), OBSIDIAN_BATCH_SIZE):
            batch = md_files[i:i + OBSIDIAN_BATCH_SIZE]
            tasks = [fetch_single(f) for f in batch]
            batch_results = await asyncio.gather(*tasks)
            for res in batch_results:
                if res:
                    results.append(res)
                    
        return {"files": results, "total": len(md_files), "failed": failed, "partial": partial}

    @classmethod
    async def write_note(
        cls,
        host: str,
        port: int,
        api_key: str,
        filename: str,
        content: str,
        use_https: bool = False
    ) -> Dict[str, Any]:
        try:
            # Prevent directory traversal
            normalized = filename.replace("\\", "/")
            if normalized.startswith("/") or any(s in ("..", ".") for s in normalized.split("/")):
                raise Exception("Path traversal not allowed")
                
            status, text = await cls.obsidian_fetch(
                host=host,
                port=port,
                api_key=api_key,
                path=f"/vault/{cls.encode_vault_path(normalized)}",
                use_https=use_https,
                method="PUT",
                body=content.encode("utf-8"),
                content_type="text/markdown",
                accept="text/markdown"
            )
            if status in (200, 204):
                return {"ok": True}
            return {"ok": False, "error": f"HTTP {status}: {text[:200]}"}
        except Exception as e:
            return {"ok": False, "error": str(e)}
