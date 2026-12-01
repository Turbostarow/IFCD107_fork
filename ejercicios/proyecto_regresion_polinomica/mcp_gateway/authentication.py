"""Autenticación HTTP del cliente MCP, independiente del Bearer de Flask."""
import asyncio
import os
import secrets
from urllib.parse import urlsplit

import jwt
from mcp.server.auth.provider import AccessToken
from mcp.server.auth.settings import AuthSettings
from pydantic import AnyHttpUrl
from starlette.responses import JSONResponse


def required(name):
    value = os.getenv(name, '').strip()
    if not value:
        raise ValueError(f'Configura {name} para autenticar clientes MCP.')
    return value


def https_url(name):
    value = required(name)
    parsed = urlsplit(value)
    if (parsed.scheme != 'https' or not parsed.hostname or parsed.username
            or parsed.password or parsed.query or parsed.fragment):
        raise ValueError(f'{name} debe ser una URL HTTPS sin credenciales, query ni fragmento.')
    return value


class BearerMiddleware:
    """Clave compartida local. No anuncia OAuth ni permite acceso anónimo."""
    def __init__(self, app, token):
        if len(token) < 32 or token.strip() != token:
            raise ValueError('MCP_CLIENT_TOKEN debe tener al menos 32 caracteres y no tener espacios exteriores.')
        self.app, self.token = app, token.encode('utf-8')

    async def __call__(self, scope, receive, send):
        if scope['type'] == 'http':
            headers = dict(scope.get('headers', []))
            scheme, _, supplied = headers.get(b'authorization', b'').partition(b' ')
            if scheme.lower() != b'bearer' or not secrets.compare_digest(supplied, self.token):
                response = JSONResponse({'error': 'invalid_token'}, status_code=401,
                                        headers={'WWW-Authenticate': 'Bearer realm="regression-mcp"'})
                await response(scope, receive, send)
                return
        await self.app(scope, receive, send)


class OAuthJWTVerifier:
    """Resource server OAuth: JWT RS256, issuer y audiencia exactos; JWKS de configuración."""
    def __init__(self, issuer, audience, jwks_url):
        self.issuer, self.audience = issuer, audience
        self.jwks = jwt.PyJWKClient(jwks_url, timeout=5, cache_jwk_set=True, lifespan=300)

    def verify_sync(self, token):
        try:
            # El JWKS se toma exclusivamente de la configuración, nunca de jku/x5u del token.
            if jwt.get_unverified_header(token).get('alg') != 'RS256':
                return None
            key = self.jwks.get_signing_key_from_jwt(token).key
            claims = jwt.decode(token, key, algorithms=['RS256'], issuer=self.issuer,
                                audience=self.audience,
                                options={'require': ['exp', 'iss', 'aud', 'sub', 'iat']})
            scopes = claims.get('scope', '')
            if not isinstance(scopes, str) or not isinstance(claims['sub'], str) or not claims['sub']:
                return None
            identity = claims.get('client_id') or claims.get('azp') or claims['sub']
            if not isinstance(identity, str):
                return None
            return AccessToken(token=token, client_id=identity, scopes=scopes.split(),
                               expires_at=int(claims['exp']), resource=self.audience)
        except (jwt.PyJWTError, ValueError, TypeError, KeyError):
            # Un token mal formado o un JWKS no disponible nunca habilitan acceso.
            return None

    async def verify_token(self, token):
        return await asyncio.to_thread(self.verify_sync, token)


def oauth_settings():
    resource = https_url('MCP_PUBLIC_URL')
    if urlsplit(resource).path != '/mcp':
        raise ValueError('MCP_PUBLIC_URL debe terminar exactamente en /mcp.')
    issuer = https_url('MCP_OAUTH_ISSUER')
    verifier = OAuthJWTVerifier(issuer, resource, https_url('MCP_OAUTH_JWKS_URL'))
    scopes = os.getenv('MCP_OAUTH_SCOPES', 'mcp:access').split()
    if not scopes:
        raise ValueError('MCP_OAUTH_SCOPES debe contener al menos un permiso.')
    settings = AuthSettings(issuer_url=AnyHttpUrl(issuer), resource_server_url=AnyHttpUrl(resource),
                            required_scopes=scopes)
    return settings, verifier
