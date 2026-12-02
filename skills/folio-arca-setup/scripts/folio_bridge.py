#!/usr/bin/env python3
"""Local stdio bridge. Tokens live only in this process, never in tool output."""
import json
import math
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

ORIGIN = 'https://folio.bubbletic.com'
CLIENT_ID = 'folio-arca-assistant'
SCOPES = 'arca_setup:read arca_setup:report'
PATHS = {'/assistant/metadata', '/assistant/device-authorizations', '/assistant/device-token', '/assistant/device-cancel', '/assistant/context', '/assistant/setup-reports', '/assistant/revoke'}
AUTH_PATHS = {'/assistant/context', '/assistant/setup-reports', '/assistant/revoke'}
OAUTH_ERRORS = {'authorization_pending', 'slow_down', 'access_denied', 'expired_token'}

class BridgeError(Exception):
    """Only fixed application codes, never upstream bodies or exceptions."""

class HTTPFailure(Exception):
    def __init__(self, status, code='unavailable', retry_after=0):
        super().__init__('request_failed')
        self.status = status
        self.code = code
        self.retry_after = retry_after

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

class HTTPTransport:
    def __init__(self, origin=ORIGIN, allow_loopback=False):
        parts = urllib.parse.urlsplit(origin)
        loopback = allow_loopback and parts.scheme == 'http' and parts.hostname == '127.0.0.1' and not parts.username and not parts.password and parts.path == '' and not parts.query and not parts.fragment
        if origin != ORIGIN and not loopback:
            raise BridgeError('invalid_origin')
        self.origin = origin
        # Explicit empty proxy configuration prevents accidental credential routing.
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())

    def __call__(self, method, path, body=None, token=None, key=None):
        if path not in PATHS or method not in {'GET', 'POST'}:
            raise BridgeError('invalid_request')
        if token and path not in AUTH_PATHS:
            raise BridgeError('invalid_request')
        headers = {'Accept': 'application/json', 'Cache-Control': 'no-store', 'User-Agent': 'Folio-ARCA-Assistant/0.2.0'}
        if token:
            headers['Authorization'] = 'Bearer ' + token
        if key:
            headers['Idempotency-Key'] = key
        data = None
        if body is not None:
            headers['Content-Type'] = 'application/json'
            data = json.dumps(body, separators=(',', ':')).encode('utf-8')
        request = urllib.request.Request(self.origin + '/api' + path, data=data, method=method, headers=headers)
        try:
            with self.opener.open(request, timeout=10) as response:
                if response.headers.get_content_type() != 'application/json':
                    raise HTTPFailure(response.status, 'invalid_response')
                value = self._read(response)
                if not isinstance(value, dict):
                    raise HTTPFailure(response.status, 'invalid_response')
                return value
        except urllib.error.HTTPError as error:
            code = 'unavailable'
            try:
                value = self._read(error)
                candidate = None
                if isinstance(value, dict):
                    candidate = value.get('error')
                if candidate in OAUTH_ERRORS:
                    code = candidate
            except (ValueError, HTTPFailure):
                pass
            delay = error.headers.get('Retry-After', '')
            retry_after = 0
            if delay.isascii() and delay.isdigit() and len(delay) <= 4:
                retry_after = min(900, int(delay))
            raise HTTPFailure(error.code, code, retry_after) from None
        except (urllib.error.URLError, OSError, TimeoutError, ValueError):
            raise HTTPFailure(0, 'network') from None

    @staticmethod
    def _read(response):
        raw = response.read(131073)
        if len(raw) > 131072:
            raise HTTPFailure(0, 'invalid_response')
        return json.loads(raw.decode('utf-8'))

def text(value, maximum=200):
    if not isinstance(value, str) or not value or len(value) > maximum or any(ord(c) < 32 for c in value):
        raise BridgeError('invalid_server_response')
    return value

def identifier(value):
    try:
        return str(uuid.UUID(value))
    except (ValueError, TypeError, AttributeError):
        raise BridgeError('invalid_server_response') from None

def integer(value, minimum, maximum):
    if type(value) is not int or not minimum <= value <= maximum:
        raise BridgeError('invalid_server_response')
    return value

