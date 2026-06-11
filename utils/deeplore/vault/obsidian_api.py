import asyncio
import aiohttp
import json
import logging
from typing import Dict, Any, List

logger = logging.getLogger(__name__)

class ObsidianClient:
    def __init__(self, host: str, api_key: str):
        self.host = host.rstrip('/')
        self.api_key = api_key
        
    @property
    def headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Accept": "application/json"
        }
        
    async def get_all_files(self) -> List[str]:
        url = f"{self.host}/search/"
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(url, headers=self.headers, json={"query": ""}) as response:
                    if response.status == 200:
                        data = await response.json()
                        return [item.get("filename") for item in data if item.get("filename")]
                    logger.error(f"[Obsidian] Failed to get files: {response.status}")
        except Exception as e:
            logger.error(f"[Obsidian] Error getting files: {e}")
        return []
        
    async def get_file_content(self, filepath: str) -> str:
        url = f"{self.host}/vault/{filepath}"
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, headers=self.headers) as response:
                    if response.status == 200:
                        return await response.text()
        except Exception as e:
            logger.error(f"[Obsidian] Error getting file {filepath}: {e}")
        return ""
