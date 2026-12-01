# Manual del profesor para enseñar MCP con la API de regresión

Este manual permite impartir una clase práctica de tres horas sobre Model Context Protocol utilizando el servidor `mcp_gateway/server.py`. El alumnado descubrirá herramientas, consultará la API, enviará datos de entrenamiento y distinguirá los errores del protocolo de los errores HTTP. El resultado evaluable es una ejecución documentada y una explicación del recorrido de sus datos.

Está dirigido a un grupo con conocimientos básicos de Python, JSON, HTTP y regresión. Se recomienda trabajar por parejas, alternando los papeles de operador y observador. El profesor debe preparar y probar el entorno antes de la sesión; la descarga inicial de modelos Ollama no forma parte del tiempo de clase.

## Objetivos de aprendizaje

Al terminar, cada estudiante debe poder:

- Identificar la aplicación anfitriona, el cliente MCP, el servidor MCP y la API HTTP.
- Explicar la diferencia entre descubrir una herramienta y ejecutarla.
- Elegir `consultar_api`, `ejecutar_json` o `ejecutar_csv` según la tarea.
- Interpretar `status_code` y `body` y localizar dónde se ha producido un fallo.
- Explicar cómo se utiliza el Bearer, dónde se ejecuta el entrenamiento y dónde quedan los artefactos.
- Justificar las limitaciones del servidor local y proponer una mejora concreta.

## Recursos y preparación del profesor

Utiliza los siguientes archivos como material de clase:

| Recurso | Uso docente |
|---|---|
| [Esquema de arquitectura](arquitectura_aplicacion.png) | Explicar componentes y conexiones |
| [Guía de implementación](IMPLEMENTACION_MCP.md) | Preparar Docker, stdio y credenciales |
| [Servidor MCP](../mcp_gateway/server.py) | Lectura guiada del adaptador |
| [Pruebas del puente](../mcp_gateway/test_server.py) | Comprobar el contrato sin entrenar |
| [API Flask](../app.py) | Consultar rutas y validaciones |
| [Funciones de aplicación](../api_functions.py) | Seguir entrenamiento y persistencia |

Necesitarás Python 3.11, Docker Desktop operativo si eliges Compose y un cliente MCP compatible con stdio o Streamable HTTP. No hace falta un modelo de lenguaje para probar el protocolo: un cliente que permita listar y llamar herramientas es suficiente. Un asistente con LLM añade selección de herramientas a partir del lenguaje natural.

Prepara un entorno por pareja o demuestra desde el equipo del profesor. HTTP autentica a los clientes con una clave MCP compartida o con OAuth; stdio utiliza los permisos de la cuenta local. Los clientes autorizados siguen compartiendo una identidad API Flask. Para esta práctica, cada pareja trabaja localmente o observa la demostración del profesor; no distribuyas credenciales del docente ni cambies la publicación del puerto a `0.0.0.0`.

Antes de la sesión:

1. Revisa la guía de implementación y conserva las credenciales locales fuera del material distribuido.
2. Construye y arranca `regression-api`; espera a que sus dependencias estén preparadas.
3. Comprueba health y obtén un Bearer con `/api/v1/auth/token`.
4. Configura el Bearer de Flask y arranca el MCP con el transporte que utilizarás. Para HTTP local, genera además `MCP_CLIENT_TOKEN`, de al menos 32 caracteres, y configura `MCP_AUTH_MODE=bearer`; introduce esa clave en las cabeceras del cliente MCP.
5. Conecta el cliente, lista las cuatro herramientas y ejecuta una llamada de prueba.
6. Ejecuta el ejemplo de entrenamiento y confirma los artefactos en `runs/`.
7. Guarda una respuesta de ejemplo sin secretos para explicar los resultados si falla el entorno del aula.

Desde la raíz del proyecto puedes verificar las pruebas y la configuración:

```powershell
mcp_gateway/.venv/Scripts/python -m unittest discover -s mcp_gateway -p 'test_*.py' -v
docker compose config --quiet
```

Las pruebas usan el protocolo MCP real sobre stdio y HTTP simulado. No acreditan que Docker, PostgreSQL, Ollama o el entrenamiento real funcionen. La comprobación previa del punto 6 sí necesita esos servicios según el flujo utilizado.

## Secuencia de la clase