class AssistantClient:
    def __init__(self, transport=None, clock=time.monotonic):
        self.http = transport or HTTPTransport()
        self.clock = clock
        self._device = None
        self._token = None
        self._expires = 0
        self._state = 'disconnected'
        self._intent = None
        self._receipt = None
        self._closing = False

    def connect(self):
        if self._closing:
            raise BridgeError('revocation_unconfirmed')
        if self._token and self.clock() < self._expires:
            return self.status()
        if self._device and self.clock() < self._device['deadline']:
            return self._link()
        try:
            metadata = self.http('GET', '/assistant/metadata')
            if metadata.get('enabled') is not True or metadata.get('protocol_version') != 1:
                raise BridgeError('feature_unavailable')
            value = self.http('POST', '/assistant/device-authorizations', body={'client_id': CLIENT_ID, 'scope': SCOPES})
        except HTTPFailure:
            raise BridgeError('feature_unavailable') from None
        code = text(value.get('device_code'), 4096)
        if len(code) < 20:
            raise BridgeError('invalid_server_response')
        user_code = text(value.get('user_code'), 20)
        if not re.fullmatch(r'[A-Z2-9]{5}-[A-Z2-9]{5}', user_code):
            raise BridgeError('invalid_server_response')
        if value.get('verification_uri') != ORIGIN + '/app/assistant/connect':
            raise BridgeError('invalid_server_response')
        lifetime = integer(value.get('expires_in'), 30, 900)
        interval = integer(value.get('interval', 5), 5, 60)
        now = self.clock()
        self._token = None
        if self._receipt is not None:
            self._receipt = None
            self._intent = None
        self._device = {'code': code, 'user_code': user_code, 'deadline': now+lifetime, 'next': now+interval, 'interval': interval}
        self._state = 'pending'
        return self._link()

    def _link(self):
        return {'state': 'pending', 'verification_uri': ORIGIN + '/app/assistant/connect', 'verification_uri_complete': ORIGIN + '/app/assistant/connect?user_code=' + self._device['user_code'], 'user_code': self._device['user_code'], 'expires_in': max(0, math.ceil(self._device['deadline']-self.clock())), 'instruction': 'Ingresá vos en Folio y verificá que el código coincida antes de autorizar. No compartas tu contraseña en el chat.'}

    def status(self):
        if self._closing:
            raise BridgeError('revocation_unconfirmed')
        if self._token:
            self._authenticated()
            context = self.context()
            return {'state': 'connected', 'organization': context['organization'], 'expires_in': max(0, math.ceil(self._expires-self.clock()))}
        if not self._device:
            return {'state': self._state}
        now = self.clock()
        if now >= self._device['deadline']:
            self._device = None
            self._state = 'expired'
            return {'state': 'expired'}
        if now < self._device['next']:
            return {'state': 'pending', 'retry_after': math.ceil(self._device['next']-now)}
        try:
            value = self.http('POST', '/assistant/device-token', body={'client_id': CLIENT_ID, 'grant_type': 'urn:ietf:params:oauth:grant-type:device_code', 'device_code': self._device['code']})
        except HTTPFailure as error:
            if error.code in {'access_denied', 'expired_token'}:
                self._device = None
                self._state = 'expired'
                if error.code == 'access_denied':
                    self._state = 'denied'
                return {'state': self._state}
            if error.code == 'slow_down' or error.status == 429:
                self._device['interval'] += 5
            delay = max(self._device['interval'], error.retry_after)
            self._device['next'] = self.clock()+delay
            if error.code in {'authorization_pending', 'slow_down'} or error.status == 429:
                return {'state': 'pending', 'retry_after': delay}
            raise BridgeError('authentication_unconfirmed') from None
        token = text(value.get('access_token'), 4096)
        scope = value.get('scope')
        if len(token) < 20 or not re.fullmatch(r'[A-Za-z0-9._~-]+', token) or value.get('token_type') != 'Bearer' or not isinstance(scope, str):
            raise BridgeError('invalid_server_response')
        if set(scope.split()) != set(SCOPES.split()):
            raise BridgeError('invalid_server_response')
        lifetime = integer(value.get('expires_in'), 1, 1800)
        self._token = token
        self._expires = self.clock()+lifetime
        self._device = None
        self._state = 'connected'
        return {'state': 'connected', 'expires_in': lifetime}

    def _authenticated(self):
        if self._closing:
            raise BridgeError('revocation_unconfirmed')
        if not self._token or self.clock() >= self._expires:
            self._token = None
            self._state = 'disconnected'
            if self._expires:
                self._state = 'expired'
            raise BridgeError('authentication_required')

    def _private(self, method, path, body=None, key=None):
        self._authenticated()
        try:
            return self.http(method, path, body=body, token=self._token, key=key)
        except HTTPFailure as error:
            if error.status in {401, 403}:
                self._token = None
                self._state = 'disconnected'
                raise BridgeError('authentication_required') from None
            raise

    def context(self):
        try:
            value = self._private('GET', '/assistant/context')
        except HTTPFailure:
            raise BridgeError('context_unavailable') from None
        try:
            user, company = value['user'], value['organization']
            if company['role'] != 'owner':
                raise BridgeError('owner_required')
            result = {'user': {'name': text(user['name'])}, 'organization': {'id': identifier(company['id']), 'name': text(company['name']), 'role': 'owner'}, 'issuer': None, 'points': []}
            issuer = value.get('issuer')
            if issuer is not None:
                cuit = text(issuer['cuit'], 11)
                if not re.fullmatch(r'\d{11}', cuit):
                    raise BridgeError('invalid_server_response')
                result['issuer'] = {'id': identifier(issuer['id']), 'cuit': cuit, 'name': text(issuer['name'])}
            points = value.get('points', [])
            if not isinstance(points, list) or len(points) > 200:
                raise BridgeError('invalid_server_response')
            result['points'] = [self._point(point) for point in points]
            if self._token in json.dumps(result):
                raise BridgeError('invalid_server_response')
            return result
        except (KeyError, TypeError):
            raise BridgeError('invalid_server_response') from None

    @staticmethod
    def _point(point):
        if point['environment'] not in {'production', 'homologation'} or type(point['archived']) is not bool:
            raise BridgeError('invalid_server_response')
        return {'number': integer(point['number'], 1, 99998), 'environment': point['environment'], 'archived': point['archived']}

    def notify(self, confirmed, point):
        self._authenticated()
        if type(confirmed) is not bool or type(point) is not int or not 1 <= point <= 99998:
            raise BridgeError('invalid_arguments')
        if not confirmed:
            return {'state': 'not_sent'}
        if self._receipt and self._intent and self._intent['point'] == point:
            return dict(self._receipt)
        context = self.context()
        if not context['issuer'] or not any(p['number'] == point and p['environment'] == 'production' and not p['archived'] for p in context['points']):
            raise BridgeError('point_not_declared')
        scope = (context['organization']['id'], context['issuer']['id'], point)
        if self._intent and tuple(self._intent['scope']) != scope:
            raise BridgeError('request_scope_changed')
        if not self._intent:
            self._intent = {'scope': scope, 'point': point, 'key': str(uuid.uuid4()), 'body': {'point_of_sale': point, 'environment': 'production', 'user_confirmed': True}}
        try:
            value = self._private('POST', '/assistant/setup-reports', body=self._intent['body'], key=self._intent['key'])
        except HTTPFailure:
            return {'state': 'unconfirmed', 'instruction': 'No confirmamos el aviso. Reintentá explícitamente con esta misma sesión; se conservarán los datos y la clave para evitar duplicados.'}
        try:
            receipt = {'id': identifier(value['id']), 'state': value['state']}
            if receipt['state'] != 'pending_verification':
                raise BridgeError('invalid_server_response')
        except (KeyError, TypeError, BridgeError):
            return {'state': 'unconfirmed', 'instruction': 'Revisá el aviso antes de repetirlo; no se confirmó una respuesta válida.'}
        self._receipt = receipt
        return dict(receipt)

    def disconnect(self):
        if not self._token and not self._device:
            self._state = 'disconnected'
            return {'state': 'disconnected'}
        self._closing = True
        try:
            if self._token:
                self.http('POST', '/assistant/revoke', body={}, token=self._token)
            if self._device:
                self.http('POST', '/assistant/device-cancel', body={'device_code': self._device['code']})
        except HTTPFailure as error:
            if error.status not in {401, 410}:
                raise BridgeError('revocation_unconfirmed') from None
        self._token = None
        self._device = None
        self._state = 'disconnected'
        self._closing = False
        return {'state': 'disconnected'}

