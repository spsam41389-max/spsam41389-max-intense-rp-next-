import asyncio
import json
import os
import uuid
from contextlib import asynccontextmanager
from typing import Dict, Any, Optional
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, JSONResponse
import httpx

# Attempt to import google-antigravity for the agentic fallback
try:
    from google.antigravity import Agent, LocalAgentConfig
    ANTIGRAVITY_AVAILABLE = True
except ImportError:
    ANTIGRAVITY_AVAILABLE = False


# Tunnel Registry: request_id -> asyncio.Queue
response_queues: Dict[str, asyncio.Queue] = {}

# Queue of pending requests to dispatch to the client
pending_requests: asyncio.Queue = asyncio.Queue()

# Tracks the timestamp of the last poll from the local client
last_poll_time: float = 0.0


async def _keepalive_self_ping():
    """
    Sends periodic HTTP pings to ourselves so the HF Space never goes to sleep.
    HF Spaces sleep after ~5 minutes of no HTTP traffic.
    """
    await asyncio.sleep(60)  # Let the Space fully start first
    space_host = os.environ.get("SPACE_HOST", "")
    if not space_host:
        return
    health_url = f"https://{space_host}/health"
    async with httpx.AsyncClient(timeout=10.0) as client:
        while True:
            try:
                await client.get(health_url)
            except Exception:
                pass
            await asyncio.sleep(120)  # Every 2 minutes


@asynccontextmanager
async def lifespan(app: FastAPI):
    task = asyncio.create_task(_keepalive_self_ping())
    yield
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass


app = FastAPI(title="SARG Cloud Edge Server", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"],
    max_age=600,
)


@app.get("/health")
async def health_check():
    now = asyncio.get_event_loop().time()
    return {
        "status": "online",
        "local_client_connected": (now - last_poll_time <= 35.0),
        "antigravity_fallback_available": ANTIGRAVITY_AVAILABLE
    }


@app.get("/tunnel/poll")
async def tunnel_poll():
    """
    Long-polling endpoint for the local client.
    Waits up to 25s for an incoming request.
    """
    global last_poll_time
    last_poll_time = asyncio.get_event_loop().time()
    try:
        # Long poll: wait up to 25 seconds for a request
        req = await asyncio.wait_for(pending_requests.get(), timeout=25.0)
        return JSONResponse(content=req, status_code=200, headers={"Connection": "close"})
    except asyncio.TimeoutError:
        return Response(status_code=204, headers={"Connection": "close"})


@app.post("/tunnel/chunk/{req_id}")
async def tunnel_chunk(req_id: str, request: Request):
    """
    Receives an LLM response chunk from the local client and puts it into the response queue.
    """
    if req_id not in response_queues:
        raise HTTPException(status_code=404, detail="Request not found or expired")
    queue = response_queues[req_id]
    try:
        payload = await request.json()
        chunk_data = payload.get("data")
        await queue.put(chunk_data)
        return {"status": "ok"}
    except Exception as e:
        await queue.put(e)
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/tunnel/done/{req_id}")
async def tunnel_done(req_id: str):
    """
    Signals that the stream has finished.
    """
    if req_id not in response_queues:
        raise HTTPException(status_code=404, detail="Request not found or expired")
    queue = response_queues[req_id]
    try:
        await queue.put(None)  # EOF
        return {"status": "ok"}
    except Exception as e:
        await queue.put(e)
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/tunnel/respond/{req_id}")
async def tunnel_respond(req_id: str, request: Request):
    """
    Receives non-streaming responses from the local client and puts them into the response queue.
    """
    if req_id not in response_queues:
        raise HTTPException(status_code=404, detail="Request not found or expired")
    queue = response_queues[req_id]
    try:
        payload = await request.json()
        await queue.put(payload)
        return {"status": "ok"}
    except Exception as e:
        await queue.put(e)
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/tunnel/error/{req_id}")
async def tunnel_error(req_id: str, request: Request):
    """
    Receives error messages from the local client and puts them as HTTPExceptions into the response queue.
    """
    if req_id not in response_queues:
        raise HTTPException(status_code=404, detail="Request not found or expired")
    queue = response_queues[req_id]
    try:
        payload = await request.json()
        err_msg = payload.get("message", "Unknown error from client")
        await queue.put(HTTPException(status_code=500, detail=err_msg))
        return {"status": "ok"}
    except Exception as e:
        await queue.put(e)
        raise HTTPException(status_code=500, detail=str(e))