| Minutos | Actividad | Evidencia observable |
|---|---|---|
| 0 a 15 | Pregunta inicial y arquitectura | El alumnado dibuja el recorrido de una petición |
| 15 a 35 | Conceptos y lectura del servidor | Identifica descubrimiento, ejecución y HTTP |
| 35 a 55 | Demostración del profesor | Catálogo y health obtenidos desde el cliente |
| 55 a 85 | Práctica de entrenamiento con JSON | Llamada, respuesta y referencia de ejecución |
| 85 a 95 | Descanso | — |
| 95 a 125 | Práctica con CSV y comparación | Multipart explicado y resultado registrado |
| 125 a 150 | Diagnóstico de fallos | Clasificación y corrección de tres incidencias |
| 150 a 170 | Lectura de código y mejora propuesta | Justificación técnica breve |
| 170 a 180 | Evaluación y cierre | Entrega y cuestionario individual |

Si dispones de 90 minutos, prepara el entorno de antemano y conserva arquitectura, demostración, entrenamiento JSON y dos fallos. Deja CSV y lectura de código como trabajo posterior.

## Explicación conceptual para el aula

Plantea esta pregunta: «Una API ya admite peticiones HTTP. ¿Qué aporta colocar un servidor MCP delante?». La respuesta que se busca es que el cliente puede descubrir herramientas con descripciones y esquemas de entrada y pedir su ejecución mediante un protocolo común. La lógica de regresión sigue en la API.

![Arquitectura de la aplicación](arquitectura_aplicacion.png)

En este proyecto el recorrido es: usuario → aplicación anfitriona y su cliente MCP → servidor MCP → API Flask → funciones de entrenamiento → resultados. La respuesta vuelve por el mismo camino. El LLM, cuando se utiliza, propone la herramienta y sus argumentos; el servidor ejecuta la llamada HTTP.

| Concepto | Ejemplo en esta práctica |
|---|---|
| Aplicación anfitriona | IDE, asistente o aplicación donde trabaja el usuario |
| Cliente MCP | Componente de esa aplicación que se conecta al servidor |
| Servidor MCP | `mcp_gateway/server.py` |
| Herramienta | `ejecutar_json` con argumentos definidos |
| API HTTP | Flask en el puerto 5000 |
| Transporte MCP | stdio o Streamable HTTP |
| Bearer API | Credencial que el puente añade a las peticiones POST |
| Credencial MCP | Bearer local u OAuth que el cliente presenta al puente HTTP |

Muestra tres operaciones del protocolo durante la demostración: inicialización de la sesión, listado de herramientas y llamada a una herramienta. Relaciónalas con `session.initialize()`, `session.list_tools()` y `session.call_tool()` en las pruebas.

Aclara que este servidor registra herramientas con `@mcp.tool()`. No define recursos ni prompts MCP, y tampoco crea un agente autónomo. `catalogo_api` es una herramienta propia que devuelve las rutas Flask; el listado de herramientas MCP es otra operación y muestra las cuatro herramientas del puente.

## Demostración guiada del profesor

### Conectar y descubrir herramientas

Conecta el cliente al servidor preparado. Si utilizas Docker con los valores predeterminados, la URL es `http://localhost:8008/mcp`. En modo stdio el cliente inicia el ejecutable Python y el script, tal como se explica en la guía de implementación.

Pide al alumnado que prediga qué ocurrirá al ejecutar `python mcp_gateway/server.py` sin cliente. El proceso espera mensajes MCP por stdio; no abre una página web ni muestra un menú.

Lista las herramientas. Deben aparecer `catalogo_api`, `consultar_api`, `ejecutar_json` y `ejecutar_csv`. Llama a `catalogo_api` con `{}` y busca `/api/v1/regresion/polinomica`.

Pregunta: «¿El catálogo está entrenando un modelo?». Respuesta: no; lee rutas y docstrings extraídos del código mediante AST. AST es la estructura sintáctica del programa y permite inspeccionarlo sin importar ni ejecutar Flask.

### Consultar el estado

Llama a `consultar_api` con:

```json
{"path":"/api/v1/health"}
```

Se espera `status_code: 200` si la API responde correctamente. Examina el `body` real sin atribuir al endpoint comprobaciones de dependencias que no realice. Un health correcto no demuestra que un entrenamiento vaya a completarse.

Después consulta:

```json
{"path":"/api/v1/regresion/parametros"}
```

Explica que ambas consultas GET funcionan sin `REGRESSION_API_TOKEN` en este puente. Los entrenamientos POST requieren ese Bearer configurado en el proceso servidor. La conexión HTTP al MCP exige antes una credencial MCP válida, incluso para consultar el catálogo o health. Son dos capas diferentes.

## Práctica de entrenamiento con JSON

Entrega este enunciado: «Entrena un polinomio de grado 2 con los datos propuestos, identifica el resultado HTTP y localiza los artefactos de ejecución. Explica qué parte ha resuelto MCP y qué parte ha resuelto Flask».

