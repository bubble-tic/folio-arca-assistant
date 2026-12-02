# Autenticación del cliente local

## Estado y frontera de seguridad

La versión 0.2.0 implementa un cliente MCP **stdio** en Python estándar. El proceso conserva la credencial temporal en memoria y expone cinco herramientas de alto nivel. No controla el navegador: el host aporta esa capacidad. No es un servidor MCP remoto ni un proveedor OAuth completo.

**El backend publicado de Folio todavía no implementa este contrato.** El cliente consulta primero metadata y devuelve `feature_unavailable` si falta o está deshabilitado; no continúa con el login de la web ni intenta extraer su cookie. Las pruebas usan servicios sintéticos y un servidor loopback descartable. No acreditan autenticación real ni compatibilidad de extremo a extremo con todos los agentes.

El origen de ejecución normal está fijado a `https://folio.bubbletic.com`. No recibe un origen alternativo del modelo, de variables de entorno o de argumentos. El transporte valida TLS, no sigue redirecciones y no hereda proxies del entorno. El constructor admite loopback únicamente para pruebas locales explícitas, sin exponerlo como opción del proceso.

## Herramientas

| Herramienta | Comportamiento implementado en el cliente |
| --- | --- |
| `folio_connect` | Consulta disponibilidad y solicita un desafío. Devuelve URL oficial y código público; nunca el `device_code`. |
| `folio_connection_status` | Consulta como máximo una vez, respeta intervalo y `slow_down`, y termina ante rechazo/vencimiento. No devuelve el access token. |
| `folio_setup_context` | Exige credencial vigente y devuelve una proyección acotada de usuario, empresa owner, emisor y puntos. Omite campos adicionales del servidor. |
| `folio_notify_setup_complete` | Exige confirmación explícita y un punto productivo activo declarado. Conserva intención e idempotencia ante incertidumbre; una respuesta satisfactoria solo admite `pending_verification`. |
| `folio_disconnect` | Cancela el desafío o revoca esta conexión. Si no puede confirmarlo, bloquea el uso local de la credencial y permite reintentar la revocación. |

No hay herramienta de HTTP arbitrario, login con contraseña, emisión, cobro ni cambio de estado a verificado. El código y la documentación son públicos: esa limitación local no sustituye autorización en servidor y no puede impedir que otra persona copie o modifique el skill.

## Contrato HTTP que espera el cliente

Es una interfaz consumida por este cliente en desarrollo, **no un listado de endpoints existentes ni un contrato OpenAPI publicado**. Todas las rutas siguientes llevan prefijo `/api`.

- `GET /assistant/metadata`: requiere `enabled=true` y `protocol_version=1`.
- `POST /assistant/device-authorizations`: cuerpo con `client_id=folio-arca-assistant` y scope exacto `arca_setup:read arca_setup:report`. Respuesta con `device_code` de al menos 20 caracteres, código público `ABCDE-FGHIJ`, `verification_uri=https://folio.bubbletic.com/app/assistant/connect`, vencimiento de 30–900 segundos e intervalo de 5–60 segundos.
- `POST /assistant/device-token`: usa `grant_type=urn:ietf:params:oauth:grant-type:device_code`, client_id y el device_code en cuerpo. Acepta los errores normalizados `authorization_pending`, `slow_down`, `access_denied` y `expired_token`. Un éxito debe contener token Bearer, los dos scopes esperados, sin permisos extra (el orden es indiferente), y hasta 1.800 segundos de vigencia. El cliente no implementa refresh.
- `POST /assistant/device-cancel`: prueba de posesión por device_code; cancela únicamente ese desafío/conexión.
- `GET /assistant/context`: Bearer de asistente; devuelve `user.name`, `organization.{id,name,role}`, `issuer.{id,cuit,name}` o null y `points` con número, ambiente y archivo. No debe aceptar seleccionar otra empresa por query. El cliente descarta campos extra.
- `POST /assistant/setup-reports`: Bearer y `Idempotency-Key` UUID. Cuerpo fijo con `point_of_sale`, `environment=production` y `user_confirmed=true`. Respuesta con `id` UUID y `state=pending_verification`.
- `POST /assistant/revoke`: Bearer; revoca solo el grant actual. 401/410 indican que ya no puede usarse. Otros rechazos no confirman revocación.

El token se envía únicamente en la cabecera Authorization de las tres rutas privadas, no en URLs, stdout ni archivos. La respuesta privada no se entrega íntegra al modelo. No se muestran mensajes de error arbitrarios del servidor. No hay reintentos automáticos de escrituras.

## Requisitos del servidor antes de habilitarlo

Estos son requisitos de interoperabilidad y seguridad; el cliente no los acredita por sí mismo:

- Consentimiento web con el login existente, Origin/CSRF, código coincidente, cuenta activa/verificada, membresía owner y empresa seleccionada. El nombre del cliente procede de registro confiable, no de texto libre de la terminal.
- Desafío y canje únicos, vencimiento, limitación compartida de abuso/sondeo y hashes de secretos. No entregar el JWT web existente.
- Grant limitado a usuario, auth_version, empresa, propósito y vencimiento; revocación individual y revalidación de cuenta/permiso en cada operación. Un Bearer de asistente no debe autorizar endpoints generales de la aplicación.
- Aviso auditado e idempotente, separado de aceptación de delegación y `verified_at`. Además de la clave de idempotencia, deduplicar una solicitud pendiente del mismo emisor/punto aunque se reinicie el cliente con otra clave. La confirmación del cliente no prueba autorización en ARCA. El backend valida emisor/punto/ambiente actuales sin confiar en lo que informe el agente.
- Consentimiento y aviso de privacidad completos, sin prometer ausencia de tratamiento por el proveedor de IA. La clave fiscal permanece en ARCA. Los datos personales del responsable no se incorporan a este paquete distribuible.

No agregar los endpoints a OpenAPI como si existieran antes de implementar y probar la capacidad. El flujo para clientes MCP HTTP requiere su autorización OAuth/PKCE propia; este bridge stdio no lo sustituye.

## Referencias

- [RFC 8628: Device Authorization Grant](https://www.rfc-editor.org/rfc/rfc8628).
- [MCP: stdio](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports).
- [MCP: herramientas](https://modelcontextprotocol.io/specification/2025-11-25/server/tools).
- [Autorización MCP HTTP](https://modelcontextprotocol.io/specification/latest/basic/authorization).