async def call_google_antigravity_fallback(payload: Dict[str, Any]) -> StreamingResponse:
    """Invokes Google Antigravity Agent when local client is offline."""
    if not ANTIGRAVITY_AVAILABLE:
        raise HTTPException(
            status_code=503,
            detail="Local client is offline and Antigravity SDK is unavailable."
        )
    gemini_key = os.environ.get("GEMINI_API_KEY")
    if not gemini_key:
        raise HTTPException(
            status_code=500,
            detail="Local client is offline and GEMINI_API_KEY is not set."
        )

    print("Executing agentic fallback via Google Antigravity SDK...")
    if not isinstance(payload, dict):
        raise HTTPException(
            status_code=400,
            detail="Invalid request payload structure. Expected a JSON object."
        )
    messages = payload.get("messages", [])
    if not isinstance(messages, list):
        messages = [messages] if messages is not None else []

    prompt_parts = []
    for m in messages:
        role = "user"
        content = ""
        if isinstance(m, dict):
            role = m.get("role", "user") or "user"
            content = m.get("content", "") or ""
        elif isinstance(m, (list, tuple)):
            if len(m) >= 2:
                role = m[0]
                content = m[1]
            elif len(m) == 1:
                content = m[0]
        elif isinstance(m, str):
            content = m

        prompt_parts.append(f"{str(role).capitalize()}: {str(content)}")

    prompt_parts.append("Assistant: ")
    prompt = "\n".join(prompt_parts)

    async def sse_generator():
        try:
            config = LocalAgentConfig(model="gemini-3.5-flash", api_key=gemini_key)
            async with Agent(config=config) as agent:
                response = await agent.chat(prompt)
                chunk_id = f"chatcmpl-{uuid.uuid4()}"
                yield f"data: {json.dumps({'id': chunk_id, 'object': 'chat.completion.chunk', 'choices': [{'index': 0, 'delta': {'role': 'assistant', 'content': ''}, 'finish_reason': None}]})}\n\n"
                async for token in response:
                    yield f"data: {json.dumps({'id': chunk_id, 'object': 'chat.completion.chunk', 'choices': [{'index': 0, 'delta': {'content': token}, 'finish_reason': None}]})}\n\n"
                yield f"data: {json.dumps({'id': chunk_id, 'object': 'chat.completion.chunk', 'choices': [{'index': 0, 'delta': {}, 'finish_reason': 'stop'}]})}\n\n"
                yield "data: [DONE]\n\n"
        except Exception as err:
            yield f"data: {json.dumps({'error': {'message': str(err), 'type': 'fallback_error'}})}\n\n"
            yield "data: [DONE]\n\n"

    return StreamingResponse(sse_generator(), media_type="text/event-stream")


@app.post("/v1/chat/completions")
async def chat_completions(request: Request):
    payload = await request.json()
    stream = payload.get("stream", False)

    now = asyncio.get_event_loop().time()
    if now - last_poll_time > 35.0:
        print("No active local client tunnel. Falling back to Antigravity...")
        return await call_google_antigravity_fallback(payload)

    req_id = f"req-{uuid.uuid4().hex}"
    queue: asyncio.Queue = asyncio.Queue()
    response_queues[req_id] = queue

    try:
        await pending_requests.put({
            "id": req_id,
            "path": "/v1/chat/completions",
            "method": "POST",
            "body": payload
        })
    except Exception as e:
        response_queues.pop(req_id, None)
        print(f"Failed to forward to client: {e}")
        return await call_google_antigravity_fallback(payload)

    if stream:
        async def response_generator():
            try:
                while True:
                    try:
                        chunk = await asyncio.wait_for(queue.get(), timeout=90.0)
                    except asyncio.TimeoutError:
                        print(f"[{req_id}] Stream timed out.")
                        break
                    if chunk is None:
                        break
                    if isinstance(chunk, HTTPException):
                        raise chunk
                    if isinstance(chunk, Exception):
                        raise chunk
                    yield chunk
            finally:
                response_queues.pop(req_id, None)

        return StreamingResponse(response_generator(), media_type="text/event-stream")
    else:
        try:
            response_data = await asyncio.wait_for(queue.get(), timeout=90.0)
            response_queues.pop(req_id, None)
            if isinstance(response_data, Exception):
                raise response_data
            status_code = 200
            body = {}
            if isinstance(response_data, dict):
                body = response_data.get("body", {})
                status_code = response_data.get("status_code", 200)
            elif isinstance(response_data, (list, tuple)):
                if len(response_data) >= 2:
                    status_code = response_data[0]
                    body = response_data[1]
                elif len(response_data) == 1:
                    body = response_data[0]
            else:
                body = response_data

            return JSONResponse(
                content=body if isinstance(body, (dict, list)) else {"result": body},
                status_code=int(status_code)
            )
        except asyncio.TimeoutError:
            response_queues.pop(req_id, None)
            return await call_google_antigravity_fallback(payload)
        except HTTPException:
            raise
        except Exception as e:
            response_queues.pop(req_id, None)
            raise HTTPException(status_code=500, detail=str(e))


@app.get("/v1/models")
async def list_models():
    now = asyncio.get_event_loop().time()
    if now - last_poll_time > 35.0:
        return {"object": "list", "data": [{"id": "gemini-3.5-flash", "object": "model", "owned_by": "google"}]}

    req_id = f"req-{uuid.uuid4().hex}"
    queue: asyncio.Queue = asyncio.Queue()
    response_queues[req_id] = queue

    try:
        await pending_requests.put({
            "id": req_id,
            "path": "/v1/models",
            "method": "GET",
            "body": None
        })
        response_data = await asyncio.wait_for(queue.get(), timeout=10.0)
        response_queues.pop(req_id, None)
        if isinstance(response_data, Exception):
            raise response_data
        status_code = 200
        body = {}
        if isinstance(response_data, dict):
            body = response_data.get("body", {})
            status_code = response_data.get("status_code", 200)
        elif isinstance(response_data, (list, tuple)):
            if len(response_data) >= 2:
                status_code = response_data[0]
                body = response_data[1]
            elif len(response_data) == 1:
                body = response_data[0]
        else:
            body = response_data

        return JSONResponse(
            content=body if isinstance(body, (dict, list)) else {"result": body},
            status_code=int(status_code)
        )
    except Exception as e:
        response_queues.pop(req_id, None)
        print(f"Error querying models: {e}")
        return {"object": "list", "data": [{"id": "gemini-3.5-flash", "object": "model", "owned_by": "google"}]}


if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", 8080))
    uvicorn.run(app, host="0.0.0.0", port=port)
