# Seguridad · Security

## Reportar una vulnerabilidad

**No publiques los detalles** en un issue, un PR ni una discusión.

> **Canal privado pendiente de activar.** Hasta que el mantenedor lo confirme aquí, abre un
> [issue](https://github.com/CAILLOU77/ligamx-api/issues/new) titulado «Contacto de seguridad», sin
> describir el problema. El mantenedor responderá con un medio privado.

Cuando tengas el medio privado, incluye la ruta o archivo afectado, los pasos mínimos con datos ficticios, el
impacto y la versión o commit. No pruebes contra la instancia pública ni accedas a datos ajenos: reproduce el
problema en una instalación local.

## Qué se atiende

Se revisa la versión actual de `main`; el proyecto aún no publica versiones. No hay un plazo de respuesta
garantizado ni un programa de recompensas.

Son de especial interés el acceso a operaciones de escritura sin `SYNC_API_KEY`, la inyección SQL, la exposición
de credenciales y las dependencias vulnerables que afecten a este uso. Los datos incorrectos de un partido son
un error normal: usa la plantilla de errores.

## Si se filtró una clave

Revócala primero en el servicio que la emitió. Borrarla del repositorio no la elimina del historial.

## English

**Do not publish vulnerability details** in an issue, pull request or discussion. **A private channel is not active
yet.** Until the maintainer confirms one here, open an issue titled “Security contact” without describing the
problem; the maintainer will reply with a private channel. Reproduce it on a local install, never against the public
instance. Only the current `main` is supported, with no guaranteed response time or bug bounty.
