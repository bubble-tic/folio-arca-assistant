<p align="center">
  <a href="https://folio.bubbletic.com/">
    <img src="assets/folio-logo.svg" alt="Folio" width="220">
  </a>
</p>

# Asistente ARCA de Folio

Un skill para que tu agente te ayude, paso a paso, a configurar ARCA con Folio.
Incluye instrucciones portables y un cliente MCP local para conectar el
asistente con tu cuenta de Folio cuando el backend de autorización esté habilitado.

[Conocer Folio](https://folio.bubbletic.com/) · [Leer el skill](skills/folio-arca-setup/SKILL.md) · [Licencia y permisos](#licencia)

> **En desarrollo — cliente 0.2.0.** El skill y el cliente local están implementados
> y probados con respuestas sintéticas. La autorización del asistente, su pantalla
> de consentimiento y el registro persistente del aviso **todavía no están
> implementados en el backend publicado de Folio**. El cliente se detiene si la
> capacidad no está habilitada. Este repositorio no habilita esa función en producción.

## ¿Qué es Folio?

[Folio](https://folio.bubbletic.com/) es una plataforma para empresas y
profesionales de Argentina: permite organizar clientes y gestionar comprobantes
electrónicos con ARCA, con facturación manual y programada. Este repositorio de
[Bubbletic](https://github.com/bubble-tic) contiene el asistente, separado del
producto, de su backend y de sus datos.

## ¿Por qué existe este asistente?

Antes de facturar desde Folio, el titular o su representante necesita completar
pasos en ARCA: delegar Facturación Electrónica al prestador indicado por Folio y
configurar un punto de venta exclusivo compatible con Web Services. Después,
Folio debe aceptar la designación y comprobar la conexión.

El asistente ayuda a entender esos pasos, revisar lo ya configurado y evitar
repetir trámites. Completar una pantalla no significa que la conexión esté
verificada ni habilita por sí solo la emisión.

## Qué hace

- Guía la revisión del emisor y la empresa correcta en Folio.
- Ayuda con la delegación de Facturación Electrónica y el punto de venta.
- Usa el navegador disponible en tu agente o te guía manualmente.
- Pide confirmación antes de efectuar cambios en ARCA.
- Al terminar, siempre pregunta si querés avisar a Folio para revisar la conexión.
- Define un cliente autenticado para ese aviso; queda pendiente su implementación en el servidor.

El asistente no emite facturas, administra certificados ni activa programaciones.
Tu contraseña de Folio, clave fiscal, CAPTCHA, QR y segundo factor los completás
vos directamente en el navegador; no se piden por el chat o la terminal.

## Cómo funciona el recorrido previsto

1. Pedís a tu agente que use el skill para configurar ARCA con Folio.
2. El cliente verifica si Folio tiene habilitada la autorización del asistente.
3. Cuando exista esa función, iniciás sesión en la web oficial y elegís la empresa y los permisos.
4. El agente te ayuda con la configuración en Folio y ARCA, con tu intervención en los accesos y confirmaciones.
5. Al terminar, pregunta: **«¿Terminaste los pasos en ARCA y querés avisarle a Folio para que revise la conexión?»**
6. Con tu confirmación, el cliente enviará el aviso. Su estado será **pendiente de verificación** hasta que Folio compruebe la conexión.

Hoy el paso de autorización se detiene si el servidor no ofrece esa capacidad.
La guía se puede leer públicamente; restringir las operaciones a usuarios de
Folio requiere autorización real del backend, no ocultar este repositorio.

## Requisitos y compatibilidad

- Cuenta de Folio y permisos sobre la empresa que querés configurar.
- Acceso como titular o representante autorizado en ARCA.
- Un agente que pueda cargar skills o seguir estas instrucciones.
- Navegador interactivo visible para vos, o disposición a hacer los pasos manualmente.
- Para el cliente MCP local: Python 3.9 o superior y un host compatible con MCP stdio.

El paquete sigue el formato [Agent Skills](https://agentskills.io/specification).
Claude Code, Gemini CLI, Codex y otros entornos tienen mecanismos propios de
instalación. El soporte de skills, MCP y navegador depende de cada producto y
configuración: **no hay una instalación universal para cualquier chat**.
Ver [compatibilidad y navegador](skills/folio-arca-setup/references/browser.md).

## Instalar el skill

```sh
git clone https://github.com/bubble-tic/folio-arca-assistant.git
cd folio-arca-assistant
```

Cargá o copiá la carpeta completa `skills/folio-arca-setup` en el directorio de
skills que documente tu agente. Conservá sus referencias, scripts y licencias.
Instalar el skill no instala un navegador ni conecta automáticamente un MCP.

Después podés pedir:

> Usá folio-arca-setup para ayudarme a configurar ARCA con Folio. Yo completo el
> acceso y los controles de seguridad. Al terminar, preguntame si quiero avisar a Folio.

## Conectar el cliente MCP para un piloto local

El bridge usa únicamente la biblioteca estándar de Python. No abre puertos ni
controla el navegador. Un host con MCP stdio suele admitir una configuración como:

```json
{
  "mcpServers": {
    "folio-arca-assistant": {
      "command": "python3",
      "args": ["/ruta/absoluta/folio-arca-assistant/skills/folio-arca-setup/scripts/folio_bridge.py"]
    }
  }
}
```

Reemplazá la ruta por la real y seguí la configuración de tu host. Los clientes
web que solo aceptan MCP remoto requieren otra integración; adjuntar este archivo
no instala el proceso local.

| Herramienta | Función |
| --- | --- |
| `folio_connect` | Solicitar el enlace de autorización oficial si el servidor lo habilita. |
| `folio_connection_status` | Consultar el estado del acceso respetando el intervalo de espera. |
| `folio_setup_context` | Consultar el contexto autorizado de empresa, emisor y puntos. |
| `folio_notify_setup_complete` | Registrar el aviso con confirmación explícita del usuario. |
| `folio_disconnect` | Cancelar o revocar el acceso de este asistente. |

Si recibís `feature_unavailable`, el backend todavía no habilita la función.
No pegues cookies, contraseñas o tokens para continuar. El cliente conserva
credenciales solo en memoria y no las incluye en resultados visibles para el modelo.

## Desarrollo y comprobaciones

Desde la raíz del repositorio:

```sh
python3 -m unittest discover -s skills/folio-arca-setup/scripts -p 'test_*.py' -v
```

El 01/12/2026 se comprobaron 20 pruebas y la interoperabilidad de descubrimiento
y llamada sin autenticar con el cliente oficial MCP Python SDK 2.3.0, negociando
el protocolo 2025-11-25. La consulta privada sin login fue rechazada.

Las pruebas no llaman ARCA ni producción. Cubren espera, rechazo y vencimiento,
origen y redirecciones, protección de tokens, revocación incierta, aislamiento
por empresa e idempotencia del aviso. Una prueba usa un servidor HTTP temporal
limitado a loopback. Estas comprobaciones no sustituyen una prueba completa con
el backend real ni acreditan compatibilidad de extremo a extremo con todos los agentes.

### Documentación técnica

- [Instrucciones del skill](skills/folio-arca-setup/SKILL.md).
- [Contrato propuesto de autenticación y herramientas](skills/folio-arca-setup/references/authentication.md).
- [Navegador y compatibilidad](skills/folio-arca-setup/references/browser.md).
- [Recorrido de configuración y fuentes oficiales](skills/folio-arca-setup/references/flow.md).

El contrato del servidor describe trabajo pendiente. Su autenticación, permisos,
persistencia y comprobación con ARCA pertenecen al producto Folio. No necesitás
clonar Folio para ejecutar las pruebas de este cliente.

## Licencia

Código e instrucciones: [PolyForm Noncommercial 1.0.0](LICENSE.md), con un
[permiso adicional explícito](ADDITIONAL-PERMISSION.md) para que los clientes
configuren su propia cuenta de Folio, incluso cuando la usan para su negocio.

Podés consultar, adaptar y compartir el proyecto según esos términos. El permiso
no habilita venderlo, alquilarlo, ofrecerlo como servicio comercial ni cobrar a
terceros por un servicio de configuración basado en él. Otros usos comerciales
requieren autorización escrita. Conservá los avisos al redistribuirlo.

Es un repositorio público con restricciones comerciales; no se presenta como
software de código abierto bajo una licencia OSI. El texto de PolyForm se conserva
sin modificaciones y el permiso adicional está separado.

El nombre y el logo de Folio conservan sus derechos de marca; la licencia no los
cede. Este proyecto no es un producto oficial de ARCA ni implica su aval.
Ver [avisos y procedencia](NOTICE).
