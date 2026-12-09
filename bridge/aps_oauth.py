
"""Native APS PKCE. Tokens never leave memory; the callback binds only to localhost."""
import base64, hashlib, json, secrets, threading, time, webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.error import URLError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import Request
from aps_transport import opener

BASE = 'https://developer.api.autodesk.com/authentication/v2'
CALLBACK = 'http://localhost:8765/oauth/callback'

class NativeToken:
    def __init__(self, client_id):
        self.client_id = client_id
        self.lock = threading.Lock()
        self.record = {}
        self.expires = 0
        verifier, state = secrets.token_urlsafe(64), secrets.token_urlsafe(32)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b'=').decode()
        uri = BASE + '/authorize?' + urlencode(dict(client_id=client_id, redirect_uri=CALLBACK,
            response_type='code', state=state, scope='data:read', code_challenge=challenge,
            code_challenge_method='S256'))
        result = {}
        class Callback(BaseHTTPRequestHandler):
            def log_message(self, *_): pass
            def do_GET(self):
                url = urlsplit(self.path)
                try:
                    args = parse_qs(url.query, max_num_fields=12, strict_parsing=True)
                except ValueError:
                    self.send_error(400, 'Invalid OAuth callback')
                    return
                if (self.headers.get('Host') != 'localhost:8765' or url.path != '/oauth/callback'
                        or len(args.get('state', [])) != 1
                        or not secrets.compare_digest(args['state'][0], state)
                        or len(args.get('code', [])) != 1 or not args['code'][0]):
                    self.send_error(400,'Invalid OAuth callback')
                    return
                result.update(code=args.get('code',[''])[0])
                body = b'Autodesk sign-in received. You can return to Nordic Retrofit Studio.'
                self.send_response(200)
                self.send_header('Content-Type','text/plain; charset=utf-8')
                self.send_header('Cache-Control','no-store')
                self.send_header('Referrer-Policy','no-referrer')
                self.send_header('Content-Length',str(len(body)))
                self.end_headers()
                self.wfile.write(body)
        with HTTPServer(('127.0.0.1',8765),Callback) as server:
            server.timeout=2
            if not webbrowser.open(uri):
                raise SystemExit('Could not open Autodesk sign-in in a browser.')
            until = time.monotonic()+300
            while not result and time.monotonic()<until:
                server.handle_request()
        if not result.get('code'):
            raise SystemExit('Autodesk sign-in not granted. No token saved.')
        self._issue(grant_type='authorization_code',code=result['code'],redirect_uri=CALLBACK,code_verifier=verifier)
    def _issue(self, **values):
        req = Request(BASE+'/token', data=urlencode(dict(client_id=self.client_id, **values)).encode(),
                      headers={'Content-Type':'application/x-www-form-urlencoded'},method='POST')
        try:
            with opener.open(req,timeout=18) as response:
                raw=response.read(65537)
            if len(raw)>65536:raise ValueError()
            updated=json.loads(raw)
            if not updated.get('access_token'):
                raise ValueError('Missing access token')
        except (URLError,ValueError):
            raise ValueError('Autodesk sign-in or renewal failed.') from None
        self.record=updated
        self.expires=time.monotonic()+int(updated.get('expires_in',3600))
    def access(self):
        with self.lock:
            if self.expires-time.monotonic()<90:
                refresh=self.record.get('refresh_token')
                if refresh:
                    self._issue(grant_type='refresh_token',refresh_token=refresh)
                elif time.monotonic()>=self.expires:
                    raise ValueError('Autodesk sign-in expired. Restart the bridge.')
            return self.record['access_token']
