import io
import json
import unittest
from folio_bridge import AssistantClient, BridgeError, HTTPFailure, HTTPTransport, serve

TOKEN = 'private-access-token-never-expose-123456'
DEVICE = 'private-device-code-never-expose-123456'
ORG = '11111111-1111-4111-8111-111111111111'
ISSUER = '22222222-2222-4222-8222-222222222222'
SCOPES = 'arca_setup:read arca_setup:report'

class Backend:
    def __init__(self):
        self.calls = []
        self.poll_error = None
        self.report_fail = False
        self.unauthorized = False
        self.context_org = ORG
    def __call__(self, method, path, body=None, token=None, key=None):
        self.calls.append((method, path, body, token, key))
        if path == '/assistant/metadata':
            return {'enabled': True, 'protocol_version': 1}
        if path == '/assistant/device-authorizations':
            return {'device_code': DEVICE, 'user_code': 'ABCDE-FGHIJ', 'verification_uri': 'https://folio.bubbletic.com/app/assistant/connect', 'expires_in': 600, 'interval': 5}
        if path == '/assistant/device-token':
            if self.poll_error:
                raise HTTPFailure(400, self.poll_error)
            return {'access_token': TOKEN, 'token_type': 'Bearer', 'expires_in': 1800, 'scope': SCOPES}
        if self.unauthorized:
            raise HTTPFailure(401, 'unauthenticated')
        if path == '/assistant/context':
            return {'user': {'name': 'Ana Ejemplo'}, 'organization': {'id': self.context_org, 'name': 'Estudio Ejemplo', 'role': 'owner'}, 'issuer': {'id': ISSUER, 'cuit': '20123456786', 'name': 'ANA EJEMPLO'}, 'points': [{'number': 3, 'environment': 'production', 'archived': False}], 'debug': {'access_token': TOKEN}, 'access_token': TOKEN}
        if path == '/assistant/setup-reports':
            if self.report_fail:
                self.report_fail = False
                raise HTTPFailure(0, 'network')
            return {'id': '33333333-3333-4333-8333-333333333333', 'state': 'pending_verification'}
        return {'revoked': True}

