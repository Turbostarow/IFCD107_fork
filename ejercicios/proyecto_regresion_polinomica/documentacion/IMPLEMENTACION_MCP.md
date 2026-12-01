# Implementación del servidor MCP

## Arquitectura y alcance

![Esquema completo](arquitectura_aplicacion.png)

`mcp_gateway/server.py` adapta las rutas de `app.py` al protocolo MCP. No importa Flask ni entrena modelos: envía HTTP a la API existente, que conserva validación, autenticación, auditoría, almacenamiento y algoritmos. El catálogo se obtiene mediante AST de los decoradores Flask; no ejecuta el código de la aplicación. En Docker se copia `app.py` como `api_routes.py`: reconstruye la imagen si cambian las rutas.

Se utiliza el [SDK oficial Python v1.26.0](https://github.com/modelcontextprotocol/python-sdk/tree/v1.26.0), fijado en un entorno independiente para evitar conflictos con las dependencias antiguas de la API. Admite stdio y Streamable HTTP. No es un proxy de URL arbitrarias: solo admite métodos y rutas del catálogo.

HTTP exige autenticación del cliente: Bearer compartido para herramientas locales u OAuth para ChatGPT. El modo stdio se ejecuta con la identidad y los permisos de la cuenta local del sistema. El token del cliente MCP y el Bearer de la API Flask son credenciales independientes.

Herramientas disponibles:

| Herramienta | Entrada | Resultado |
|---|---|---|
| `catalogo_api` | Sin argumentos | Rutas y docstrings de Flask |
| `consultar_api` | `path` | Estado o parámetros por GET |
| `ejecutar_json` | `path`, `payload` | Polinómica, búsqueda aleatoria o Random Forest de terrazas |
| `ejecutar_csv` | `path`, `csv_text`, `fields` | Entrenamiento, EDA, casuísticas, Primitiva o predicción por `runid` |

Las respuestas HTTP se conservan como `{status_code, body}`, incluidos errores 400/401/404/500. Los errores de transporte o entradas fuera del catálogo son errores de herramienta MCP. El servidor no reintenta entrenamientos: un timeout no garantiza que la API haya cancelado la ejecución.

## Arranque con Docker Compose

Ejecuta desde la raíz de este proyecto. Conserva tu `.env`; añade las variables nuevas de `.env.example`. Configura primero las credenciales de la API y su secreto estable.

```powershell
docker compose up -d --build regression-api
$credenciales = @{ username = 'admin'; password = $env:API_ADMIN_PASSWORD } | ConvertTo-Json
$sesion = Invoke-RestMethod -Method Post -Uri 'http://localhost:5000/api/v1/auth/token' -ContentType 'application/json' -Body $credenciales
$env:REGRESSION_API_TOKEN = $sesion.access_token
$env:MCP_AUTH_MODE = 'bearer'
$env:MCP_CLIENT_TOKEN = python -c "import secrets; print(secrets.token_urlsafe(48))"
docker compose up -d --build regression-mcp
docker compose logs --tail 50 regression-mcp
```

Establece `API_ADMIN_PASSWORD` en la sesión PowerShell con el mismo valor de `.env` antes del login; Compose lee `.env`, PowerShell no lo importa. No compartas la contraseña ni el token. También puedes guardar `REGRESSION_API_TOKEN` en el `.env` excluido de Git. La variable de la sesión tiene prioridad para Compose. El token caduca según `API_TOKEN_TTL_SECONDS` (3600 s por defecto): repite login y recrea el MCP con `docker compose up -d --force-recreate regression-mcp`.

Conecta un cliente que admita **Streamable HTTP** a `http://localhost:8008/mcp`. En la red del mismo Compose, la URL es `http://regression-mcp:8000/mcp`. El puerto del host 8008 evita el 8000 utilizado por el laboratorio Triton. `MCP_PORT` cambia el puerto publicado; dentro de Docker sigue siendo 8000.

El endpoint HTTP rechaza clientes sin credencial válida. Conserva `MCP_CLIENT_TOKEN` de forma segura para configurar el cliente local; no lo pegues en el chat ni lo incluyas en capturas. También puedes almacenarlo en el `.env` excluido de Git. Regenerar esta variable cambia la clave, por lo que habrá que actualizar los clientes y recrear el servicio. La publicación Compose se limita a loopback; el acceso remoto requiere HTTPS o un túnel compatible. Todos los clientes autorizados siguen utilizando una misma identidad Flask; la autenticación MCP no separa sus artefactos ni crea usuarios en la base de datos.

## Ejecución local con stdio

No instales las dependencias MCP en la `.venv` de la API.

```powershell
python -m venv mcp_gateway/.venv
mcp_gateway/.venv/Scripts/python -m pip install -r mcp_gateway/requirements.txt
$env:REGRESSION_API_URL = 'http://127.0.0.1:5000'
# REGRESSION_API_TOKEN debe contener un Bearer vigente obtenido con el login anterior.
mcp_gateway/.venv/Scripts/python mcp_gateway/server.py
```

El proceso stdio espera mensajes MCP, por lo que no presenta un menú. Configura tu cliente con el ejecutable y el script mediante rutas absolutas y variables de entorno. Ejemplo genérico (sustituye el marcador del token mediante el mecanismo seguro de tu cliente):

```json
{
  "mcpServers": {
    "regresion": {
      "command": "D:/onedrive/Documentos/ChatGPT/ifcd107/ejercicios/proyecto_regresion_polinomica/mcp_gateway/.venv/Scripts/python.exe",
      "args": ["D:/onedrive/Documentos/ChatGPT/ifcd107/ejercicios/proyecto_regresion_polinomica/mcp_gateway/server.py"],
      "env": {
        "REGRESSION_API_URL": "http://127.0.0.1:5000",
        "REGRESSION_API_TOKEN": "<BEARER_VIGENTE>"
      }
    }
  }
}
```

Para HTTP local, configura primero `MCP_AUTH_MODE=bearer` y un `MCP_CLIENT_TOKEN` de al menos 32 caracteres en el entorno. Ejecuta `mcp_gateway/.venv/Scripts/python mcp_gateway/server.py --transport streamable-http`. Escucha en `127.0.0.1:8008` por defecto. No arranques simultáneamente este modo y el contenedor en el mismo puerto.

## Autenticación del cliente MCP

| Modalidad | Credencial del cliente | Configuración del servidor |
|---|---|---|
| HTTP local | Cabecera `Authorization: Bearer <clave_mcp>` | `MCP_AUTH_MODE=bearer` y `MCP_CLIENT_TOKEN` |
| ChatGPT mediante HTTP | Access token OAuth emitido tras login | `MCP_AUTH_MODE=oauth`, URL pública, issuer, JWKS y scopes |
| stdio local | Cuenta del sistema que inicia el proceso | No utiliza cabeceras HTTP ni OAuth |

En modo Bearer el servidor compara la clave en tiempo constante y protege todas las peticiones HTTP. Si falta la clave o tiene menos de 32 caracteres, el arranque falla. No hay un modo HTTP anónimo. Este modo es útil en clientes que permiten configurar cabeceras; no proporciona un flujo de login para ChatGPT.

Ejemplo de prueba local de autenticación con PowerShell:

```powershell
# Sin cabecera: debe devolver HTTP 401.
curl.exe -i http://localhost:8008/mcp
# Con credencial válida: entra en el protocolo MCP; GET puede responder 405.
curl.exe -i http://localhost:8008/mcp -H "Authorization: Bearer $env:MCP_CLIENT_TOKEN"
```

Un 405 autenticado en GET no indica que falle la clave: este servidor es stateless y sus llamadas JSON-RPC utilizan POST. Para comprobar una operación completa configura el Bearer en el cliente MCP y lista herramientas.

En modo OAuth, `authentication.py` verifica JWT firmados con RS256 mediante las claves públicas del proveedor configurado. Exige firma válida, `iss`, `aud`, `exp`, `iat` y `sub`; valida la audiencia contra `MCP_PUBLIC_URL`. El SDK comprueba los permisos exigidos y devuelve 403 cuando faltan. Los tokens inválidos reciben 401 con una cabecera que señala los metadatos de recurso protegido. Las claves JWKS se almacenan en caché durante 300 segundos, con timeout de descarga de 5 segundos. No se aceptan tokens opacos ni algoritmos distintos de RS256.

El proveedor de identidad emite los tokens y gestiona login, consentimiento, PKCE y renovación. El proyecto implementa el servidor de recursos y la validación; no incluye ni provisiona un proveedor OAuth. Los scopes configurados se exigen para todo el endpoint, no constituyen permisos independientes de lectura y escritura por herramienta. Nunca se reenvía el access token de ChatGPT a Flask: Flask recibe exclusivamente `REGRESSION_API_TOKEN`.

## Consumo desde ChatGPT

La conexión autenticada utiliza OAuth y un endpoint alcanzable por ChatGPT. Una URL `localhost` y el transporte stdio local no son una conexión HTTP remota. Puedes usar una URL pública HTTPS o la función Secure MCP Tunnel si está habilitada en tu cuenta. Este procedimiento describe HTTPS; consulta la [guía oficial de conexión](https://developers.openai.com/plugins/deploy/connect-chatgpt) para la alternativa de túnel.

### Preparar identidad y conectividad

1. Dispón de una URL propia, por ejemplo `https://mcp.ejemplo.org/mcp`, y un proxy HTTPS o servicio de publicación que llegue al MCP local. El proyecto incluye `mcp_gateway/nginx.example.conf` como plantilla para Nginx en el host; requiere dominio y certificado reales.
2. Configura un proveedor OAuth con autorización por código y PKCE S256, metadatos de descubrimiento y un cliente para ChatGPT. Puede utilizar un cliente predefinido, CIMD o registro dinámico, según el proveedor. Copia la callback exacta que muestre ChatGPT al registrar ese cliente.
3. Configura el proveedor para emitir access tokens JWT RS256 cuyo `aud` sea exactamente la URL pública `/mcp`, cuyo `iss` coincida con el issuer configurado y cuyo `scope` incluya `mcp:access`. Debe atender el parámetro OAuth `resource` para esa audiencia. Habilita refresh tokens si deseas mantener sesiones después de caducar el access token.
4. Añade estos valores reales a `.env`; los dominios de ejemplo no son servicios operativos:

```dotenv
MCP_AUTH_MODE=oauth
MCP_PUBLIC_URL=https://mcp.ejemplo.org/mcp
MCP_OAUTH_ISSUER=https://identidad.ejemplo.org/
MCP_OAUTH_JWKS_URL=https://identidad.ejemplo.org/.well-known/jwks.json
MCP_OAUTH_SCOPES=mcp:access
```

La URL JWKS depende del proveedor; utiliza la indicada por su descubrimiento. Conserva la barra final de `iss` si la incluyen los tokens. Los metadatos del proveedor deben anunciar sus endpoints y PKCE S256. El cliente OAuth y sus secretos, si los hay, se configuran entre ChatGPT y el proveedor; no se sustituyen por `MCP_CLIENT_TOKEN` ni por `API_ADMIN_PASSWORD`. Los requisitos están detallados en la [documentación oficial de autenticación](https://developers.openai.com/plugins/build/auth).

Recrea el servicio tras actualizar la configuración:

```powershell
docker compose up -d --build --force-recreate regression-mcp
curl.exe -i https://mcp.ejemplo.org/.well-known/oauth-protected-resource/mcp
curl.exe -i https://mcp.ejemplo.org/mcp
```

Se espera 200 y JSON de descubrimiento en la primera llamada; la segunda debe devolver 401 e indicar `resource_metadata`. El proxy debe publicar ambas rutas y conservar `Authorization` y los encabezados MCP. No publiques la API Flask ni la base de datos para hacer esta conexión. Si el proxy cambia Host, debe enviar el del dominio configurado en `MCP_PUBLIC_URL` para superar la comprobación del servidor.

### Registrar y utilizar el servidor

En ChatGPT web abre Plugins, pulsa el botón de añadir y elige Add custom MCP server. Introduce nombre y URL HTTPS `/mcp`, selecciona OAuth y completa los datos de cliente cuando se soliciten. Revisa las herramientas descubiertas e instala el plugin. La creación está sujeta a permisos de cuenta y de workspace. En interfaces anteriores puede aparecer en Configuración, Apps, Crear. La [ayuda oficial](https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt) describe ambos recorridos.

Completa el login en el proveedor. En un chat nuevo escribe `@` y selecciona el plugin instalado. Comprueba primero una consulta y después un entrenamiento pequeño:

- «Usa la herramienta `consultar_api` del plugin Regresión con path `/api/v1/health`. Muéstrame el estado HTTP y el resultado».
- «Usa `catalogo_api` para mostrar las rutas polinómicas disponibles».
- «Entrena con `ejecutar_json`, path `/api/v1/regresion/polinomica`, referencia `chatgpt_demo`, grado 2 y los puntos (0,1), (1,3), (2,9), (3,19), (4,33) y (5,51). Comprueba `status_code` y explica las rutas de los resultados».

Los entrenamientos están anotados como acciones que escriben; revisa sus argumentos y confirma si ChatGPT lo solicita. Las dos herramientas de consulta están anotadas como lectura. El esquema y los archivos de `runs/` no se adjuntan automáticamente al chat: este puente devuelve JSON y rutas del backend.

Si hay un 401 antes de listar herramientas, revisa OAuth y la audiencia del token MCP. Si la herramienta se ejecuta y devuelve `status_code: 401`, renueva el Bearer de Flask. Un 403 MCP corresponde a permisos OAuth insuficientes. Si el proveedor no emite JWT RS256 con audiencia de recurso, este verificador no es compatible y habrá que adaptar el proveedor o implementar introspección, sin desactivar las comprobaciones.

La integración no queda instalada en una cuenta de ChatGPT por editar el repositorio. Requiere que el titular registre el endpoint y complete el login del proveedor. Los menús y requisitos de acceso indicados corresponden a la documentación oficial consultada el 1 de diciembre de 2026.

## Receta completa para conectar una cuenta de ChatGPT

Esta receta concreta utiliza Windows, Docker Desktop, Keycloak y un túnel HTTPS con Cloudflare. Puedes conservar otro proveedor o proxy si cumple las comprobaciones indicadas. Requiere un dominio que puedas administrar en Cloudflare y permisos para añadir un MCP en ChatGPT. No requiere abrir puertos del router. Los dominios `mcp.ejemplo.org` e `identidad.ejemplo.org` son marcadores que debes sustituir en todos los archivos.

Se utiliza Keycloak 26.8.2, versión de la guía oficial consultada, con la función experimental `resource-indicators`. El modo `start-dev` de esta receta sirve para el laboratorio docente; para operación permanente utiliza el despliegue de producción de Keycloak con base de datos y operación propias. Las plantillas no crean usuarios ni contienen contraseñas.

### Paso 1 preparar los datos y las herramientas

Completa esta tabla antes de ejecutar comandos:

| Dato | Ejemplo | Dónde se utiliza |
|---|---|---|
| Dominio MCP | `mcp.ejemplo.org` | Túnel, audiencia y URL del plugin |
| Dominio de identidad | `identidad.ejemplo.org` | Hostname de Keycloak y descubrimiento OAuth |
| Realm | `mcp` | Emisor de tokens y usuario de prueba |
| Cliente OAuth | `chatgpt-regresion` | Registro de la conexión en ChatGPT |
| Recurso OAuth | `https://mcp.ejemplo.org/mcp` | Audiencia exacta, sin barra final |
| Scope | `mcp:access` | Permiso que exige el servidor |

Comprueba `docker version`, `python --version` y `cloudflared --version`. Instala `cloudflared` siguiendo sus [descargas oficiales](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/downloads/) si no está disponible. Este túnel es una opción de publicación HTTPS; es distinto de Secure MCP Tunnel de OpenAI.

Abre PowerShell en la raíz del proyecto y define los dominios reales:

```powershell
Set-Location 'D:\onedrive\Documentos\ChatGPT\ifcd107\ejercicios\proyecto_regresion_polinomica'
$mcpDominio = 'mcp.ejemplo.org'
$identidadDominio = 'identidad.ejemplo.org'
$mcpRecurso = "https://$mcpDominio/mcp"
$identidadBase = "https://$identidadDominio"
```

### Paso 2 crear un túnel con direcciones estables

La zona DNS de tu dominio debe estar activa en tu cuenta de Cloudflare. Usa dos subdominios libres; no sobrescribas registros DNS de servicios existentes. Ejecuta:

```powershell
cloudflared tunnel login
cloudflared tunnel create regresion-mcp
cloudflared tunnel route dns regresion-mcp $mcpDominio
cloudflared tunnel route dns regresion-mcp $identidadDominio
```

El primer comando abre el navegador para autorizar tu dominio. El segundo muestra un UUID y crea un archivo privado de credenciales. Anota ambos. Copia `mcp_gateway/chatgpt_setup/cloudflared.template.yml` a `%USERPROFILE%/.cloudflared/mcp-config.yml`. Edita la copia con tu UUID, ruta de credenciales y los dos dominios; conserva las reglas de rutas y el 404 final.

```powershell
$tunnelConfig = Join-Path $env:USERPROFILE '.cloudflared/mcp-config.yml'
Copy-Item -LiteralPath 'mcp_gateway/chatgpt_setup/cloudflared.template.yml' -Destination $tunnelConfig
notepad $tunnelConfig
cloudflared tunnel --config $tunnelConfig ingress validate
cloudflared tunnel --config $tunnelConfig run regresion-mcp
```

Deja la terminal del túnel abierta y usa otra para los pasos siguientes. Al principio puede devolver 502 porque los servicios locales todavía no están preparados. El túnel entrega HTTPS público y reenvía MCP al puerto local 8008 y Keycloak al 8081. La [guía del túnel](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/do-more-with-tunnels/local-management/create-local-tunnel/) explica su creación y las [reglas de configuración](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/do-more-with-tunnels/local-management/configuration-file/) permiten publicar varios servicios.

No pongas una pantalla adicional de login de Cloudflare Access delante de `/mcp`, el descubrimiento o los endpoints OAuth: este procedimiento utiliza el login de Keycloak y ChatGPT necesita llegar al protocolo directamente. Las credenciales JSON del túnel permanecen en la carpeta privada del usuario y no se incluyen en el ZIP.

### Paso 3 preparar el realm y arrancar Keycloak

En la nueva terminal vuelve a definir las variables del paso 1. Genera una copia de la plantilla del realm con la audiencia real:

```powershell
$realmImport = Join-Path $env:TEMP 'regresion-mcp-realm-import'
New-Item -ItemType Directory -Force -Path $realmImport | Out-Null
$realmTexto = Get-Content -LiteralPath 'mcp_gateway/chatgpt_setup/mcp-realm.template.json' -Raw
$realmTexto = $realmTexto.Replace('https://mcp.ejemplo.org/mcp', $mcpRecurso)
$realmArchivo = Join-Path $realmImport 'mcp-realm.json'
[System.IO.File]::WriteAllText($realmArchivo, $realmTexto, [System.Text.UTF8Encoding]::new($false))
```

La plantilla configura un recurso `mcp-resource` con atributo `resource_url`, un cliente público `chatgpt-regresion` con PKCE S256 y el scope `mcp:access`. El mapper de audiencia vincula el cliente al recurso. Las URI de retorno están vacías deliberadamente hasta copiar la que corresponda a tu conexión. Esta vinculación sigue la [configuración MCP de Keycloak](https://www.keycloak.org/securing-apps/mcp-authz-server).

Solicita una contraseña de administrador sin mostrarla ni escribirla en el historial y arranca un contenedor nuevo:

```powershell
$env:KC_BOOTSTRAP_ADMIN_USERNAME = 'admin'
$claveAdmin = Read-Host 'Contraseña nueva para el administrador de Keycloak' -AsSecureString
$env:KC_BOOTSTRAP_ADMIN_PASSWORD = [System.Net.NetworkCredential]::new('', $claveAdmin).Password
docker run -d --name mcp-keycloak -p 127.0.0.1:8081:8080 --env KC_BOOTSTRAP_ADMIN_USERNAME --env KC_BOOTSTRAP_ADMIN_PASSWORD --mount type=volume,source=mcp_keycloak_data,target=/opt/keycloak/data --mount "type=bind,source=$realmImport,target=/opt/keycloak/data/import,readonly" quay.io/keycloak/keycloak:26.8.2 start-dev --hostname $identidadBase --http-enabled=true --proxy-headers=xforwarded --features=resource-indicators --import-realm
Remove-Item Env:KC_BOOTSTRAP_ADMIN_PASSWORD
docker logs --tail 60 mcp-keycloak
```

Conserva esa contraseña en tu gestor de secretos. Si ya existe un contenedor con ese nombre, revisa `docker ps -a --filter name=mcp-keycloak`; no lo borres para repetir la receta. Después del primer arranque, utiliza `docker start mcp-keycloak` o `docker stop mcp-keycloak`. El volumen conserva su estado. Modificar el JSON y reiniciar no sobrescribe un realm existente: cambia su configuración desde la consola.

Abre `https://identidad.ejemplo.org/admin/` con tu dominio real e inicia sesión como administrador. Comprueba que aparece el realm `mcp`, separado de `master`, y selecciona `mcp`. Esta URL solo funciona mientras el túnel y el contenedor estén activos. Para detalles de arranque, importación y hostname consulta las guías de [contenedores](https://www.keycloak.org/server/containers), [importación](https://www.keycloak.org/server/importExport) y [hostname](https://www.keycloak.org/server/hostname).

### Paso 4 crear el usuario y revisar el cliente OAuth

En el realm `mcp`, abre Users, Create new user y crea `profesor` con los datos que exija el perfil. En Credentials establece su contraseña. Para esta cuenta de prueba puedes desactivar Temporary y completar nombre y correo para evitar acciones pendientes. No uses la cuenta administrativa de `master` para autenticarte en el plugin.

En Clients revisa `chatgpt-regresion`: Client authentication debe estar desactivado porque es un cliente público; Standard flow, activado; Direct access grants e Implicit flow, desactivados. En los ajustes avanzados debe figurar PKCE S256. El cliente debe tener asignado `mcp:access` como scope predeterminado y el mapper de audiencia `mcp-resource-audience`. Conserva las URI de retorno vacías hasta el paso 7; no uses un comodín para `chatgpt.com`. La [guía de administración](https://www.keycloak.org/docs/latest/server_admin/index.html) describe usuarios, clientes y scopes.

La receta usa un cliente predefinido, no requiere registro dinámico ni habilitar CIMD. Si deseas un cliente confidencial en su lugar, activa Client authentication en Keycloak y configura también el secreto real y un método de autenticación de token compatible en ChatGPT; no inventes un secreto para el cliente público.

### Paso 5 verificar el descubrimiento del proveedor

Desde la terminal del proyecto ejecuta:

```powershell
$issuerMcp = "$identidadBase/realms/mcp"
$oidc = Invoke-RestMethod "$issuerMcp/.well-known/openid-configuration"
$oidc | Select-Object issuer, authorization_endpoint, token_endpoint, jwks_uri
$oidc.code_challenge_methods_supported
$oidc.token_endpoint_auth_methods_supported
Invoke-RestMethod $oidc.jwks_uri | Select-Object -ExpandProperty keys | Select-Object kid, kty, alg
```

Comprueba que `issuer` coincide con `https://identidad.ejemplo.org/realms/mcp`, que los endpoints usan HTTPS público, que se anuncia S256 y que JWKS devuelve claves RSA. El método `none` debe estar admitido para este cliente público. Si aparecen URLs `localhost`, revisa `--hostname` y el proxy antes de seguir. La identidad pública debe ser accesible tanto desde el navegador como desde el contenedor MCP.

### Paso 6 conectar el MCP con el proveedor y con Flask

Actualiza las líneas correspondientes de `.env` con tus dominios:

```dotenv
MCP_AUTH_MODE=oauth
MCP_PUBLIC_URL=https://mcp.ejemplo.org/mcp
MCP_OAUTH_ISSUER=https://identidad.ejemplo.org/realms/mcp
MCP_OAUTH_JWKS_URL=https://identidad.ejemplo.org/realms/mcp/protocol/openid-connect/certs
MCP_OAUTH_SCOPES=mcp:access
```

Si usaste el arranque Bearer anterior, elimina de esta sesión únicamente las variables MCP que lo reemplazan para que Compose lea los nuevos valores de `.env`:

```powershell
'MCP_AUTH_MODE','MCP_PUBLIC_URL','MCP_OAUTH_ISSUER','MCP_OAUTH_JWKS_URL','MCP_OAUTH_SCOPES' | ForEach-Object { Remove-Item -LiteralPath "Env:$_" -ErrorAction SilentlyContinue }
docker compose up -d --build regression-api
$claveFlask = Read-Host 'Contraseña admin de la API Flask indicada en .env' -AsSecureString
$credenciales = @{ username = 'admin'; password = [System.Net.NetworkCredential]::new('', $claveFlask).Password } | ConvertTo-Json
$sesionFlask = Invoke-RestMethod -Method Post -Uri 'http://localhost:5000/api/v1/auth/token' -ContentType 'application/json' -Body $credenciales
$env:REGRESSION_API_TOKEN = $sesionFlask.access_token
Remove-Variable credenciales, claveFlask
docker compose up -d --build --force-recreate regression-mcp
docker compose logs --tail 50 regression-mcp
```

No vuelques `$sesionFlask` en pantalla. El token de Flask debe renovarse cuando caduque aunque OAuth siga conectado. La contraseña del usuario `profesor`, la de administrador de Keycloak y la de Flask son diferentes credenciales.

Comprueba la publicación:

```powershell
$recurso = Invoke-RestMethod "https://$mcpDominio/.well-known/oauth-protected-resource/mcp"
$recurso | Select-Object resource, authorization_servers, scopes_supported
curl.exe -i "https://$mcpDominio/mcp"
```

El descubrimiento debe indicar el recurso `$mcpRecurso`, el issuer del realm y `mcp:access`. La llamada sin credencial a `/mcp` debe devolver 401, no 200 ni una página HTML. El encabezado `WWW-Authenticate` debe apuntar al descubrimiento público. Un 502 significa que el túnel no alcanza el servicio local.

### Paso 7 registrar la conexión y autorizar su retorno

En ChatGPT web abre [Plugins](https://chatgpt.com/plugins), añade un servidor MCP y establece los siguientes datos. Si no aparece la opción, consulta los permisos de creación de tu cuenta o workspace; la URL HTTPS por sí sola no concede ese permiso.

| Campo | Valor para esta receta |
|---|---|
| Nombre | Regresión MCP |
| Server URL | `https://mcp.ejemplo.org/mcp` con tu dominio real |
| Authentication | OAuth |
| Client ID predefinido | `chatgpt-regresion` |
| Client secret | Vacío para el cliente público de esta receta |
| Scope, si se solicita | `mcp:access` |

Si solicita elegir método de autenticación del token, usa `none` para el cliente público. Los endpoints se descubren desde Keycloak; si la interfaz los pide, utiliza `authorization_endpoint` y `token_endpoint` comprobados en el paso 5. No selecciones No authentication ni pegues la clave `MCP_CLIENT_TOKEN` en lugar de las credenciales OAuth.

Copia la Redirect URI o Callback URL exacta mostrada en la configuración de esa conexión. Vuelve a Keycloak, Clients, `chatgpt-regresion`, Settings y añade esa URI a Valid redirect URIs. Guarda y vuelve a ChatGPT para continuar. Si la interfaz solo muestra la callback después de crear la conexión, guárdala, copia su callback y vuelve a conectar una vez autorizada en Keycloak. Una primera respuesta `Invalid redirect_uri` puede resolverse así sin cambiar el dominio ni crear clientes adicionales.

No supongas que todas las cuentas usan la misma callback: puede ser una URL con identificador o una estable, según el flujo. Conserva exactamente la que muestre ChatGPT. Este criterio y el uso de código de autorización con PKCE se explican en la [autenticación oficial de OpenAI](https://developers.openai.com/plugins/build/auth).

Completa el aviso y la creación del plugin. Cuando se abra Keycloak, inicia sesión con `profesor` del realm `mcp`; el retorno debe llevarte a ChatGPT y permitir descubrir cuatro herramientas. Revisa las herramientas e instala el plugin. Los pasos de interfaz están recogidos en la [guía oficial de conexión](https://developers.openai.com/plugins/deploy/connect-chatgpt).

### Paso 8 comprobar una conexión efectiva

En un chat nuevo escribe `@` y selecciona Regresión MCP. Pide: «Usa `consultar_api` con path `/api/v1/health` y muestra el estado HTTP». Después ejecuta el entrenamiento pequeño del apartado de ejemplos con una referencia nueva, como `chatgpt_real_01`.

La conexión queda comprobada cuando se observan las cuatro herramientas, health devuelve 200 y un entrenamiento autorizado devuelve su resultado y un artefacto existente en `runs/`. Ver una pantalla de login o guardar el plugin no acredita por sí solo esas tres comprobaciones. Conserva evidencias sin tokens ni contraseñas.

| Incidencia | Comprobación concreta |
|---|---|
| El túnel muestra 502 | Revisar proceso `cloudflared`, `docker logs` y puertos 8008/8081 |
| `Invalid redirect_uri` | Comparar callback de ChatGPT y URI exacta del cliente Keycloak |
| `invalid_client` | Comprobar Client ID, cliente público y método `none`; no introducir secreto ficticio |
| `invalid_target` | Revisar `resource_url`, audiencia del mapper y función `resource-indicators` |
| Error de scope | Confirmar `mcp:access` asignado al cliente y pedido por la conexión |
| HTTP 401 MCP tras el login | Revisar `iss`, `aud`, RS256, reloj y acceso del contenedor a JWKS |
| HTTP 403 MCP | El JWT no contiene todos los scopes exigidos |
| `body` con error y `status_code: 401` | Renovar `REGRESSION_API_TOKEN` de Flask y recrear MCP |

No copies un access token a un decodificador web para diagnosticarlo. El proveedor y los logs de prueba permiten revisar la configuración sin divulgarlo. Si cambias audiencia, scopes o identidad, recrea el MCP y actualiza la conexión en ChatGPT antes de repetir la autorización.

### Mantener y detener el laboratorio

El ordenador, Docker, los servicios y la terminal del túnel deben permanecer activos durante la prueba. Para detener la publicación pulsa Ctrl+C en la terminal de `cloudflared`; para detener solo la identidad ejecuta `docker stop mcp-keycloak`. No borres su volumen para reiniciar una sesión. Los tokens OAuth de acceso caducan; completa de nuevo el login si no se ha configurado renovación. Si necesitas sesiones sin reautenticación, configura y prueba refresh tokens y `offline_access` en el proveedor antes de distribuir el plugin.

Los comandos anteriores son instrucciones para ejecutar con tus dominios y cuentas. La edición de este documento no crea registros DNS, no publica servicios y no registra el plugin en una cuenta. Antes de usar datos reales o servir a varios usuarios, sustituye el laboratorio de identidad por una operación de producción y añade la separación de datos que el backend requiera.

## Ejemplos de llamadas de herramientas

1. Ejecuta `catalogo_api` para descubrir las rutas, sus campos y descripciones; la documentación HTTP detallada continúa en el README y la colección Postman.
2. Ejecuta `consultar_api` con `{"path":"/api/v1/health"}`.
3. Envía a `ejecutar_json`:

```json
{"path":"/api/v1/regresion/polinomica","payload":{"reference":"mcp_demo","degree":2,"data":[{"x":0,"y":1},{"x":1,"y":3},{"x":2,"y":9},{"x":3,"y":19},{"x":4,"y":33},{"x":5,"y":51}]}}
```

4. Envía a `ejecutar_csv`:

```json
{"path":"/api/v1/regresion/polinomica/csv","csv_text":"x,y\n0,1\n1,3\n2,9\n3,19\n4,33\n5,51\n","fields":{"reference":"mcp_csv","degree":"2"}}
```

5. Para inferencia usa `/api/v1/regresion/predecir/csv`, un CSV con las features originales y `fields` con `runid` de una ejecución existente. El puente no acepta archivos joblib externos, rutas locales ni URLs de descarga. Los artefactos devueltos son rutas de la API bajo `runs/`, no descargas MCP. El límite CSV del puente es 1 MiB UTF-8; para archivos mayores usa la API directamente.

Las herramientas de ejecución escriben resultados y consumen recursos; solicita entrenamientos de forma explícita en el cliente. Un 401 requiere renovar el Bearer. Si falta `REGRESSION_API_TOKEN`, solo funcionan catálogo y GET. `MCP_API_TIMEOUT` controla la espera por petición (300 s por defecto); no controla el tiempo de entrenamiento del backend.

## Servicios del esquema

El Compose raíz inicia MCP, Flask, PostgreSQL, Ollama e inicializador de modelos, n8n, Flowise y su inicializador de permisos, Random Forest UI y el laboratorio PostGIS con su UI. Flask utiliza `api_functions.py`, `regression/`, `primitiva/`, Ollama, PostgreSQL y el directorio persistente `runs/`. Random Forest UI tiene ejecución propia; PostGIS UI usa su propia base espacial.

Dify está presente en el repositorio pero su `include` está comentado en el Compose raíz: requiere preparación y arranque aparte. Los flujos de n8n, Flowise y Dify hacia API/MCP/Ollama se configuran en esas aplicaciones; añadir el servicio no crea agentes ni flujos automáticamente. BentoML y Triton son despliegues independientes con entrenamiento y almacenamiento propios. El MCP añadido cubre la API Flask, no las API de esos despliegues. `analisis_eda/`, ejemplos, Postman, documentación y LaTeX son recursos de apoyo, no servicios residentes.

## Validación y mantenimiento

```powershell
mcp_gateway/.venv/Scripts/python -m unittest discover -s mcp_gateway -p 'test_*.py' -v
docker compose config --quiet
```

Las pruebas usan HTTP simulado y el protocolo MCP real sobre stdio; no entrenan ni necesitan secretos, PostgreSQL u Ollama. Para validar el despliegue real, arranca los servicios, conecta un cliente y ejecuta health y un entrenamiento de ejemplo; comprueba el identificador de ejecución y `runs/`. No atribuyas a estas pruebas una validación de Docker o de modelos reales.

El esquema PNG se regenera con `python scripts/generate_architecture.py` (necesita Pillow). Si añades endpoints con formatos nuevos, amplía el adaptador y sus pruebas; el catálogo por sí solo no añade soporte para nuevos formatos de cuerpo.

La suite incluye sesión MCP stdio, reenvío JSON/multipart, rechazo de entradas, errores HTTP, autenticación Bearer, configuración obligatoria, descubrimiento OAuth y validación de firma, claims y scopes. Las pruebas OAuth utilizan claves temporales y un JWKS simulado; no sustituyen una conexión real de ChatGPT a un proveedor configurado. El SDK fijado puede emitir una advertencia de tipado `lifespan` con versiones recientes de pydantic-settings.
