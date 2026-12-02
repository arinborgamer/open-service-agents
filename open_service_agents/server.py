"""Local operator API plus public signed-webhook/download endpoints. Use TLS proxy online."""
import hmac
import json
import os
import time
import threading
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs
from . import collaboration, media, models, payments, studio, storefront
from .exports import bundle, pdf_bytes
from . import __version__


def make_server(store, host="127.0.0.1", port=8787, *, preview=False):
    api_token = payments.secret("OSA_API_TOKEN")
    creator_rate_lock = threading.Lock()
    creator_times = {}

    class Handler(BaseHTTPRequestHandler):
        server_version = "OpenServiceAgents/" + __version__

        def setup(self):
            super().setup()
            self.connection.settimeout(15)

        def log_message(self, *_):
            # URLs contain private download capabilities. Never log them.
            pass

        def reply(self, status, value, content_type="application/json"):
            raw = value if isinstance(value, bytes) else json.dumps(value).encode()
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Content-Type-Options", "nosniff")
            if urlsplit(self.path).path == '/creator':
                # Export previews contain application-generated inline CSS; sandboxed frames have no scripts.
                policy = "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; font-src 'self'; img-src 'self' data:; connect-src 'self'; frame-src 'self' blob:; form-action 'self'; base-uri 'none'; frame-ancestors 'none'"
            else:
                policy = "default-src 'none'; script-src 'self'; style-src 'self'; font-src 'self'; img-src 'self' data:; connect-src 'self'; frame-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'"
            self.send_header('Content-Security-Policy', policy)
            if content_type == "application/zip":
                self.send_header("Content-Disposition", 'attachment; filename="product.zip"')
            if content_type == 'application/pdf':
                self.send_header('Content-Disposition', 'attachment; filename="product.pdf"')
            self.end_headers()
            self.wfile.write(raw)

        def authorized(self):
            if not hmac.compare_digest(self.headers.get("Authorization", ""), "Bearer " + api_token):
                raise PermissionError("Operator authentication required.")

        def creator_project(self):
            header = self.headers.get('Authorization', '')
            project_id = collaboration.authenticate(store, header[7:] if header.startswith('Bearer ') else '')
            with creator_rate_lock:
                now = time.time()
                for key in list(creator_times):
                    creator_times[key] = [t for t in creator_times[key] if t > now - 60]
                    if not creator_times[key]:
                        del creator_times[key]
                times = creator_times.setdefault(project_id, [])
                if len(times) >= 90:
                    raise ValueError('Too many requests. Wait a minute and try again.')
                times.append(now)
            return project_id

        def read_body(self):
            if self.headers.get("Transfer-Encoding"):
                raise ValueError("Chunked requests not supported.")
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 250000:
                raise ValueError("Request body must contain 1-250000 bytes.")
            return self.rfile.read(length)

        def do_GET(self):
            try:
                path = urlsplit(self.path).path
                if path == '/product-themes.css':
                    from .product_design import stylesheet, identity_css
                    css=stylesheet()
                    pid=parse_qs(urlsplit(self.path).query).get('product',[None])[0]
                    if pid:
                        css+=identity_css(storefront.get_page(store,pid)['design'])
                    return self.reply(200,css.encode(),'text/css; charset=utf-8')
                if path.startswith('/fonts/'):
                    from .product_design import FONT_DIRECTORY, FONT_FILES
                    name=path[len('/fonts/'):]
                    if name not in FONT_FILES:
                        return self.reply(404,{'error':'Font not found'})
                    return self.reply(200,(FONT_DIRECTORY/name).read_bytes(),'font/ttf' if name.endswith('.ttf') else 'text/plain; charset=utf-8')
                assets = {"/": ("index.html", "text/html; charset=utf-8"), "/studio": ("index.html", "text/html; charset=utf-8"),
                          "/app.js": ("app.js", "text/javascript"), "/creative.js": ("creative.js", "text/javascript"),
                          "/creative.css": ("creative.css", "text/css"), "/style.css": ("style.css", "text/css"),
                          "/workspace.js": ("workspace.js", "text/javascript"), "/workspace.css": ("workspace.css", "text/css"),
                          "/readers.js": ("readers.js", "text/javascript"),
                          "/creator": ("creator.html", "text/html; charset=utf-8"),
                          "/creator.js": ("creator.js", "text/javascript"), "/creator.css": ("creator.css", "text/css"),
                          "/collaboration.js": ("collaboration.js", "text/javascript"),
                          "/collaboration.css": ("collaboration.css", "text/css"),
                          "/focus.js": ("focus.js", "text/javascript"), "/glass.css": ("glass.css", "text/css")}
                if path in assets:
                    name, mime = assets[path]
                    content = (Path(__file__).parent / "web" / name).read_bytes()
                    if name == 'index.html':
                        mode = b'preview' if preview else b'owner'
                        content = content.replace(b'<body>', b'<body data-workspace-mode="' + mode + b'">', 1)
                    return self.reply(200, content, mime)
                if path in ("/health", "/healthz"):
                    return self.reply(200, {"status": "ok", "service": "open-service-agents", "version": __version__,
                                           "workspace_mode": 'preview' if preview else 'owner'})
                if path.startswith('/creator-api/'):
                    project_id = self.creator_project()
                    if path == '/creator-api/workspace':
                        return self.reply(200, collaboration.snapshot(store, project_id))
                    if path in ('/creator-api/download', '/creator-api/preview'):
                        data = collaboration.snapshot(store, project_id)
                        if not data['draft'] or data['draft']['state'] != 'ready':
                            raise ValueError('Wait for a completed draft.')
                        job = store.job(data['draft']['id'])
                        if path.endswith('/preview'):
                            import io,zipfile
                            with zipfile.ZipFile(io.BytesIO(store.product_bundle(job['id']))) as archive:
                                return self.reply(200, {'html':archive.read('product.html').decode('utf-8')})
                        return self.reply(200, store.product_bundle(job['id']), 'application/zip')
                    return self.reply(404, {'error':'Unknown creator resource'})
                if path.startswith("/download/"):
                    return self.reply(200, payments.download(store, path[10:]), "application/zip")
                if path.startswith('/p/'):
                    parts = path.strip('/').split('/')
                    if len(parts) > 3 or (len(parts) == 3 and parts[2] != 'thanks'):
                        return self.reply(404, {'error':'Page not found'})
                    return self.reply(200, storefront.render(store, parts[1], parts[2] if len(parts) == 3 else 'offer'), 'text/html; charset=utf-8')
                self.authorized()
                if path.startswith('/v1/video-sheet/'):
                    parts=path.split('/')
                    if len(parts)!=5:
                        raise ValueError('Invalid sheet request.')
                    return self.reply(200,media.sheet(store,parts[3],int(parts[4])),'image/jpeg')
                if path.startswith('/v1/pdf/'):
                    return self.reply(200, store.product_pdf(path[len('/v1/pdf/'):]), 'application/pdf')
                if path.startswith('/v1/export/'):
                    return self.reply(200, store.product_bundle(path[11:]), 'application/zip')
                if path.startswith('/v1/funnel-export/'):
                    return self.reply(200, storefront.funnel_bundle(store, path[18:]), 'application/zip')
                if path == "/v1/jobs":
                    return self.reply(200, store.jobs())
                if path.startswith("/v1/jobs/"):
                    return self.reply(200, store.job(path[9:]))
                if path == "/v1/ledger":
                    return self.reply(200, payments.ledger(store))
                return self.reply(200, studio.get(store, path))
            except PermissionError:
                self.reply(401, {"error": "Unauthorized"})
            except (ValueError, KeyError):
                self.reply(400, {"error": "Invalid request or unavailable resource"})
            except Exception:
                self.reply(500, {"error": "Internal error"})

        def do_POST(self):
            try:
                path = urlsplit(self.path).path
                if path.startswith('/creator-api/'):
                    project_id = self.creator_project()
                    data = json.loads(self.read_body())
                    if not isinstance(data, dict):
                        raise ValueError('Supply a request object.')
                    actions = {'brief':collaboration.save_brief, 'material':collaboration.add_material,
                               'edit':collaboration.edit_section, 'approve':collaboration.approve,
                               'message':collaboration.send_message, 'meeting':collaboration.request_meeting}
                    action = actions.get(path[len('/creator-api/'):])
                    if not action:
                        return self.reply(404, {'error':'Unknown creator action'})
                    return self.reply(200, action(store, project_id, data))
                if path == '/shop/checkout':
                    return self.reply(404, {'error':'Page not found'})
                if path == "/webhooks/whop":
                    raw = self.read_body()
                    mode = os.environ.get("OSA_PAYMENT_MODE", "live")
                    if mode != "live":
                        raise ValueError("HTTP webhooks require live mode.")
                    result = payments.webhook(store, raw, self.headers.get("webhook-signature"),
                        self.headers.get("webhook-id"), mode, timestamp=self.headers.get("webhook-timestamp"))
                    return self.reply(200, result)
                self.authorized()
                data = json.loads(self.read_body())
                if not isinstance(data, dict):
                    raise ValueError("Supply a JSON object.")
                if path == "/v1/jobs":
                    provider = data.get("provider", "ollama")
                    if provider not in ("ollama", "cloudflare", "gemini", "demo"):
                        raise ValueError("Unknown provider.")
                    if provider in ('cloudflare','gemini'):
                        from .providers import provider as get_provider
                        get_provider(provider)
                    key = self.headers.get("Idempotency-Key")
                    return self.reply(202, {"id": store.enqueue(models.brief(data["brief"]), provider, key)})
                if path == "/v1/products":
                    pid = payments.approve_product(store, data["job_id"], data["id"], data["amount"], data.get("currency", "USD"), data.get("partner_bps"))
                    return self.reply(201, {"id": pid})
                if path == "/v1/checkout":
                    return self.reply(201, payments.checkout(store, data["product_id"], data["email"]))
                return self.reply(200, studio.post(store, path, data))
            except PermissionError:
                self.reply(401, {"error": "Unauthorized or invalid signature"})
            except ValueError as exc:
                self.reply(400, {"error": str(exc)[:240]})
            except (KeyError, TypeError):
                self.reply(400, {"error": "Invalid request or missing field"})
            except Exception:
                self.reply(500, {"error": "Internal error; check configuration"})

    return ThreadingHTTPServer((host, port), Handler)
