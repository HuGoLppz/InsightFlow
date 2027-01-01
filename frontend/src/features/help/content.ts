/**
 * Las dudas frecuentes de «Ayuda» (D98). Para cambiar una respuesta basta con este archivo.
 *
 * Cada respuesta sale de lo que decide la aplicación (docs/DECISIONS.md) o de lo que hace el
 * código, nunca de memoria. El número de la decisión va en un comentario encima de cada duda,
 * y nunca en el texto que lee el usuario. Si una duda deja de ser cierta, se quita.
 *
 * Respuestas de 1 a 4 frases, en español de España, tuteando y sin jerga. Al cambiar un texto,
 * cambia también su traducción en `src/i18n/en/help.json` y `fr/help.json` (D119).
 */

import { options } from '../../i18n'

export type HelpItem = { question: string, answer: string }
export type HelpGroup = { title: string, items: HelpItem[] }

export const helpGroups: HelpGroup[] = options([
  {
    title: 'Importar ventas',
    items: options([
      // D92
      {
        question: '¿Puedo probar la aplicación sin subir mis ventas?',
        answer: 'Sí: en «Elige una empresa» o en «Hoy», si aún no hay ventas, pulsa «Ver una empresa de ejemplo». Sus ventas son inventadas, no se puede importar en ella y la borras al momento cuando quieras.',
      },
      // D16 (límites) y IMPORT_FORMAT.md §2.1
      {
        question: '¿Qué archivos puedo subir y cuánto pueden pesar?',
        answer: 'Puedes subir archivos CSV y Excel (.xlsx). Cada archivo puede pesar hasta 50 MB y tener hasta 1.000.000 de filas.',
      },
      // IMPORT_FORMAT.md §1.1, §1.4, §2.2 y §2.5 (D10, D11)
      {
        question: '¿Qué columnas son obligatorias?',
        answer: 'Como mínimo, la fecha y el importe de cada venta; si el archivo trae cantidad y precio en vez de importe, también sirve. La moneda puede venir en el archivo o indicarse en el perfil. Una fila sin fecha válida da error y no se importa.',
      },
      // D4 (duplicados) y el mensaje de FileAlreadyImported
      {
        question: '¿Qué pasa si subo el mismo archivo dos veces?',
        answer: 'InsightFlow lo reconoce y te dice cuándo y cómo se importó antes. Solo se vuelve a importar si lo confirmas.',
      },
      // D69
      {
        question: '¿Y si el archivo repite días que ya había importado?',
        answer: 'Al revisar la carga te dice cuántas líneas ya están en otra carga confirmada, y puedes confirmar solo las nuevas. Así puedes subir siempre el mes entero sin contar nada dos veces.',
      },
      // D141
      {
        question: '¿Puedo conectar mi tienda de WooCommerce o Shopify?',
        answer: 'Sí, en «Ajustes», en «Tienda de internet», con una clave de solo lectura que creas en tu tienda. Los pedidos llegan una vez al día y los primeros los confirmas tú. Shopify solo da los de los últimos 60 días: los anteriores, impórtalos con un archivo.',
      },
      // D102
      {
        question: '¿Cómo cargo las existencias (stock)?',
        answer: 'En «Productos», abre «Existencias» y sube un archivo con el código de cada producto y sus unidades. Va aparte del archivo de ventas. Con él verás qué está agotado, qué se acaba, qué conviene pedir y qué lleva tiempo parado.',
      },
      // D18 (qué se borra al revertir), D20 (pendiente de confirmar), D19 y D48 (quién puede)
      {
        question: '¿Cómo deshago una importación?',
        answer: 'En «Cargas», abre la carga y pulsa «Revertir la carga»: se borran sus ventas y su archivo original, y la carga queda marcada como revertida. Si todavía no la has confirmado, puedes descartarla. Solo el propietario y los administradores pueden revertir una carga.',
      },
    ], 'question', 'answer'),
  },
  {
    title: 'Entender las cifras',
    items: options([
      // D1 (ventas netas) y D10 (impuestos)
      {
        question: '¿Qué son las ventas netas? ¿Llevan impuestos?',
        answer: 'Son tus ventas menos las anulaciones, las devoluciones y los descuentos. Los envíos, las comisiones y los ajustes se muestran aparte y no cuentan como ventas. Los importes se guardan sin impuestos cuando el archivo lo indica; si no lo dice, el resumen de la carga lo avisa.',
      },
      // D101 (impuestos)
      {
        question: '¿Sirve la pantalla «Impuestos» para hacer la declaración?',
        answer: 'Es una ayuda para tu gestoría, no una declaración. Suma tus ventas por mes o trimestre, país y tipo de impuesto, y se puede descargar o imprimir. El tipo es el que trae tu archivo o el que indicas en el perfil: si no se sabe, sale como «Sin tipo», y las ventas sin impuesto van aparte.',
      },
      // D112
      {
        question: '¿Cómo se calcula la estimación de los próximos meses?',
        answer: 'Parte de las ventas del mismo mes del año anterior y las corrige con el crecimiento reciente. Hacen falta 24 meses completos. Siempre va con un margen, sacado de cuánto se habría equivocado en el pasado, y no se suma a tus ventas ni a tus objetivos.',
      },
      // D24, regla 7
      {
        question: '¿Por qué no se suman monedas distintas?',
        answer: 'InsightFlow nunca suma importes de monedas distintas. Cada cifra aparece separada por moneda.',
      },
      // D1, D20, D41 (lo que cuenta en cada cifra)
      {
        question: '¿Por qué mi total no coincide con el de mi programa?',
        answer: 'Las ventas netas restan las devoluciones, las anulaciones y los descuentos, y dejan fuera los envíos, las comisiones y los ajustes. Solo cuentan las cargas confirmadas, y un pedido pendiente no es una venta. En «Hoy», «De dónde salen estos datos» tiene un enlace para cuadrar tu total y ver cada diferencia con su importe.',
      },
      // D123
      {
        question: '¿Por qué no se pueden sumar las filas de «Promociones»?',
        answer: 'Cada fila cuenta las ventas netas de los pedidos enteros en los que se usó ese cupón o promoción. Un pedido con dos está en las dos filas. Encima de la tabla tienes el total, con cada pedido contado una vez. No dice cuánto habrías vendido sin la promoción.',
      },
      // D124
      {
        question: '¿Cómo veo las ventas por talla y color?',
        answer: 'En «Productos», elige «Modelos» y abre uno. Tu archivo tiene que traer el modelo en una columna, y la talla o el color en otras: InsightFlow no los saca del nombre del producto. Para las cargas ya hechas, revierte la carga y vuelve a importar el archivo indicando esas columnas.',
      },
      // D79 (margen y cobertura)
      {
        question: '¿Por qué no veo el margen?',
        answer: 'El margen solo sale si al menos la mitad de tus ventas netas del periodo trae su coste. Las cargas ya importadas no tienen coste: para tenerlo, revierte la carga y vuelve a importar el archivo con un perfil que lo lea. Junto al margen siempre aparece qué parte de las ventas tiene coste.',
      },
      // D80 (tienda, canal y vendedor) D105 (proveedor y marca) y D106 (forma de pago)
      {
        question: '¿Por qué no salen las tiendas, las marcas o las formas de pago?',
        answer: 'La sección «Tiendas, marcas y pagos» aparece solo cuando tus ventas traen alguno de esos datos, y enseña los que haya. Las ventas sin el dato van aparte, como «Sin tienda» o «Sin marca», y nunca se reparten entre las demás.',
      },
    ], 'question', 'answer'),
  },
  {
    title: 'Clientes y productos',
    items: options([
      // D31 y D32 (segmentos), D28 (RFM) y D30
      {
        question: '¿Qué son los grupos de clientes?',
        answer: 'Son cuatro grupos de clientes parecidos entre sí, según cuándo compraron, cuántas veces y cuánto gastaron. El nombre de cada uno dice en qué se distingue de todos los demás. La línea entre un grupo y otro no es exacta: tómalos como una orientación. Hacen falta al menos 5 clientes para verlos.',
      },
      // D76 (clientes que se están perdiendo)
      {
        question: '¿Qué es un cliente que se está perdiendo?',
        answer: 'Es quien ha comprado en al menos 3 días distintos y lleva más del doble de sus días habituales entre compras sin volver, entre 30 días y un año. La lista va de mayor a menor gasto de sus últimos 12 meses.',
      },
      // D28 y IMPORT_FORMAT.md §2.4
      {
        question: '¿Por qué algunas compras no aparecen en los análisis de clientes?',
        answer: 'Un cliente se reconoce por el identificador que trae tu archivo, e InsightFlow no inventa ninguno. Las ventas sin ese identificador cuentan en «Hoy» y en los productos, pero no entran en los análisis por cliente, como los grupos.',
      },
    ], 'question', 'answer'),
  },
  {
    title: 'Cuenta y equipo',
    items: options([
      // D117
      {
        question: '¿Cómo la instalo en el móvil?',
        answer: 'En Android, abre InsightFlow en Chrome, toca el menú de los tres puntos y elige «Instalar aplicación» o «Añadir a pantalla de inicio». En iPhone, ábrela en Safari, toca el botón de compartir y elige «Añadir a pantalla de inicio». Sin conexión no enseña cifras, porque no las guarda en el teléfono.',
      },
      // D19 (permisos por rol), D45, D48, D49 y D72 (exportar)
      {
        question: '¿Quién puede ver e importar mis datos?',
        answer: 'El propietario y el administrador ven los datos, importan, revierten cargas y gestionan los perfiles. El analista ve los datos y puede importar solo si el propietario lo permite en «Miembros». El lector solo consulta en pantalla y no puede exportar. Solo el propietario invita y gestiona a las personas.',
      },
      // D44 y D59 (invitación por correo)
      {
        question: '¿Cómo invito a alguien?',
        answer: 'En «Miembros», el propietario escribe el correo y el rol. Se envía un correo con un enlace que caduca a los 7 días y sirve una sola vez. Si la aplicación no puede enviar correos, el enlace aparece en pantalla para que lo entregues tú.',
      },
      // D95 (verificación en dos pasos)
      {
        question: '¿Cómo activo la verificación en dos pasos?',
        answer: 'En el menú de tu sesión, pulsa «Verificación en dos pasos», junto a «Cambiar contraseña». Si no sale, esta instalación no la ofrece. Desde entonces, al entrar te pedirá también un código de una aplicación del móvil. Al activarla te dará 10 códigos de recuperación, que solo se enseñan una vez: guárdalos.',
      },
      // D94 (prueba de 30 días)
      {
        question: '¿Qué pasa cuando acaba el periodo de prueba?',
        answer: 'La empresa pasa a solo consulta: puedes ver los datos y descargarlos, según tu papel, pero no importar, confirmar, crear perfiles ni crear empresas. La prueba dura 30 días desde que confirmas tu cuenta.',
      },
    ], 'question', 'answer'),
  },
  {
    title: 'Privacidad y tus datos',
    items: options([
      // D115
      {
        question: '¿Qué se comparte al compararme con otras tiendas?',
        answer: 'Nada si no lo activas. Si el propietario lo activa en «Ajustes», cuatro cifras de tu tienda (importe medio, repetición, devoluciones y crecimiento) ayudan a calcular las de tu sector, sin nombres ni ventas totales. Un grupo solo se enseña si hay 10 tiendas o más.',
      },
      // D61 (borrar una empresa) y D65 (copias de seguridad)
      {
        question: '¿Cómo borro una empresa y cuándo desaparecen sus datos?',
        answer: 'Lo hace un propietario con su contraseña, escribiendo el nombre exacto de la empresa. Al momento deja de estar disponible para todos, y durante 7 días cualquier propietario puede recuperarla desde «Elige una empresa». Pasado ese plazo se borran sus ventas, archivos, perfiles, invitaciones y miembros, y lo borrado sigue en las copias de seguridad hasta que caducan, como mucho unas cuatro semanas.',
      },
      // D62 (borrar la propia cuenta)
      {
        question: '¿Puedo borrar mi cuenta?',
        answer: 'Sí, con tu contraseña, y se borra al momento. Si eres la única propietaria de una empresa, antes tienes que nombrar a otra persona propietaria o borrar la empresa. Las cargas que hiciste se quedan en la empresa, sin tu nombre.',
      },
      // D146
      {
        question: '¿Qué hago si un cliente me pide que borre sus datos?',
        answer: 'Abre su ficha en «Clientes» y pulsa «Borrar los datos de este cliente»; solo pueden hacerlo el propietario y los administradores. Sus ventas siguen contando, sin decir de quién son. Bórralo también en tu programa o en tu tienda, o volverá con el siguiente archivo.',
      },
      // D80 (el nombre de un vendedor es un dato personal), D107 (el correo) y IMPORT_FORMAT.md §2.4
      {
        question: '¿Qué datos personales guarda InsightFlow de mis clientes y vendedores?',
        answer: 'Guarda los identificadores de cliente y los nombres de vendedor tal como vienen en tu archivo. Si al importar eliges la columna del nombre, lo enseña junto al código a quien puede entrar en la empresa. El correo no sale en las listas ni en el buscador, y solo lo descargan el propietario y los administradores. Todo se borra al revertir la carga que lo trae.',
      },
    ], 'question', 'answer'),
  },
], 'title')