Cada pareja sustituye `grupo01_json` por una referencia propia, por ejemplo `grupo02_json`. Utiliza una referencia nueva para facilitar el seguimiento de cada ejecución.

Herramienta: `ejecutar_json`.

```json
{
  "path": "/api/v1/regresion/polinomica",
  "payload": {
    "reference": "grupo01_json",
    "degree": 2,
    "data": [
      {"x": 0, "y": 1},
      {"x": 1, "y": 3},
      {"x": 2, "y": 9},
      {"x": 3, "y": 19},
      {"x": 4, "y": 33},
      {"x": 5, "y": 51}
    ]
  }
}
```

Si se usa lenguaje natural, un ejemplo de petición es: «Ejecuta un entrenamiento polinómico de grado 2 con estos seis puntos y referencia grupo01_json. Muéstrame el estado HTTP y las rutas de los resultados». El profesor debe mostrar los argumentos efectivos de la herramienta para comprobar que coinciden con la petición.

Solución razonada: los puntos siguen `y = 2x² + 1`; un ajuste cuadrático compatible debería reproducir esa relación con diferencias numéricas pequeñas. No exijas una estructura inventada de respuesta: utiliza los campos y las métricas que devuelva esta versión de la API. Una métrica de ajuste sobre estos puntos sintéticos no acredita generalización a datos reales.

La pareja debe entregar la herramienta elegida, sus argumentos, `status_code`, una explicación de `body` y la ubicación de al menos un artefacto existente. No aceptes como evidencia de éxito únicamente el texto generado por un asistente.

Pregunta de control: «¿Cambiar la descripción de la herramienta modifica el algoritmo?». Respuesta: puede cambiar cómo un cliente o LLM interpreta la herramienta; el entrenamiento sigue definido por el código de la API y sus argumentos.

## Práctica de entrenamiento con CSV

Enunciado: «Envía los mismos datos mediante CSV y explica cómo el puente forma una petición multipart».

Herramienta: `ejecutar_csv`.

```json
{
  "path": "/api/v1/regresion/polinomica/csv",
  "csv_text": "x,y\n0,1\n1,3\n2,9\n3,19\n4,33\n5,51\n",
  "fields": {
    "reference": "grupo01_csv",
    "degree": "2"
  }
}
```

Solución razonada: `csv_text` llega como argumento de texto a la herramienta. El puente lo codifica en UTF-8 y lo envía a Flask como archivo multipart llamado `file`, con nombre `datos.csv`. Las opciones de `fields` viajan como campos del formulario. En JSON `degree` era un número; en `fields` es texto y Flask lo convierte y valida.

Pide comparar las respuestas de ambos entrenamientos. Deben usar los mismos puntos y grado, pero pueden tener identificadores y rutas diferentes. La comparación debe centrarse en los datos y resultados numéricos disponibles, no en la igualdad literal de todas las respuestas.

Ampliación: para predecir con un modelo existente utiliza la misma herramienta y la ruta `/api/v1/regresion/predecir/csv`, un CSV con las features originales y `fields` con `runid`. El identificador debe corresponder a un modelo `.joblib` registrado y accesible por la API; confirma ese requisito antes de proponerlo como práctica obligatoria. El puente no permite cargar modelos externos.

## Taller de diagnóstico con soluciones

Haz que cada pareja anuncie primero en qué capa espera el fallo y después ejecute la prueba. No muestres tokens en capturas ni entregas.

| Caso propuesto | Resultado esperado | Explicación y corrección |
|---|---|---|
| `consultar_api` con una URL externa como `path` | Error de herramienta | No es una ruta admitida del catálogo; usar una ruta `/api/v1/...` válida |
| `ejecutar_json` con grado 0 y Bearer vigente | Respuesta HTTP 400 dentro de `body` | Flask exige grado entero entre 1 y 10; corregir el dato |
| POST con `REGRESSION_API_TOKEN` vacío | Error de herramienta antes del HTTP | Configurar Bearer en el servidor y reiniciarlo o recrearlo |
| POST con Bearer inválido | HTTP 401 de la API | Obtener un Bearer válido y actualizar el proceso MCP |
| Cliente HTTP sin clave MCP o con clave incorrecta | HTTP 401 antes de las herramientas | Configurar `Authorization: Bearer <clave_mcp>` en el cliente local |
| JWT OAuth válido sin `mcp:access` | HTTP 403 del MCP | Corregir los permisos concedidos en el proveedor |
| CSV de más de 1 MiB UTF-8 | Error de herramienta | Límite del puente; reducir tamaño o utilizar la API directamente |
| API detenida o inaccesible | Error de transporte de la herramienta | Revisar servicio, URL y red; comprobar ejecuciones antes de reintentar |