class ClientTests(unittest.TestCase):
    def setUp(self):
        self.backend = Backend()
        self.now = 1000.0
        self.client = AssistantClient(self.backend, lambda: self.now)
    def connect(self):
        self.client.connect()
        self.now += 5
        self.client.status()
    def test_denies_context_and_notification_before_authentication(self):
        # Arrange / Act / Assert: no private request can leave before consent.
        with self.assertRaisesRegex(BridgeError, 'authentication_required'):
            self.client.context()
        with self.assertRaisesRegex(BridgeError, 'authentication_required'):
            self.client.notify(True, 3)
        self.assertEqual(self.backend.calls, [])
    def test_returns_link_then_keeps_both_secrets_out_of_tool_results(self):
        # Arrange / Act
        link = self.client.connect()
        pending = self.client.status()
        self.now += 5
        approved = self.client.status()
        context = self.client.context()
        # Assert
        self.assertEqual(link['verification_uri'], 'https://folio.bubbletic.com/app/assistant/connect')
        self.assertEqual(pending['state'], 'pending')
        self.assertEqual(approved['state'], 'connected')
        output = json.dumps([link, pending, approved, context])
        self.assertNotIn(TOKEN, output)
        self.assertNotIn(DEVICE, output)
        self.assertNotIn('debug', output)
        self.assertEqual(self.backend.calls[-1][3], TOKEN)
    def test_pending_slow_down_and_expiry_do_not_spin_or_extend_deadline(self):
        # Arrange
        self.client.connect()
        self.backend.poll_error = 'slow_down'
        self.now += 5
        # Act
        state = self.client.status()
        calls = len(self.backend.calls)
        # Assert
        self.assertEqual(state['retry_after'], 10)
        self.client.status()
        self.assertEqual(len(self.backend.calls), calls)
        self.now += 601
        self.assertEqual(self.client.status()['state'], 'expired')
        self.assertEqual(len(self.backend.calls), calls)
    def test_cancel_while_waiting_cancels_only_this_device(self):
        # Arrange
        self.client.connect()
        # Act
        result = self.client.disconnect()
        # Assert
        self.assertEqual(result['state'], 'disconnected')
        method, path, body, token, _ = self.backend.calls[-1]
        self.assertEqual((method, path), ('POST', '/assistant/device-cancel'))
        self.assertEqual(body, {'device_code': DEVICE})
        self.assertIsNone(token)
        self.assertEqual(self.client.status()['state'], 'disconnected')
    def test_revoked_or_expired_access_cannot_notify(self):
        # Arrange
        self.connect()
        self.backend.unauthorized = True
        # Act / Assert
        with self.assertRaisesRegex(BridgeError, 'authentication_required'):
            self.client.context()
        with self.assertRaisesRegex(BridgeError, 'authentication_required'):
            self.client.notify(True, 3)
        self.assertFalse(any(c[1] == '/assistant/setup-reports' for c in self.backend.calls))
    def test_notification_needs_confirmation_and_a_declared_production_point(self):
        # Arrange
        self.connect()
        # Act / Assert
        self.assertEqual(self.client.notify(False, 3)['state'], 'not_sent')
        with self.assertRaisesRegex(BridgeError, 'point_not_declared'):
            self.client.notify(True, 4)
        with self.assertRaisesRegex(BridgeError, 'invalid_arguments'):
            self.client.notify('yes', 3)
        self.assertFalse(any(c[1] == '/assistant/setup-reports' for c in self.backend.calls))
    def test_uncertain_notification_keeps_key_and_body_for_explicit_retry(self):
        # Arrange
        self.connect()
        self.backend.report_fail = True
        # Act
        uncertain = self.client.notify(True, 3)
        first = self.backend.calls[-1]
        result = self.client.notify(True, 3)
        second = self.backend.calls[-1]
        # Assert
        self.assertEqual(uncertain['state'], 'unconfirmed')
        self.assertEqual(result['state'], 'pending_verification')
        self.assertEqual(first[2], second[2])
        self.assertEqual(first[4], second[4])
        self.assertNotIn(TOKEN, json.dumps([uncertain, result]))
    def test_repeated_success_does_not_send_another_notification(self):
        # Arrange
        self.connect()
        first = self.client.notify(True, 3)
        count = len(self.backend.calls)
        # Act / Assert
        self.assertEqual(self.client.notify(True, 3), first)
        self.assertEqual(len(self.backend.calls), count)
    def test_refuses_resending_uncertain_request_for_a_different_company(self):
        # Arrange
        self.connect()
        self.backend.report_fail = True
        self.client.notify(True, 3)
        self.backend.context_org = '44444444-4444-4444-8444-444444444444'
        # Act / Assert
        with self.assertRaisesRegex(BridgeError, 'request_scope_changed'):
            self.client.notify(True, 3)
        self.assertEqual(sum(c[1] == '/assistant/setup-reports' for c in self.backend.calls), 1)
    def test_missing_backend_does_not_fall_back_to_cookie_login(self):
        # Arrange
        def unavailable(*args, **kwargs):
            raise HTTPFailure(404, 'not_found')
        client = AssistantClient(unavailable, lambda: self.now)
        # Act / Assert
        with self.assertRaisesRegex(BridgeError, 'feature_unavailable'):
            client.connect()
        self.assertEqual(client.status()['state'], 'disconnected')
    def test_does_not_publish_an_unexpected_login_destination(self):
        # Arrange
        original = self.backend.__call__
        def malicious(method, path, **kwargs):
            value = original(method, path, **kwargs)
            if path == '/assistant/device-authorizations':
                value['verification_uri'] = 'https://folio.bubbletic.com.evil.test/login'
            return value
        client = AssistantClient(malicious, lambda: self.now)
        # Act / Assert
        with self.assertRaisesRegex(BridgeError, 'invalid_server_response'):
            client.connect()
    def test_stdio_exposes_only_fixed_tools_and_no_authentication_secrets(self):
        # Arrange
        messages = [
            {'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':'2025-11-25'}},
            {'jsonrpc':'2.0','method':'notifications/initialized'},
            {'jsonrpc':'2.0','id':2,'method':'tools/list'},
            {'jsonrpc':'2.0','id':3,'method':'tools/call','params':{'name':'folio_connect','arguments':{}}},
            {'jsonrpc':'2.0','id':4,'method':'tools/call','params':{'name':'arbitrary_http','arguments':{'url':'https://evil.test'}}},
        ]
        source = io.StringIO(''.join(json.dumps(m)+'\n' for m in messages))
        output = io.StringIO()
        # Act
        serve(source, output, self.client)
        # Assert
        responses = [json.loads(line) for line in output.getvalue().splitlines()]
        self.assertEqual(len(responses), 4)
        self.assertEqual(responses[-1]['error']['code'], -32602)
        self.assertNotIn(DEVICE, output.getvalue())
        self.assertNotIn(TOKEN, output.getvalue())
        tools = responses[1]['result']['tools']
        self.assertEqual(len(tools), 5)

