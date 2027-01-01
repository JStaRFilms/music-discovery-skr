"""Private loopback service, owned by the Windows WebView2 process."""
import os
import secrets
import socket
import sys
import threading

import uvicorn
from fastapi import Request, Response

from .server import create_app


def main():
    app = create_app(require_model_download=True)
    token = secrets.token_urlsafe(32)
    sock = socket.socket()
    sock.bind(('127.0.0.1', 0))
    host = f'127.0.0.1:{sock.getsockname()[1]}'

    @app.middleware('http')
    async def authorize(request: Request, call_next):
        if request.headers.get('host') != host or request.headers.get('x-discovery-session') != token:
            return Response(status_code=403)
        response = await call_next(request)
        response.headers['Cache-Control'] = 'no-store'
        response.headers['Content-Security-Policy'] = "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'"
        return response

    server = uvicorn.Server(uvicorn.Config(app, log_config=None, access_log=False))

    def supervise():
        while not server.started:
            if server.should_exit:
                return
            threading.Event().wait(0.025)
        print(f'http://{host} {token}', flush=True)
        # The host owns the write end. EOF also covers an unexpected host exit.
        sys.stdin.buffer.read(1)
        server.should_exit = True

    threading.Thread(target=supervise, daemon=True).start()
    server.run(sockets=[sock])


if __name__ == '__main__':
    os.environ['HF_HUB_OFFLINE'] = '1'
    os.environ['HF_HUB_DISABLE_TELEMETRY'] = '1'
    main()
