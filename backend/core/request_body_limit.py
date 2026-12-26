"""Bound HTTP request bodies before parsing or running endpoint dependencies."""
import asyncio

from starlette.responses import JSONResponse

DEFAULT_LIMIT = 1024 * 1024
PDF_UPLOAD_LIMIT = 11 * 1024 * 1024  # 10 MiB file plus multipart overhead.
READ_TIMEOUT = 30


def request_path(scope):
    path = scope.get("path", "")
    root_path = scope.get("root_path", "")
    if root_path and path.startswith(root_path + "/"):
        path = path[len(root_path):]
    return path


def is_pdf_upload(scope):
    return scope["method"] == "POST" and request_path(scope).rstrip("/") == "/rag/upload"


class BodyLimitMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        limit = PDF_UPLOAD_LIMIT if is_pdf_upload(scope) else DEFAULT_LIMIT

        async def reject(status, detail):
            await JSONResponse({"detail": detail}, status_code=status)(scope, receive, send)

        lengths = [value for name, value in scope.get("headers", []) if name.lower() == b"content-length"]
        transfer_encodings = [value for name, value in scope.get("headers", [])
                              if name.lower() == b"transfer-encoding"]
        # The ASGI server may already have rejected ambiguous wire framing.
        # Fail closed if conflicting framing headers reach the application.
        if lengths and transfer_encodings:
            return await reject(400, "Conflicting request framing")
        declared = None
        if lengths:
            raw = lengths[0]
            if len(lengths) != 1 or not raw or len(raw) > 20 or not raw.isdigit():
                return await reject(400, "Invalid Content-Length")
            declared = int(raw)
            if declared > limit:
                return await reject(413, "Request body exceeds size limit")

        body = bytearray()
        try:
            async with asyncio.timeout(READ_TIMEOUT):
                while True:
                    message = await receive()
                    if message["type"] == "http.disconnect":
                        return
                    if message["type"] != "http.request":
                        return await reject(400, "Invalid request body")
                    chunk = message.get("body", b"")
                    if len(chunk) > limit - len(body):
                        return await reject(413, "Request body exceeds size limit")
                    body.extend(chunk)
                    if not message.get("more_body", False):
                        break
        except TimeoutError:
            return await reject(408, "Request body read timed out")
        if declared is not None and declared != len(body):
            return await reject(400, "Invalid Content-Length")

        # Replay exactly one complete body to the framework; no handler is
        # invoked on an oversized, incomplete or timed-out upload.
        complete = bytes(body)
        del body
        delivered = False

        async def replay():
            nonlocal delivered, complete
            if not delivered:
                delivered = True
                message = {"type":"http.request","body":complete,"more_body":False}
                complete = b""
                return message
            return await receive()

        await self.app(scope, replay, send)
