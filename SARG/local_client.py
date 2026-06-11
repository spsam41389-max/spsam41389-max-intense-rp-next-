import asyncio
from typing import Any
import json
import os
import sys
import argparse
import httpx

# Configuration defaults
DEFAULT_EDGE_WS = "http://localhost:8080"
DEFAULT_LOCAL_API = "http://127.0.0.1:7777"


async def post_with_retry(edge_client: httpx.AsyncClient, url: str, **kwargs) -> httpx.Response:
    """Helper to perform HTTP POST requests to the edge server with retries and exponential backoff."""
    backoff = 0.5
    max_retries = 20
    for attempt in range(max_retries):
        try:
            response = await edge_client.post(url, **kwargs)
            if response.status_code == 200:
                return response
            print(f"[retry] POST to {url} failed with status {response.status_code}. Retrying in {backoff}s...")
        except asyncio.CancelledError:
            raise
        except Exception as e:
            print(f"[retry] POST to {url} raised exception {repr(e)}. Retrying in {backoff}s...")
        await asyncio.sleep(backoff)
        backoff = min(backoff * 2, 5.0)
    raise RuntimeError(f"Failed to POST to {url} after {max_retries} attempts.")


async def handle_tunnel_request(payload: Any, local_api_url: str, edge_url: str, edge_client: httpx.AsyncClient):
    if not isinstance(payload, dict):
        print(f"[error] Received non-dictionary payload from tunnel: {type(payload)}")
        return
    req_id = payload.get("id")
    path = payload.get("path", "/v1/chat/completions")
    method = payload.get("method", "POST")
    body = payload.get("body")

    target_url = f"{local_api_url.rstrip('/')}{path}"
    print(f"[{req_id}] Tunneling {method} {path} to local API: {target_url}")

    headers = {"Content-Type": "application/json"}

    try:
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(connect=10.0, read=120.0, write=30.0, pool=5.0)
        ) as local_http_client:

            if method == "POST":
                stream = body.get("stream", False) if isinstance(body, dict) else False

                if stream:
                    async with local_http_client.stream("POST", target_url, json=body, headers=headers) as response:
                        if response.status_code != 200:
                            err = f"Local API returned status {response.status_code}"
                            print(f"[{req_id}] Error: {err}")
                            await post_with_retry(edge_client, f"{edge_url}/tunnel/error/{req_id}", json={"message": err})
                            return

                        # Batch/buffer chunks to avoid round-trip bottlenecks and proxy rate limits
                        send_queue = asyncio.Queue()

                        async def sender_worker():
                            while True:
                                item = await send_queue.get()
                                if item is None:
                                    break

                                # Gather batch of available lines
                                batch = [item]
                                await asyncio.sleep(0.03)  # 30ms window to buffer lines
                                while not send_queue.empty():
                                    next_item = send_queue.get_nowait()
                                    if next_item is None:
                                        await send_queue.put(None)
                                        break
                                    batch.append(next_item)

                                joined_data = "".join(batch)
                                try:
                                    await post_with_retry(
                                        edge_client,
                                        f"{edge_url}/tunnel/chunk/{req_id}",
                                        json={"data": joined_data},
                                        timeout=15.0
                                    )
                                except Exception as e:
                                    print(f"[{req_id}] Failed to send chunk batch: {e}")

                        worker_task = asyncio.create_task(sender_worker())

                        async for line in response.aiter_lines():
                            if not line:
                                continue
                            await send_queue.put(f"{line}\n\n")

                        # Signal EOF and await sender worker
                        await send_queue.put(None)
                        await worker_task

                        # Send done signal
                        try:
                            await post_with_retry(
                                edge_client,
                                f"{edge_url}/tunnel/done/{req_id}",
                                timeout=15.0
                            )
                        except Exception as e:
                            print(f"[{req_id}] Failed to send done signal: {e}")

                else:
                    response = await local_http_client.post(target_url, json=body, headers=headers)
                    try:
                        res_body = response.json()
                    except Exception:
                        res_body = response.text
                    await post_with_retry(edge_client, f"{edge_url}/tunnel/respond/{req_id}", json={
                        "status_code": response.status_code,
                        "body": res_body
                    })

            else:
                response = await local_http_client.get(target_url, headers=headers)
                try:
                    res_body = response.json()
                except Exception:
                    res_body = response.text
                await post_with_retry(edge_client, f"{edge_url}/tunnel/respond/{req_id}", json={
                    "status_code": response.status_code,
                    "body": res_body
                })

    except httpx.ConnectError as e:
        err = f"Failed to connect to local API: {repr(e)}"
        print(f"[{req_id}] Error: {err}")
        try:
            await post_with_retry(edge_client, f"{edge_url}/tunnel/error/{req_id}", json={"message": err})
        except Exception:
            pass
    except httpx.TimeoutException as e:
        err = f"Request to local API timed out: {repr(e)}"
        print(f"[{req_id}] Error: {err}")
        try:
            await post_with_retry(edge_client, f"{edge_url}/tunnel/error/{req_id}", json={"message": err})
        except Exception:
            pass
    except httpx.RequestError as e:
        err = f"HTTP request error: {repr(e)}"
        print(f"[{req_id}] Error: {err}")
        try:
            await post_with_retry(edge_client, f"{edge_url}/tunnel/error/{req_id}", json={"message": err})
        except Exception:
            pass
    except asyncio.CancelledError:
        pass
    except Exception as e:
        err = f"Unexpected error: {repr(e)}"
        print(f"[{req_id}] Error: {err}")
        try:
            await post_with_retry(edge_client, f"{edge_url}/tunnel/error/{req_id}", json={"message": err})
        except Exception:
            pass


