# Navegador y compatibilidad

Consultado el 01/12/2026. Las capacidades dependen del producto, versión, cuenta y políticas del host. Un skill aporta instrucciones; un MCP expone herramientas. Instalar uno no instala el otro.

## Selección por capacidad

1. Preferí navegador o computer use ya provisto por el host que permita observar, navegar, interactuar y ceder el control al usuario. Leé sus reglas de sesión, permisos y cierre.
2. Si existe un MCP de navegador, verificá esas capacidades y que la persona pueda intervenir en su sesión visible. Buscar o descargar HTML no alcanza para operar el portal.
3. Sin interacción disponible, guiá manualmente. Si el usuario quiere instalar un MCP, seguí el mecanismo autorizado del host; no cambies configuración al cargar este skill.

| Entorno | Posibilidad documentada, sujeta a configuración |
| --- | --- |
| Claude Code | Skills y extensión oficial Claude in Chrome. |
| Gemini CLI | Skills y servidores MCP conectados; no presupone navegador integrado. |
| ChatGPT/Codex | Skills y control del navegador que ofrezca la superficie concreta; no todos los chats admiten MCP local o escritorio. |
| Otros | Agent Skills cuando lo soporten; alternativamente instrucciones y guía manual. |

Una opción para clientes con MCP local es [Playwright MCP de Microsoft](https://github.com/microsoft/playwright-mcp). Su extensión conecta Chrome/Edge abierto, con autorización; el perfil aislado usa otra sesión. Este paquete no instala ninguno. No expongas depuración remota o control del navegador a Internet.

## Operación

Verificá URL, empresa y contexto antes de escribir. Usá referencias de elementos de una observación reciente y renovala tras cambios de página. Limitá el control a las pestañas del trámite; no recorras correo, gestores de contraseñas u otras cuentas para buscar acceso.

En login, QR, CAPTCHA o segundo factor, entregá el control según el host y esperá. No habilites grabaciones, trazas o exportación de perfiles con datos privados. Para soporte usá estados y mensajes revisados, sin secretos o información personal innecesaria.

Si el portal bloquea automatización o no es posible intervenir manualmente con seguridad, pasá a guía manual. No cambies identidad, IP o mecanismo para eludirlo. Al finalizar, cumplí el protocolo de cierre del host sin cerrar sesiones o pestañas ajenas.

## Fuentes de capacidades e instalación

- [Agent Skills](https://agentskills.io/specification).
- [Claude Code: skills](https://code.claude.com/docs/en/skills) y [Chrome](https://code.claude.com/docs/en/chrome).
- [Gemini CLI: skills](https://geminicli.com/docs/cli/skills/).
- [OpenAI: construir skills](https://learn.chatgpt.com/docs/build-skills).
- [Microsoft: Playwright MCP](https://github.com/microsoft/playwright-mcp).
