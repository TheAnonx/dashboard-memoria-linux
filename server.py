'Local HTTP server for Dashboard da Memoria V6.'

from __future__ import annotations
import argparse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
from pathlib import Path
import threading
from typing import Any
from urllib.parse import parse_qs, urlparse

from collector import TelemetryCollector


BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / 'static'


def create_handler(collector: TelemetryCollector):
    class DashboardHandler(BaseHTTPRequestHandler):
        protocol_version = 'HTTP/1.1'

        def log_message(self, format: str, *args: Any) -> None:
            return

        def _send_bytes(self, status: int, content_type: str, payload: bytes) -> None:
            self.send_response(status)
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(payload)))
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(payload)

        def _send_json(self, status: int, data: dict[str, Any]) -> None:
            raw = json.dumps(data, ensure_ascii=False).encode('utf-8')
            self._send_bytes(status, 'application/json; charset=utf-8', raw)

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            route = parsed.path
            qs = parse_qs(parsed.query)

            # Em loopback, recusa outros nomes no Host (protege contra DNS rebinding).
            if self.server.server_address[0].startswith('127.'):
                name = urlparse('//' + self.headers.get('Host', '')).hostname
                if name not in ('127.0.0.1', 'localhost'):
                    self._send_json(HTTPStatus.FORBIDDEN, {'error': 'Host nao permitido'})
                    return

            if route == '/api/health':
                self._send_json(HTTPStatus.OK, {'status': 'ok', 'proc_dir': str(collector.proc_dir)})
                return

            if route == '/api/snapshot':
                try:
                    snap = collector.collect_snapshot()
                    query = (qs.get('q', [''])[0]).strip().lower()
                    limit_raw = (qs.get('limit', [''])[0]).strip().lower()
                    procs = snap['processes']
                    if query:
                        procs = [p for p in procs if query in p['name'].lower() or query == str(p['pid'])]
                    if limit_raw and limit_raw != 'all':
                        try:
                            lim = max(1, int(limit_raw))
                            procs = procs[:lim]
                        except ValueError:
                            pass
                    snap['processes'] = procs
                    snap['filtered_count'] = len(procs)
                    self._send_json(HTTPStatus.OK, snap)
                except Exception as exc:
                    self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {'error': str(exc)})
                return

            rel = 'index.html' if route in ('', '/') else route.lstrip('/')
            target = (STATIC_DIR / rel).resolve()
            if not str(target).startswith(str(STATIC_DIR.resolve())) or not target.is_file():
                self._send_json(HTTPStatus.NOT_FOUND, {'error': 'Recurso nao encontrado'})
                return
            ctype, _ = mimetypes.guess_type(str(target))
            if not ctype:
                ctype = 'application/octet-stream'
            elif ctype.startswith('text/') or ctype == 'application/javascript':
                ctype = f'{ctype}; charset=utf-8'
            self._send_bytes(HTTPStatus.OK, ctype, target.read_bytes())

    return DashboardHandler


def run_server(host: str = '127.0.0.1', port: int = 8056, proc_dir: str = '/proc') -> ThreadingHTTPServer:
    collector = TelemetryCollector(proc_dir=Path(proc_dir))
    collector.sample_metrics(force=True)
    stop_evt = threading.Event()

    def bg_loop() -> None:
        while not stop_evt.wait(collector.sample_interval_s):
            try:
                collector.sample_metrics()
            except Exception:
                pass

    t = threading.Thread(target=bg_loop, daemon=True)
    t.start()
    srv = ThreadingHTTPServer((host, port), create_handler(collector))
    srv._stop_evt = stop_evt  # type: ignore[attr-defined]
    srv._collector = collector  # type: ignore[attr-defined]
    return srv


def main() -> None:
    parser = argparse.ArgumentParser(description='Servidor local do Dashboard da Memoria V6')
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=8056)
    parser.add_argument('--proc-dir', default='/proc')
    args = parser.parse_args()
    srv = run_server(host=args.host, port=args.port, proc_dir=args.proc_dir)
    print(f'http://{args.host}:{srv.server_address[1]}', flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv._stop_evt.set()  # type: ignore[attr-defined]
        srv.server_close()


if __name__ == '__main__':
    main()
