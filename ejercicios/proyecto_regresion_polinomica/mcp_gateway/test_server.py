"""Contrato del puente y prueba MCP sobre stdio; HTTP backend simulado."""
import asyncio
import os
import sys
import unittest
import time
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import patch

import httpx
import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
import server
from authentication import OAuthJWTVerifier


class GatewayTests(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        cls.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        cls.oauth_env = {'MCP_AUTH_MODE': 'oauth', 'MCP_PUBLIC_URL': 'https://mcp.example.com/mcp',
                         'MCP_OAUTH_ISSUER': 'https://login.example.com/',
                         'MCP_OAUTH_JWKS_URL': 'https://login.example.com/keys',
                         'MCP_OAUTH_SCOPES': 'mcp:access'}

    def make_token(self, **overrides):
        claims = {'iss': 'https://login.example.com/', 'aud': 'https://mcp.example.com/mcp',
                  'sub': 'profesor', 'iat': int(time.time()) - 10,
                  'exp': int(time.time()) + 600, 'scope': 'mcp:access', 'client_id': 'chatgpt-test'}
        claims.update(overrides)
        return jwt.encode(claims, self.key, algorithm='RS256', headers={'kid':'test'})

    async def http_list(self, app, bearer=None):
        headers = {'Accept':'application/json, text/event-stream'}
        if bearer:
            headers['Authorization'] = f'Bearer {bearer}'
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                     base_url='https://mcp.example.com') as client:
            return await client.post('/mcp', headers=headers,
                json={'jsonrpc':'2.0', 'id':1, 'method':'tools/list', 'params':{}})

    async def test_http_bearer_required_and_tools(self):
        with patch.dict(os.environ, {'MCP_AUTH_MODE':'bearer', 'MCP_CLIENT_TOKEN':'x'*48,
                                     'MCP_PUBLIC_URL':'https://mcp.example.com/mcp'}):
            app = server.build_http_app()
        async with app.router.lifespan_context(app):
            for token in (None, 'incorrecto'):
                response = await self.http_list(app, token)
                self.assertEqual(response.status_code, 401)
                self.assertIn('Bearer', response.headers['www-authenticate'])
            response = await self.http_list(app, 'x'*48)
            self.assertEqual(response.status_code, 200, response.text)
            tools = response.json()['result']['tools']
            self.assertEqual(len(tools), 4)
            annotations = {t['name']:t['annotations'] for t in tools}
            self.assertTrue(annotations['consultar_api']['readOnlyHint'])
            self.assertFalse(annotations['ejecutar_json']['readOnlyHint'])

    async def test_http_fails_closed(self):
        for env in ({'MCP_AUTH_MODE':'bearer', 'MCP_CLIENT_TOKEN':''},
                    {'MCP_AUTH_MODE':'bearer', 'MCP_CLIENT_TOKEN':'short'},
                    {'MCP_AUTH_MODE':'none'},
                    {**self.oauth_env, 'MCP_OAUTH_JWKS_URL':'http://insecure/keys'},
                    {**self.oauth_env, 'MCP_PUBLIC_URL':'https://mcp.example.com/other'},
                    {**self.oauth_env, 'MCP_OAUTH_SCOPES':''}):
            with patch.dict(os.environ, env), self.assertRaises(ValueError):
                server.build_http_app()

    async def test_client_token_never_forwarded_to_flask(self):
        incoming, outgoing = 'client-mcp-' + 'x'*48, 'backend-api-token'
        requests = []
        def backend(request):
            requests.append(request)
            return httpx.Response(200, json={'ok':True})
        real_client = httpx.AsyncClient
        def client(**kwargs):
            return real_client(transport=httpx.MockTransport(backend), **kwargs)
        with patch.dict(os.environ, {'MCP_AUTH_MODE':'bearer', 'MCP_CLIENT_TOKEN':incoming,
                                     'MCP_PUBLIC_URL':'https://mcp.example.com/mcp',
                                     'REGRESSION_API_TOKEN':outgoing}):
            app = server.build_http_app()
            async with app.router.lifespan_context(app):
                async with real_client(transport=httpx.ASGITransport(app=app),
                                       base_url='https://mcp.example.com') as caller:
                    with patch.object(server.httpx, 'AsyncClient', side_effect=client):
                        response = await caller.post('/mcp',
                            headers={'Authorization': f'Bearer {incoming}',
                                     'Accept':'application/json, text/event-stream'},
                            json={'jsonrpc':'2.0', 'id':1, 'method':'tools/call', 'params':{
                                'name':'ejecutar_json', 'arguments':{
                                    'path':'/api/v1/regresion/polinomica', 'payload':{'degree':2}}}})
                self.assertEqual(response.status_code, 200, response.text)
                self.assertFalse(response.json()['result'].get('isError', False))
                self.assertEqual(requests[0].headers['authorization'], f'Bearer {outgoing}')
                self.assertNotIn(incoming, str(requests[0].headers))

    async def test_oauth_discovery_and_challenge(self):
        with patch.dict(os.environ, self.oauth_env):
            app = server.build_http_app()
        async with app.router.lifespan_context(app):
            response = await self.http_list(app)
            self.assertEqual(response.status_code, 401)
            self.assertIn('https://mcp.example.com/.well-known/oauth-protected-resource/mcp',
                          response.headers['www-authenticate'])
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                         base_url='https://mcp.example.com') as client:
                metadata = await client.get('/.well-known/oauth-protected-resource/mcp')
                self.assertEqual(metadata.status_code, 200)
                self.assertEqual(metadata.json()['resource'], self.oauth_env['MCP_PUBLIC_URL'])
                self.assertEqual(metadata.json()['authorization_servers'], ['https://login.example.com/'])

    async def test_oauth_signature_claims_and_scope(self):
        with patch.dict(os.environ, self.oauth_env):
            app = server.build_http_app()
        signing_key = SimpleNamespace(key=self.key.public_key())
        with patch('jwt.PyJWKClient.get_signing_key_from_jwt', return_value=signing_key):
            async with app.router.lifespan_context(app):
                response = await self.http_list(app, self.make_token())
                self.assertEqual(response.status_code, 200, response.text)
                response = await self.http_list(app, self.make_token(scope='other:scope'))
                self.assertEqual(response.status_code, 403)
                for invalid in [self.make_token(aud='wrong'), self.make_token(iss='https://wrong/'),
                                self.make_token(exp=int(time.time())-60), self.make_token(sub=''),
                                jwt.encode({'sub':'profesor'}, 's'*48, algorithm='HS256'), 'bad.jwt',
                                jwt.encode({'sub':'profesor'}, rsa.generate_private_key(
                                    public_exponent=65537, key_size=2048), algorithm='RS256')]:
                    response = await self.http_list(app, invalid)
                    self.assertEqual(response.status_code, 401)
                verifier = OAuthJWTVerifier('https://login.example.com/', 'https://mcp.example.com/mcp',
                                            'https://login.example.com/keys')
                claims = jwt.decode(self.make_token(), self.key.public_key(), algorithms=['RS256'],
                                    audience='https://mcp.example.com/mcp')
                for field in ('exp','iss','aud','sub','iat'):
                    missing = {k:v for k,v in claims.items() if k != field}
                    self.assertIsNone(await verifier.verify_token(jwt.encode(missing, self.key, algorithm='RS256')))
                with patch('jwt.PyJWKClient.get_signing_key_from_jwt', side_effect=jwt.PyJWKClientError('offline')):
                    self.assertIsNone(await verifier.verify_token(self.make_token()))

    async def test_mcp_stdio(self):
        params = StdioServerParameters(command=sys.executable,
            args=[str(Path(server.__file__).resolve())], env={**os.environ, 'REGRESSION_API_TOKEN': ''})
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                names = {t.name for t in (await session.list_tools()).tools}
                self.assertEqual(names, {'catalogo_api', 'consultar_api', 'ejecutar_json', 'ejecutar_csv'})
                result = await session.call_tool('catalogo_api', {})
                self.assertFalse(result.isError)
                self.assertIn('/api/v1/regresion/polinomica', str(result))
                invalid = await session.call_tool('consultar_api', {'path': 'http://example.com'})
                self.assertTrue(invalid.isError)

    async def test_forwarding(self):
        requests = []
        def backend(request):
            requests.append(request)
            return httpx.Response(200, json={'ok': True})
        real_client = httpx.AsyncClient
        def client(**kwargs):
            return real_client(transport=httpx.MockTransport(backend), **kwargs)
        with patch.dict(os.environ, {'REGRESSION_API_TOKEN':'test-token',
                                     'REGRESSION_API_URL':'http://backend:5000'}), \
                patch.object(server.httpx, 'AsyncClient', side_effect=client):
            await server.consultar_api()
            self.assertNotIn('authorization', requests[-1].headers)
            result = await server.ejecutar_json('/api/v1/regresion/polinomica', {'degree':2})
            self.assertEqual(result['status_code'], 200)
            self.assertEqual(requests[-1].headers['authorization'], 'Bearer test-token')
            await server.ejecutar_csv('/api/v1/regresion/casuisticas/ridge/csv', 'x,y\n1,2', {'reference':'test'})
            self.assertIn(b'name="file"', requests[-1].content)
            self.assertIn(b'x,y\n1,2', requests[-1].content)
            self.assertIn(b'name="reference"', requests[-1].content)

    async def test_rejections(self):
        for path in ['https://example.com', '/api/v1/auth/token', '/api/v1/health?x=1',
                     '/api/v1/regresion/casuisticas/../../auth/csv']:
            with self.assertRaises(ValueError):
                server.validate_route('POST', path)
        with self.assertRaises(ValueError):
            await server.ejecutar_csv('/api/v1/regresion/polinomica/csv', 'a' * (1024*1024+1))
        with patch.dict(os.environ, {'REGRESSION_API_TOKEN':''}):
            with self.assertRaises(ValueError):
                await server.ejecutar_json('/api/v1/regresion/polinomica', {})

    async def test_api_errors_preserved(self):
        real_client = httpx.AsyncClient
        for status in (400, 401, 404, 500):
            def client(**kwargs):
                return real_client(transport=httpx.MockTransport(
                    lambda req: httpx.Response(status, json={'error':'backend'})), **kwargs)
            with patch.object(server.httpx, 'AsyncClient', side_effect=client):
                self.assertEqual((await server.consultar_api())['status_code'], status)


if __name__ == '__main__':
    unittest.main()
