"""Short-lived loopback service for one source job's read-only scheduler query."""
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import secrets
import threading

from .slurm_recovery import local_scheduler_terminal_evidence


@contextmanager
def scheduler_bridge(source, job_id, project):
    identity = {'source': str(Path(source).resolve()), 'job_id': str(job_id), 'project': str(Path(project).resolve())}
    token = secrets.token_urlsafe(32)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            if self.path != '/terminal' or not secrets.compare_digest(self.headers.get('Authorization', ''), 'Bearer ' + token):
                self.send_error(403)
                return
            try:
                length = int(self.headers.get('Content-Length', '0'))
                if not 0 < length <= 4096:
                    raise ValueError('Invalid request length')
                self.connection.settimeout(5)
                requested = json.loads(self.rfile.read(length))
                normalized = {'source': str(Path(requested['source']).resolve()),
                              'job_id': requested['job_id'], 'project': str(Path(requested['project']).resolve())}
                if set(requested) != set(identity) or normalized != identity:
                    self.send_error(403)
                    return
                evidence = local_scheduler_terminal_evidence(**identity)
                evidence = dict(evidence)
                for key in ('source', 'project'):
                    if evidence[key] != requested[key]:
                        evidence['host_' + key] = evidence[key]
                        evidence[key] = requested[key]
                payload = json.dumps(evidence).encode()
            except Exception:
                self.send_error(409, 'Terminal source not verified')
                return
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    server.daemon_threads = True
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield {'LAKEBENCH_SLURM_BRIDGE': f'http://127.0.0.1:{server.server_port}/terminal',
               'LAKEBENCH_SLURM_BRIDGE_TOKEN': token}
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
