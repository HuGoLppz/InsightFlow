# Página de presentación

Lo que ve en la dirección principal (`/`) quien no ha entrado: qué es InsightFlow, qué contesta y cómo pedir una demo. Las decisiones están en `DECISIONS.md`, T53. Esta guía explica cómo cambiarla.

## Cómo está hecha

Todo está en `frontend/src/landing/`, y no depende de las pantallas de la aplicación: no llama a la API ni usa sus estilos. De fuera solo toma cinco cosas:

- los colores, la letra, los radios y los botones de `app.css`;
- el logo (`BrandMark`);
- el selector de opciones (`SegmentedField`);
- un icono (`icons.tsx`);
- los enlaces del router, para ir a `/entrar`.

La aplicación, a su vez, solo la conoce por una línea de `Root.tsx`. Se carga aparte: quien viene a verla no se descarga la aplicación, ni al revés.

| Archivo | Qué contiene |
|---|---|
| `content.ts` | Todos los textos, las preguntas, los roles, las dudas y los archivos de ejemplo |
| `LandingPage.tsx` | El orden de las secciones |
| `landing.css` | Las medidas de la página (`--lp-*`) y las piezas comunes (`lp-…`) |
| `sections/` | Una sección por archivo, con su hoja de estilos al lado |
| `ProductShot.tsx` | Elige la imagen según el tamaño y el modo claro u oscuro |
| `MainAction.tsx` | El botón principal: probarlo, pedir una demo o entrar |
| `images/` | Las pantallas de la aplicación. Se generan, no se editan |

## Qué se toca para cada cambio

| Para | Dónde |
|---|---|
| Cambiar un texto, una pregunta o una duda | `content.ts`, y su traducción en `frontend/src/i18n/en/landing.json` y `fr/landing.json` (D119): la clave es el texto en español, así que al cambiarlo hay que cambiar también la clave. `npm run i18n` avisa de lo que falte. Las listas que pasan por `options` no llevan `as const`: el comprobador no vería sus textos |
| Cambiar las dudas de «Ayuda» (`/ayuda`, D98), que no son las de la presentación | `frontend/src/features/help/content.ts` |
| Cambiar lo que se cuenta sin pantallas («Y cuando quieras saber más») | `extras`, en `content.ts`; su diseño, `sections/Extras.*` |
| Mover, quitar o añadir una sección | La lista de `LandingPage.tsx` |
| Dar más aire, o cambiar el ancho o el tamaño de los títulos | Las variables `--lp-*`, al principio de `landing.css` |
| Rediseñar una sección | Su `.tsx` y su `.css`, en `sections/` |
| Cambiar un color | `app.css`. Cambia también la aplicación, y así las dos siguen iguales |
| Poner al día las pantallas | `npm run demo:capturas`, desde `frontend/` |
| Añadir una pantalla | `demo/portada.ts` (qué se captura) y `ShotName`, en `ProductShot.tsx` |
| El correo al que se pide la demo | `VITE_CONTACT_EMAIL`, en `.env` |

## Sustituirla por otro diseño

Se puede rehacer entera sin tocar la aplicación:

1. Se crea el componente nuevo; por ejemplo, en `src/landing-v2/`.
2. Se cambia la línea de `Root.tsx` que carga `LandingPage`.
3. Se borra `src/landing/` cuando ya no haga falta.

`content.ts` y las imágenes sirven para cualquier diseño: están separados de cómo se ven. Los tests de `LandingPage.test.tsx` buscan por el texto y por la función de cada cosa, no por sus clases, así que avisan si el diseño nuevo pierde un botón o un enlace. En `e2e/landing.spec.ts` hay dos nombres que sí dependen del diseño: `#analisis` y `.lp-hero-shot`.

## Con el registro abierto

Si la instalación deja crear cuentas (`SIGNUP_ENABLED`, D94), el botón principal es «Pruébalo 30 días» y lleva a `/crear-cuenta`, aunque haya correo de contacto. También cambian el cierre y las últimas dudas: sus textos están en `signup`, en `content.ts`. La página no llama a la API: `Root.tsx` lo pregunta y se lo pasa en `signupOpen`. Mientras no se sabe, o si la API no responde, se ve como si estuviera cerrado.

## El correo de contacto

Sin `VITE_CONTACT_EMAIL`, el botón principal es «Entrar». Para pedir demos, en el `.env` de la raíz:

```
VITE_CONTACT_EMAIL=hola@tu-dominio.example
```

- Hay que volver a arrancar `npm run dev`, o a compilar.
- **Queda a la vista de cualquiera que abra la página,** así que conviene una dirección pensada para eso.
- Solo las variables que empiezan por `VITE_` llegan a la página. Las demás del `.env` no salen de ahí.

## Qué se puede decir

- Solo lo que la aplicación hace hoy. Si cambia una función, se revisa su texto en `content.ts`.
- Nada de clientes, opiniones, cifras ni precios inventados.
- Las pantallas usan Online Retail, un conjunto de datos público. Su licencia (CC BY 4.0) obliga a citarlo: la cita está en el pie y no se quita mientras se usen.