Es importante distinguir dos canales: el fallo de herramienta MCP y una llamada de herramienta que devuelve `{status_code: 400, body: ...}`. Este puente conserva los códigos HTTP en el resultado; el estudiante debe inspeccionarlos aunque el cliente haya recibido correctamente la respuesta MCP.

Para simular credenciales ausentes utiliza un segundo proceso stdio de práctica o un servidor local temporal. No sustituyas el token del entorno de otros alumnos. En Compose, cambiar `.env` requiere recrear el servicio para actualizar su entorno; editar el archivo no cambia un proceso que ya está ejecutándose.

El Bearer caduca según `API_TOKEN_TTL_SECONDS`, con 3600 segundos por defecto. Un fallo de conexión tiene causas distintas: comprueba la URL desde el contexto donde se ejecuta MCP. Dentro de Docker `localhost` identifica ese contenedor; el puente debe usar `http://regression-api:5000`.

## Lectura guiada del código

Abre `mcp_gateway/server.py` y pide localizar estas cinco decisiones:

1. `load_routes` obtiene métodos, rutas y descripciones de los decoradores Flask y excluye la emisión de tokens.
2. `validate_route` limita las peticiones al catálogo y restringe los segmentos variables de las rutas.
3. `api_request` añade el Bearer en POST, configura timeout y no sigue redirecciones.
4. `ejecutar_json` limita los endpoints que admiten ese formato; `ejecutar_csv` prepara el multipart.
5. El bloque de arranque elige stdio por defecto o Streamable HTTP autenticado con `--transport`. `build_http_app` selecciona Bearer u OAuth; `authentication.py` valida las credenciales de los clientes.

Aclara que el catálogo no es una especificación OpenAPI completa. Incluye rutas y docstrings, pero no garantiza una descripción exhaustiva de todos los campos, tipos y restricciones HTTP. Para confirmar un parámetro se consulta la documentación y el código de la ruta.

Pregunta para discusión: «Si añadimos una ruta en Flask, ¿aparece automáticamente y se puede ejecutar siempre?». Solución: el catálogo AST puede descubrirla si usa los decoradores soportados; el adaptador debe además admitir el método, el formato y, para JSON, la ruta de su lista explícita. En Docker hay que reconstruir la imagen para actualizar la copia del código usada como catálogo.

Propón una mejora para diseñar, sin implementarla durante la práctica: herramientas específicas con argumentos más precisos, una especificación de entrada más completa, autenticación de clientes MCP o separación de identidades API. La propuesta debe identificar qué función o configuración cambiaría y qué prueba comprobaría el resultado.

## Evaluación y rúbrica

Solicita una entrega por pareja con: esquema anotado, llamadas JSON y CSV sin secretos, respuestas relevantes, un artefacto comprobado, diagnóstico de tres fallos y propuesta de mejora. Cada estudiante entrega además las respuestas individuales del apartado siguiente.

| Criterio | Puntos | Evidencia para máxima puntuación |
|---|---|---|
| Arquitectura y conceptos | 2 | Distingue anfitrión, cliente, servidor y API y ubica el entrenamiento |
| Ejecución JSON y CSV | 3 | Argumentos válidos, estados interpretados y artefactos comprobados |
| Diagnóstico | 2 | Clasifica tres fallos por capa y aplica correcciones justificadas |
| Credenciales y límites | 1 | No expone secretos y explica identidad compartida y límite CSV |
| Lectura y mejora | 1 | Relaciona una mejora con código y una prueba pertinente |
| Explicación individual | 1 | Responde con precisión al menos cuatro de las cinco preguntas |

Concede puntuación parcial cuando haya evidencia verificable pero falte explicación. Una llamada fallida bien diagnosticada acredita el apartado de diagnóstico, aunque no sustituye la evidencia de entrenamiento del apartado de ejecución.

## Preguntas individuales y respuestas del profesor

1. **¿Quién entrena el modelo?** La API y sus módulos de aplicación; el servidor MCP adapta y remite la petición.
2. **¿Qué diferencia hay entre `catalogo_api` y listar herramientas MCP?** La primera devuelve rutas Flask; el listado MCP descubre las herramientas que ofrece el servidor.
3. **¿Dónde se configura el Bearer?** En el entorno del servidor MCP como `REGRESSION_API_TOKEN`; no es un argumento de las herramientas.
4. **¿Por qué un timeout no justifica reintentar inmediatamente?** La API puede seguir entrenando y haber generado resultados; hay que revisar ejecuciones y artefactos para evitar duplicados.
5. **¿Podemos utilizar directamente este MCP con usuarios remotos independientes?** HTTP autentica clientes con Bearer u OAuth, pero sigue compartiendo identidad y artefactos de Flask. Para un entorno con datos privados por usuario habría que añadir aislamiento y autorización por usuario, además del transporte HTTPS.

