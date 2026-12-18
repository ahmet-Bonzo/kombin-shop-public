"""Local-only mock payment HTTP API; never accepts real card data."""
import json
from decimal import Decimal, InvalidOperation
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock
from uuid import uuid4
from django.core.management.base import BaseCommand


def make_server(port):
    records, lock = {}, Lock()
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args): pass
        def reply(self, status, body):
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        def do_POST(self):
            if self.path != '/charge': return self.reply(404, {'error': 'not_found'})
            try:
                length = int(self.headers.get('Content-Length', '0'))
                if not 0 < length <= 8192: raise ValueError()
                body = json.loads(self.rfile.read(length))
                key = self.headers.get('Idempotency-Key', '')
                amount = Decimal(body['amount'])
                if not key or not body.get('order_id') or not amount.is_finite() or amount < 0:
                    raise ValueError()
                if body.get('token') not in ('approved', 'declined'): raise ValueError()
            except (ValueError, InvalidOperation, KeyError, TypeError, AttributeError):
                return self.reply(400, {'error': 'invalid_request'})
            with lock:
                if key in records:
                    old_body, result = records[key]
                    if old_body != body: return self.reply(409, {'error': 'key_reused'})
                else:
                    result = {'status': 'succeeded' if body['token'] == 'approved' else 'declined',
                              'reference': str(uuid4())}
                    records[key] = body, result
            self.reply(200, result)
    return ThreadingHTTPServer(('127.0.0.1', port), Handler)


class Command(BaseCommand):
    help = 'Yerel mock ödeme API: 127.0.0.1:9001. Yeniden başlatınca idempotency belleği sıfırlanır.'
    def add_arguments(self, parser): parser.add_argument('--port', type=int, default=9001)
    def handle(self, *args, **options):
        server = make_server(options['port'])
        self.stdout.write('Mock ödeme API hazır. Gerçek kart bilgisi kullanma.')
        try: server.serve_forever()
        except KeyboardInterrupt: pass
        finally: server.server_close()