EMPTY = {'type': 'object', 'properties': {}, 'additionalProperties': False}
TOOLS = [
    {'name': 'folio_connect', 'description': 'Inicia la autorización de Folio. Devuelve un enlace y código público; nunca contraseñas o tokens.', 'inputSchema': EMPTY},
    {'name': 'folio_connection_status', 'description': 'Consulta una vez el estado. Respetá retry_after y pedí al usuario completar el login en su navegador.', 'inputSchema': EMPTY},
    {'name': 'folio_setup_context', 'description': 'Consulta solo la empresa autorizada. Requiere una autorización activa.', 'inputSchema': EMPTY, 'annotations': {'readOnlyHint': True}},
    {'name': 'folio_notify_setup_complete', 'description': 'Registra un aviso pendiente de verificación. Usar solo después de preguntar al usuario si terminó y si quiere avisar a Folio. No verifica ARCA ni emite facturas.', 'inputSchema': {'type': 'object', 'properties': {'user_confirmed': {'type': 'boolean'}, 'point_of_sale': {'type': 'integer', 'minimum': 1, 'maximum': 99998}}, 'required': ['user_confirmed', 'point_of_sale'], 'additionalProperties': False}, 'annotations': {'readOnlyHint': False, 'idempotentHint': True, 'destructiveHint': False}},
    {'name': 'folio_disconnect', 'description': 'Revoca solo la conexión de este asistente; no revoca delegaciones en ARCA ni cierra otros accesos de Folio.', 'inputSchema': EMPTY},
]

