"""Puente MCP local: catálogo extraído de Flask sin importar sus dependencias ML."""
import argparse
import ast
import os
import re
from pathlib import Path
from urllib.parse import urlsplit

import httpx
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations
from authentication import BearerMiddleware, oauth_settings, required

SOURCE = Path(__file__).with_name('api_routes.py')
if not SOURCE.exists():
    SOURCE = Path(__file__).resolve().parents[1] / 'app.py'


def load_routes():
    routes = []
    for node in ast.walk(ast.parse(SOURCE.read_text(encoding='utf-8-sig'))):
        if not isinstance(node, ast.FunctionDef):
            continue
        for deco in node.decorator_list:
            if (isinstance(deco, ast.Call) and isinstance(deco.func, ast.Attribute)
                    and isinstance(deco.func.value, ast.Name) and deco.func.value.id == 'app'
                    and deco.func.attr in ('get', 'post') and deco.args
                    and isinstance(deco.args[0], ast.Constant)):
                path = deco.args[0].value
                if path == '/api/v1/auth/token':
                    continue
                routes.append({'method': deco.func.attr.upper(), 'path': path,
                               'description': ast.get_docstring(node) or node.name})
    return routes


ROUTES = load_routes()
mcp = FastMCP('Regresion API', host=os.getenv('MCP_HOST', '127.0.0.1'),
              port=int(os.getenv('MCP_PORT', '8008')), stateless_http=True, json_response=True)


def validate_route(method, path):
    for route in ROUTES:
        pattern = re.sub(r'<\w+>', r'[a-zA-Z0-9_-]+', route['path'])
        if route['method'] == method and re.fullmatch(pattern, path):
            return
    raise ValueError('Ruta o método fuera del catálogo. Consulta catalogo_api.')


async def api_request(method, path, **kwargs):
    validate_route(method, path)
    headers = {}
    if method == 'POST':
        token = os.getenv('REGRESSION_API_TOKEN', '')
        if not token:
            raise ValueError('Configura REGRESSION_API_TOKEN en el servidor MCP.')
        headers['Authorization'] = f'Bearer {token}'
    try:
        async with httpx.AsyncClient(timeout=float(os.getenv('MCP_API_TIMEOUT', '300')),
                                     follow_redirects=False, trust_env=False) as client:
            response = await client.request(method, os.getenv('REGRESSION_API_URL',
                'http://127.0.0.1:5000').rstrip('/') + path, headers=headers, **kwargs)
    except httpx.RequestError:
        raise ValueError('API inaccesible o tiempo agotado. Comprueba el servicio; no reintentes entrenamientos sin revisar runs.') from None
    try:
        body = response.json()
    except ValueError:
        body = {'error': 'La API no devolvió JSON.'}
    return {'status_code': response.status_code, 'body': body}


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False))
def catalogo_api() -> list[dict]:
    """Lista rutas y documentación Flask. <algorithm> debe sustituirse por un identificador de modelo."""
    return ROUTES


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False))
async def consultar_api(path: str = '/api/v1/health') -> dict:
    """Consulta health o los parámetros de modelos mediante GET."""
    return await api_request('GET', path)


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False))
async def ejecutar_json(path: str, payload: dict) -> dict:
    """Ejecuta un entrenamiento JSON; crea artefactos y puede consumir CPU. Campos según catalogo_api."""
    allowed = ['/api/v1/regresion/polinomica', '/api/v1/regresion/polinomica/randomizedsearch',
               '/api/v1/random-forest/terrazas']
    if path not in allowed:
        raise ValueError('Esta ruta no admite JSON.')
    return await api_request('POST', path, json=payload)


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False))
async def ejecutar_csv(path: str, csv_text: str, fields: dict[str, str] | None = None) -> dict:
    """Envía CSV en texto como multipart file y opciones como reference, target o runid.

    Crea artefactos. Para predecir usa runid de un modelo existente: no carga joblib externos.
    Límite del puente: 1 MiB UTF-8. La API valida columnas, opciones y algoritmos.
    """
    if not (path.endswith('/csv') or path.endswith('/kfold') or path.endswith('/leave-one-out')
            or path.endswith('/randomizedsearch')):
        raise ValueError('Esta ruta no admite CSV.')
    data = csv_text.encode('utf-8')
    if len(data) > 1024 * 1024:
        raise ValueError('El CSV supera 1 MiB.')
    return await api_request('POST', path, data=fields or {},
                             files={'file': ('datos.csv', data, 'text/csv')})


def build_http_app():
    """HTTP siempre autenticado; stdio queda protegido por la cuenta local del sistema."""
    mode = os.getenv('MCP_AUTH_MODE', 'bearer')
    config = {}
    token = None
    if mode == 'oauth':
        config['auth'], config['token_verifier'] = oauth_settings()
    elif mode == 'bearer':
        token = required('MCP_CLIENT_TOKEN')
        if len(token) < 32:
            raise ValueError('MCP_CLIENT_TOKEN debe tener al menos 32 caracteres.')
    else:
        raise ValueError('MCP_AUTH_MODE debe ser bearer u oauth; HTTP anónimo no está permitido.')
    public = urlsplit(os.getenv('MCP_PUBLIC_URL', ''))
    hosts = ['localhost:*', '127.0.0.1:*', 'regression-mcp:8000']
    origins = ['http://localhost:*', 'http://127.0.0.1:*']
    if public.netloc:
        hosts.append(public.netloc)
        origins.append(f'{public.scheme}://{public.netloc}')
    http_mcp = FastMCP('Regresion API', stateless_http=True, json_response=True,
        instructions='Consulta catalogo_api antes de entrenar. Los entrenamientos escriben en runs/ '
                     'y consumen recursos. Comprueba status_code y body. No reintentes tras un timeout '
                     'sin revisar las ejecuciones. No solicites tokens ni contraseñas en el chat.',
        transport_security=TransportSecuritySettings(allowed_hosts=hosts, allowed_origins=origins), **config)
    for function in (catalogo_api, consultar_api, ejecutar_json, ejecutar_csv):
        readonly = function in (catalogo_api, consultar_api)
        http_mcp.add_tool(function, annotations=ToolAnnotations(readOnlyHint=readonly,
                         destructiveHint=False, idempotentHint=readonly, openWorldHint=False))
    app = http_mcp.streamable_http_app()
    if token:
        # Starlette conserva el lifespan del gestor de sesiones MCP.
        app.add_middleware(BearerMiddleware, token=token)
    return app


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--transport', choices=['stdio', 'streamable-http'], default='stdio')
    args = parser.parse_args()
    if args.transport == 'stdio':
        mcp.run(transport='stdio')
    else:
        import uvicorn
        uvicorn.run(build_http_app(), host=os.getenv('MCP_HOST', '127.0.0.1'),
                    port=int(os.getenv('MCP_PORT', '8008')))