async def run_client(edge_url: str, local_api_url: str):
    # Automatically rewrite legacy WebSocket URLs if provided by user
    if edge_url.startswith("wss://"):
        edge_url = edge_url.replace("wss://", "https://").replace("/ws/tunnel", "")
    elif edge_url.startswith("ws://"):
        edge_url = edge_url.replace("ws://", "http://").replace("/ws/tunnel", "")
    edge_url = edge_url.rstrip("/")

    backoff = 1
    max_backoff = 60

    print(f"SARG Local Client starting...")
    print(f"Connecting to Edge Relay (HTTP): {edge_url}")
    print(f"Forwarding requests to: {local_api_url}")

    active_tasks = set()

    # Disable SSL verification warnings if necessary
    limits = httpx.Limits(max_keepalive_connections=50, max_connections=100)
    async with httpx.AsyncClient(verify=False, limits=limits) as edge_client:
        try:
            while True:
                try:
                    # Long poll: wait up to 35s to allow edge server to hold for 25s
                    # Explicitly request "Connection: close" to prevent HTTPX from trying to
                    # reuse a long-lived TCP socket that the proxy or server is closing.
                    response = await edge_client.get(
                        f"{edge_url}/tunnel/poll",
                        headers={"Connection": "close"},
                        timeout=httpx.Timeout(connect=10.0, read=35.0, write=10.0, pool=5.0)
                    )

                    if response.status_code == 200:
                        backoff = 1
                        payload = response.json()
                        task = asyncio.create_task(
                            handle_tunnel_request(payload, local_api_url, edge_url, edge_client)
                        )
                        active_tasks.add(task)
                        task.add_done_callback(active_tasks.discard)
                    elif response.status_code == 204:
                        # No content, poll again immediately
                        backoff = 1
                        continue
                    else:
                        print(f"Edge server returned status: {response.status_code}. Retrying...")
                        await asyncio.sleep(backoff)
                        backoff = min(backoff * 2, max_backoff)

                except (httpx.ConnectError, httpx.TimeoutException, httpx.RequestError, OSError) as e:
                    err_details = repr(e) if not str(e) else str(e)
                    print(f"Connection to SARG Edge Server failed: {err_details}")
                    print(f"Reconnecting in {backoff} seconds...")
                    await asyncio.sleep(backoff)
                    backoff = min(backoff * 2, max_backoff)
                except Exception as e:
                    print(f"Unexpected error in client main loop: {repr(e)}")
                    await asyncio.sleep(5)
        finally:
            for t in list(active_tasks):
                t.cancel()
            if active_tasks:
                await asyncio.gather(*active_tasks, return_exceptions=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="SARG Local Tunnel Client")
    parser.add_argument(
        "--edge-ws",
        default=os.environ.get("SARG_EDGE_WS", DEFAULT_EDGE_WS),
        help="URL of the Cloud Edge Relay Server (WebSocket URL will be auto-converted)"
    )
    parser.add_argument(
        "--local-api",
        default=os.environ.get("SARG_LOCAL_API", DEFAULT_LOCAL_API),
        help="Local URL of the running Intense RP Next API server"
    )

    args = parser.parse_args()

    try:
        asyncio.run(run_client(args.edge_ws, args.local_api))
    except KeyboardInterrupt:
        print("\nSARG Local Client stopped by user.")
        sys.exit(0)