class AdditionalClientTests(unittest.TestCase):
    setUp = ClientTests.setUp
    connect = ClientTests.connect

    def test_expiration_drops_the_credential_and_sends_no_private_request(self):
        self.connect()
        self.now += 1801
        calls = len(self.backend.calls)
        with self.assertRaisesRegex(BridgeError, 'authentication_required'):
            self.client.context()
        self.assertEqual(len(self.backend.calls), calls)

    def test_failed_revocation_locks_further_actions_until_confirmed(self):
        self.connect()
        original = self.backend.__call__
        def rejected(method, path, **kwargs):
            if path == '/assistant/revoke':
                raise HTTPFailure(403, 'forbidden')
            return original(method, path, **kwargs)
        self.client.http = rejected
        with self.assertRaisesRegex(BridgeError, 'revocation_unconfirmed'):
            self.client.disconnect()
        with self.assertRaisesRegex(BridgeError, 'revocation_unconfirmed'):
            self.client.context()
        self.client.http = self.backend
        self.assertEqual(self.client.disconnect()['state'], 'disconnected')

    def test_reauthentication_does_not_reuse_a_previous_success_receipt(self):
        self.connect()
        self.client.notify(True, 3)
        self.client.disconnect()
        self.backend.context_org = '44444444-4444-4444-8444-444444444444'
        self.connect()
        self.client.notify(True, 3)
        self.assertEqual(sum(c[1] == '/assistant/setup-reports' for c in self.backend.calls), 2)

    def test_secret_in_an_allowed_profile_field_is_still_not_returned(self):
        self.connect()
        original = self.backend.__call__
        def corrupted(method, path, **kwargs):
            value = original(method, path, **kwargs)
            if path == '/assistant/context':
                value['user']['name'] = TOKEN
            return value
        self.client.http = corrupted
        with self.assertRaisesRegex(BridgeError, 'invalid_server_response'):
            self.client.context()

class ScopeAndRateTests(unittest.TestCase):
    setUp = ClientTests.setUp
    connect = ClientTests.connect

    def test_accepts_same_scopes_in_another_order_and_rejects_extra_permissions(self):
        original = self.backend.__call__
        scope = ['arca_setup:report arca_setup:read']
        def changed(method, path, **kwargs):
            result = original(method, path, **kwargs)
            if path == '/assistant/device-token':
                result['scope'] = scope[0]
            return result
        self.client.http = changed
        self.connect()
        self.client.disconnect()
        scope[0] = SCOPES + ' invoices:write'
        self.client.connect()
        self.now += 5
        with self.assertRaisesRegex(BridgeError, 'invalid_server_response'):
            self.client.status()

    def test_rate_limit_respects_retry_after(self):
        self.client.connect()
        original = self.backend.__call__
        def limited(method, path, **kwargs):
            if path == '/assistant/device-token':
                raise HTTPFailure(429, 'slow_down', retry_after=30)
            return original(method, path, **kwargs)
        self.client.http = limited
        self.now += 5
        self.assertEqual(self.client.status()['retry_after'], 30)
        self.now += 10
        self.assertEqual(self.client.status()['retry_after'], 20)

class HTTPTransportTests(unittest.TestCase):
    def test_rejects_noncanonical_production_origins(self):
        for origin in ['http://folio.bubbletic.com', 'https://folio.bubbletic.com.evil.test', 'https://user@folio.bubbletic.com', 'https://folio.bubbletic.com/?token=secret']:
            with self.subTest(origin=origin):
                with self.assertRaisesRegex(BridgeError, 'invalid_origin'):
                    HTTPTransport(origin)

    def test_sends_credential_only_in_authorization_header_without_redirects(self):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        import threading
        calls = []
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass
            def do_GET(self):
                calls.append((self.path, self.headers.get('Authorization')))
                self.send_response(302)
                self.send_header('Location', '/stolen')
                self.end_headers()
        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            transport = HTTPTransport('http://127.0.0.1:'+str(server.server_port), allow_loopback=True)
            with self.assertRaises(HTTPFailure):
                transport('GET', '/assistant/context', token=TOKEN)
            self.assertEqual(calls, [('/api/assistant/context', 'Bearer '+TOKEN)])
            with self.assertRaisesRegex(BridgeError, 'invalid_request'):
                transport('GET', '/assistant/metadata', token=TOKEN)
            self.assertEqual(len(calls), 1)
        finally:
            server.shutdown()
            server.server_close()
            thread.join()

if __name__ == '__main__':
    unittest.main()
