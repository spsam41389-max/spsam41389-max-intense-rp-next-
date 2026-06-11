import sys
import json
import asyncio
from playwright.async_api import async_playwright

# Standalone Playwright Subprocess Worker
# Communicates with parent process via JSON lines over standard input/output (stdin/stdout)

class BrowserWorker:
    def __init__(self):
        self.playwright = None
        self.browser = None
        self.context = None
        self.page = None
        self.is_running = True

    async def run(self):
        # Read from stdin line-by-line
        reader = asyncio.StreamReader()
        protocol = asyncio.StreamReaderProtocol(reader)
        await asyncio.get_event_loop().connect_read_pipe(lambda: protocol, sys.stdin)

        while self.is_running:
            line_bytes = await reader.readline()
            if not line_bytes:
                # Parent stdin closed -> clean exit immediately
                break
            
            try:
                line = line_bytes.decode("utf-8").strip()
                if not line:
                    continue
                req = json.loads(line)
                req_id = req.get("id")
                action = req.get("action")
                args = req.get("args", {})
                
                asyncio.create_task(self.dispatch_action(req_id, action, args))
            except Exception as e:
                self.send_response(None, "error", {"message": f"Malformed IPC request: {e}"})

        await self.cleanup()

    def send_response(self, req_id, status, payload):
        resp = {"id": req_id, "status": status}
        resp.update(payload)
        sys.stdout.write(json.dumps(resp) + "\n")
        sys.stdout.flush()

    async def dispatch_action(self, req_id, action, args):
        try:
            method = getattr(self, f"action_{action}", None)
            if callable(method):
                await method(req_id, args)
            else:
                self.send_response(req_id, "error", {"message": f"Unknown action: {action}"})
        except Exception as e:
            self.send_response(req_id, "error", {"message": str(e)})

    async def action_launch(self, req_id, args):
        """Launches the Playwright browser context."""
        if self.browser:
            self.send_response(req_id, "success", {})
            return

        self.playwright = await async_playwright().start()
        headless = args.get("headless", False)
        launch_args = args.get("args", [])
        
        self.browser = await self.playwright.chromium.launch(headless=headless, args=launch_args)
        
        storage_state = args.get("storage_state")
        context_options = args.get("context_options", {})
        
        self.context = await self.browser.new_context(
            storage_state=storage_state,
            **context_options
        )
        self.page = await self.context.new_page()
        self.send_response(req_id, "success", {})

    async def action_call_method(self, req_id, args):
        """Executes a direct method call on self.page or self.context."""
        obj_name = args.get("object")
        method_name = args.get("method")
        method_args = args.get("args", [])
        method_kwargs = args.get("kwargs", {})

        obj = getattr(self, obj_name, None)
        if not obj:
            self.send_response(req_id, "error", {"message": f"Object not found: {obj_name}"})
            return

        method = getattr(obj, method_name, None)
        if not method:
            self.send_response(req_id, "error", {"message": f"Method not found: {method_name} on {obj_name}"})
            return

        res = method(*method_args, **method_kwargs)
        if asyncio.iscoroutine(res):
            res = await res
            
        self.send_response(req_id, "success", {"result": self.serialize_result(res)})

    async def action_locator_action(self, req_id, args):
        """Resolves a locator on self.page and executes a method on it."""
        selector = args.get("selector")
        nth = args.get("nth")
        last = args.get("last", False)
        method_name = args.get("method")
        method_args = args.get("args", [])
        method_kwargs = args.get("kwargs", {})

        if not self.page:
            self.send_response(req_id, "error", {"message": "Page not initialized"})
            return

        loc = self.page.locator(selector)
        if nth is not None:
            loc = loc.nth(int(nth))
        if last:
            loc = loc.last

        method = getattr(loc, method_name, None)
        if not method:
            self.send_response(req_id, "error", {"message": f"Method not found on locator: {method_name}"})
            return

        res = method(*method_args, **method_kwargs)
        if asyncio.iscoroutine(res):
            res = await res

        self.send_response(req_id, "success", {"result": self.serialize_result(res)})

    def serialize_result(self, val):
        # We only return JSON-serializable primitives. Complex Playwright classes (like Page/Browser) are skipped.
        if val is None or isinstance(val, (int, float, str, bool, list, dict)):
            return val
        try:
            # Try to convert to string if not serializable
            json.dumps(val)
            return val
        except Exception:
            return str(val)

    async def action_save_state(self, req_id, args):
        """Saves the context storage state to the specified path."""
        path = args.get("path")
        if not self.context:
            self.send_response(req_id, "error", {"message": "Context not initialized"})
            return
        if not path:
            self.send_response(req_id, "error", {"message": "Missing path argument"})
            return
        try:
            await self.context.storage_state(path=path)
            self.send_response(req_id, "success", {})
        except Exception as e:
            self.send_response(req_id, "error", {"message": f"Failed to save state: {e}"})

    async def action_ping(self, req_id, args):
        """Health check ping to test responsiveness."""
        status_info = {
            "browser_connected": self.browser.is_connected() if self.browser else False,
            "page_closed": self.page.is_closed() if self.page else True,
            "responsive": False
        }
        
        if self.page and not status_info["page_closed"]:
            try:
                # 1.5 second timeout to check responsiveness
                await asyncio.wait_for(self.page.evaluate("1"), timeout=1.5)
                status_info["responsive"] = True
            except Exception:
                status_info["responsive"] = False

        self.send_response(req_id, "success", {"result": "pong", "info": status_info})

    async def action_close(self, req_id, args):
        await self.cleanup()
        self.send_response(req_id, "success", {})

    async def cleanup(self):
        self.is_running = False
        try:
            if self.page:
                await self.page.close()
            if self.context:
                await self.context.close()
            if self.browser:
                await self.browser.close()
            if self.playwright:
                await self.playwright.stop()
        except Exception:
            pass
        self.page = None
        self.context = None
        self.browser = None
        self.playwright = None

if __name__ == "__main__":
    worker = BrowserWorker()
    asyncio.run(worker.run())
