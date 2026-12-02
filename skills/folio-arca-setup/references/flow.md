# Recorrido de configuración

Contrastado con la interfaz y código de Folio del 01/12/2026. No requiere repositorio, SSH, DB ni credenciales del equipo. Si la pantalla difiere, verificá la ayuda vigente; no inventes botones o endpoints.

## 1. Emisor en Folio

Elegí la empresa correcta y abrí Configuración fiscal. Revisá el emisor y **Pasos para facturar**. Un operador puede necesitar al propietario para guardar.

Si falta el emisor, ingresá el CUIT indicado y usá **Consultar en ARCA**, cuando esté disponible. Precarga razón social, IVA conocido y domicilio; no guarda ni acredita delegación. Revisá con el usuario y guardá explícitamente. Un CUIT existente no se edita: ante diferencia, detené el cambio y explicá el conflicto.

Inicio de actividad e IIBB siguen manuales porque no vienen en esa respuesta. No inventes fechas o inscripciones ni deduzcas una exención por monotributo, domicilio o ausencia en una búsqueda.

## 2. Delegación en ARCA

El titular o representante ingresa y selecciona al contribuyente correcto. En Administrador de Relaciones, revisá si ya existe la designación. Si falta, prepará la delegación del web service de **Facturación Electrónica** al prestador confirmado por Folio, contrastando el nombre vigente del servicio. Antes de confirmar, aplicá el resumen y autorización del skill. Comprobá el resultado y cualquier aceptación pendiente.

El cliente delega en el prestador. No crees un computador, CSR, certificado o clave del cliente para sustituir el certificado de Folio. No delegues A13, Constancia u otros servicios como parte implícita del alta.

La [guía oficial de delegación](https://www.arca.gob.ar/ws/WSAA/ADMINREL.DelegarWS.pdf) distingue sistema propio y empresa prestadora; contiene pantallas históricas. El portal vigente y la identidad seleccionada prevalecen sobre su apariencia visual.

## 3. Punto de venta

En la administración de puntos y domicilios de ARCA, revisá los existentes. Folio requiere uno exclusivo con modalidad Web Services compatible con el emisor. Confirmá el nombre actual de la modalidad en el portal; Comprobantes en línea no demuestra esa compatibilidad.

No alteres puntos de otro sistema. Si falta uno exclusivo, prepará el alta con número libre y domicilio indicados por el usuario; resumí la operación antes de confirmar. No elijas un número sin comprobarlo ni copies el usado por otra empresa.

Registrá el mismo número en Folio, en producción, desde **Administrar puntos** y releé el listado. Guardarlo en Folio no crea ni habilita un punto en ARCA. Ante un punto archivado, revisá el estado y autorización de restauración; no dupliques el alta.

Referencia del servicio de mercado interno: [ARCA: WSFEv1](https://www.arca.gob.ar/ws/documentacion/ws-factura-electronica.asp). No uses procedimientos de exportación u homologación para este recorrido.

## 4. Aceptación y comprobación de Folio

La ayuda actual pide avisar a Folio con CUIT emisor y punto. El equipo acepta la designación y comprueba la conexión. El skill del cliente no recibe esas facultades administrativas.

Si el bridge autenticado está disponible, al terminar preguntá si quiere avisar a Folio y usá `folio_notify_setup_complete` únicamente con su confirmación. Una respuesta `pending_verification` confirma el registro del aviso, no la conexión en ARCA. No envíes además un email duplicado.

Para asistencia fuera de esta función, el usuario puede preparar por separado este borrador con sus datos revisados:

> Completé la delegación de Facturación Electrónica para mi empresa y registré el punto de venta en Folio. Solicito que revisen la aceptación y verifiquen la conexión. Adjunto el CUIT emisor y el punto que figuran en mi configuración.

No envíes sin autorización explícita. El contacto mostrado hoy es [soporte@bubbletic.com](mailto:soporte@bubbletic.com); contrastalo con la aplicación antes de usarlo.

Releé **Última comprobación** para el punto correcto en **Pasos para facturar**. **Actualizar** relee registros; no hace por sí mismo otra verificación remota. Si no hay evidencia de aceptación o conexión, dejá esa etapa pendiente. No exijas repetir la delegación solo porque no aparece verificación.

## Recuperación

| Observación | Continuación |
| --- | --- |
| Falta CUIT del prestador | Obtenerlo de Folio; avanzar solo pasos independientes. |
| No aparece representado | Revisar facultades con el titular, sin usar cuentas ajenas. |
| Relación existente | Comprobar CUIT, servicio y receptor; no duplicar o revocar. |
| Confirmación incierta | Releer estado antes de repetir; dejar pendiente si no se puede conciliar. |
| Sin comprobación en Folio | Preparar solicitud de aceptación/verificación; no simularla. |

Este recorrido no incluye primera factura, inscripción tributaria ni activación de tareas automáticas.