def call_tool(client, name, arguments):
    if not isinstance(arguments, dict):
        raise BridgeError('invalid_arguments')
    if name == 'folio_notify_setup_complete':
        if set(arguments) != {'user_confirmed', 'point_of_sale'}:
            raise BridgeError('invalid_arguments')
        return client.notify(arguments['user_confirmed'], arguments['point_of_sale'])
    if arguments:
        raise BridgeError('invalid_arguments')
    functions = {'folio_connect': client.connect, 'folio_connection_status': client.status, 'folio_setup_context': client.context, 'folio_disconnect': client.disconnect}
    if name not in functions:
        raise BridgeError('unknown_tool')
    return functions[name]()

class Dispatcher:
    def __init__(self, client):
        self.client = client
        self.initialized = False
        self.ready = False

    def handle(self, request):
        if not isinstance(request, dict) or request.get('jsonrpc') != '2.0' or not isinstance(request.get('method'), str):
            raise ValueError()
        method = request['method']
        params = request.get('params', {})
        if not isinstance(params, dict):
            raise ValueError()
        if 'id' not in request:
            if method == 'notifications/initialized' and self.initialized:
                self.ready = True
            return None
        if method == 'initialize':
            if self.initialized:
                raise BridgeError('already_initialized')
            self.initialized = True
            return {'protocolVersion': '2025-11-25', 'capabilities': {'tools': {}}, 'serverInfo': {'name': 'folio-arca-assistant', 'version': '0.2.0'}}
        if method == 'ping':
            return {}
        if not self.ready:
            raise BridgeError('not_initialized')
        if method == 'tools/list':
            return {'tools': TOOLS}
        if method != 'tools/call':
            raise BridgeError('unknown_method')
        try:
            name = params.get('name')
            if not isinstance(name, str):
                raise BridgeError('invalid_arguments')
            value = call_tool(self.client, name, params.get('arguments', {}))
            return {'content': [{'type': 'text', 'text': json.dumps(value, ensure_ascii=False)}], 'structuredContent': value, 'isError': False}
        except BridgeError as error:
            if str(error) in {'unknown_tool', 'invalid_arguments'}:
                raise
            return {'content': [{'type': 'text', 'text': str(error)}], 'isError': True}


def message_response(line, dispatcher):
    request_id = None
    try:
        request = json.loads(line)
        if isinstance(request, dict) and 'id' in request:
            candidate = request['id']
            if type(candidate) not in {int, str}:
                raise ValueError()
            if isinstance(candidate, str) and (len(candidate) > 128 or any(ord(c) < 32 for c in candidate)):
                raise ValueError()
            request_id = candidate
        result = dispatcher.handle(request)
        if result is None:
            return None
        return {'jsonrpc': '2.0', 'id': request_id, 'result': result}
    except (ValueError, TypeError):
        return {'jsonrpc': '2.0', 'id': request_id, 'error': {'code': -32700, 'message': 'invalid_message'}}
    except BridgeError as error:
        return {'jsonrpc': '2.0', 'id': request_id, 'error': {'code': -32602, 'message': str(error)}}
    except Exception:
        return {'jsonrpc': '2.0', 'id': request_id, 'error': {'code': -32603, 'message': 'internal_error'}}


def serve(source, output, client=None):
    client = client or AssistantClient()
    dispatcher = Dispatcher(client)
    try:
        while True:
            line = source.readline(1048577)
            if not line:
                return
            if len(line.encode('utf-8')) > 1048576:
                output.write(json.dumps({'jsonrpc': '2.0', 'id': None, 'error': {'code': -32700, 'message': 'message_too_large'}})+'\n')
                output.flush()
                return
            response = message_response(line, dispatcher)
            if response is not None:
                output.write(json.dumps(response, ensure_ascii=False)+'\n')
                output.flush()
    finally:
        try:
            client.disconnect()
        except BridgeError:
            pass

if __name__ == '__main__':
    if len(sys.argv) != 1:
        sys.stderr.write('Run without arguments as an MCP stdio subprocess.\n')
        sys.exit(2)
    try:
        serve(sys.stdin, sys.stdout)
    except KeyboardInterrupt:
        pass