## Demostración adicional desde ChatGPT

Prepara esta ampliación antes de la clase con la sección Consumo desde ChatGPT de la [guía de implementación](IMPLEMENTACION_MCP.md). Necesita un proveedor OAuth que gestione el login y emita JWT RS256, un endpoint HTTPS alcanzable y una cuenta con permisos para añadir el servidor. La clave fija local no sustituye al flujo OAuth de ChatGPT. La demostración puede durar 20 minutos adicionales o reemplazar la propuesta de mejora.

La misma guía incluye ahora la receta completa con Keycloak 26.8.2 y Cloudflare Tunnel para Windows. Resérvala para la preparación previa: disponer del dominio, instalar las herramientas, publicar dos subdominios, importar el realm, crear `profesor`, autorizar la callback y completar el registro no forma parte de esos 20 minutos de demostración. Las plantillas están en `mcp_gateway/chatgpt_setup/` y en la carpeta `chatgpt_setup/` del ZIP documental.

Antes de entrar al aula, registra estos resultados de la receta:

| Preparación | Evidencia necesaria |
|---|---|
| HTTPS | Ambos dominios responden sin errores de certificado |
| Proveedor | Discovery devuelve issuer público y PKCE S256; JWKS contiene claves RSA |
| Cliente | `chatgpt-regresion` tiene la callback exacta y scope `mcp:access` |
| MCP | Discovery coincide con la audiencia y `/mcp` sin credencial devuelve 401 |
| Cuenta | Login de `profesor`, plugin instalado y cuatro herramientas descubiertas |
| Aplicación | Health 200 y un entrenamiento con artefacto existente |

Mantén abiertas las terminales del túnel y los servicios durante la demostración. No distribuyas al alumnado las credenciales de administrador ni el archivo de credenciales del túnel. Para evaluar, recoge el recorrido y los resultados sin secretos. Si falla el alta de la cuenta, aplica el diagnóstico de callback, `invalid_client` y `invalid_target` de la receta antes de modificar el código del puente.

1. Muestra el recorrido ChatGPT → proveedor OAuth → MCP → Flask. El proveedor autentica al usuario; MCP valida el token y Flask sigue recibiendo su propio Bearer.
2. Sin revelar secretos, muestra los metadatos `/.well-known/oauth-protected-resource/mcp`, la audiencia `/mcp` y el scope `mcp:access`.
3. En ChatGPT web abre Plugins y añade el servidor MCP con su URL HTTPS y autenticación OAuth. Completa el login en el proveedor, revisa las herramientas e instala el plugin. Los pasos de interfaz y acceso dependen de la cuenta y sus permisos; consulta la guía enlazada.
4. Abre un chat, selecciona el plugin mediante `@` y solicita: «Usa `consultar_api` con path `/api/v1/health`». Después reproduce la práctica JSON con una referencia distinta.
5. Expande los argumentos y el resultado real de cada llamada. Comprueba el estado HTTP y explica por qué un resultado redactado por el asistente no sustituye la evidencia del backend.

Actividad de evaluación adicional: entrega un diagrama con las dos credenciales y clasifica un 401 antes del listado de herramientas frente a un `status_code: 401` dentro de la respuesta de entrenamiento. Solución: el primero se diagnostica en la autenticación MCP; el segundo en el Bearer de Flask. No deben entregarse capturas con tokens o contraseñas.

Si no dispones de dominio, proveedor o permisos de cuenta, realiza las prácticas locales autenticadas y presenta el recorrido OAuth como explicación, sin atribuirles una conexión efectiva a ChatGPT.

## Alternativa cuando el entorno no esté disponible

Si Docker o la API fallan, realiza la lectura guiada y ejecuta las pruebas del puente si el entorno Python está disponible. Las parejas pueden analizar respuestas de ejemplo preparadas por el profesor y justificar las peticiones que enviarían. Registra esa actividad como simulación y deja la comprobación de entrenamiento y artefactos para una sesión con servicios operativos.

Para cerrar, pide a cada estudiante describir en un minuto el recorrido de una llamada y señalar dónde buscaría un 401, un grado inválido y un error de conexión. Esa explicación permite comprobar que entiende las capas y no solo reproduce comandos.
