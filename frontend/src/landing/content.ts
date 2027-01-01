/**
 * Todo lo que dice la página de presentación (T53): textos, preguntas, roles y dudas.
 *
 * Para cambiar un texto basta con este archivo, y su traducción en `src/i18n/en/landing.json` y
 * `fr/landing.json`: el texto español es la clave (D119, docs/I18N.md). El diseño está en `landing.css` y en
 * `sections/`, y el orden de las secciones, en `LandingPage.tsx`. Guía: docs/LANDING.md.
 *
 * Solo se escribe aquí lo que la aplicación hace de verdad: nada de clientes, cifras ni
 * precios inventados. Si cambia una función, se revisa su texto.
 */

import { labels, options } from '../i18n'
import type { ShotName } from './ProductShot'

export const nav = options([
  { href: '#analisis', label: 'Análisis' },
  { href: '#importar', label: 'Importar' },
  { href: '#mas', label: 'Más' },
  { href: '#equipo', label: 'Equipo' },
  { href: '#dudas', label: 'Dudas' },
], 'label')

export const hero = options([{
  title: 'Qué vendes, a quién y dónde.',
  lead: 'InsightFlow analiza las ventas de tu tienda, física u online, con el archivo CSV o Excel que ya exporta tu programa. No hay que instalar nada ni cambiar de TPV.',
  more: options([{ href: '#analisis', label: 'Ver qué analiza' }], 'label')[0],
}], 'title', 'lead')[0]

/* --- El mapa de la portada ---------------------------------------------------------------
   Las cifras son de `mapData.json`, que saca de la aplicación `npm run demo:presentacion`. Aquí
   están los nombres con los que se leen sus filas y sus columnas. */

export const map = options([{
  sample: 'Cifras de Lindera Moda, una marca inventada.',
  all: 'Todas',
  play: 'Ver el año',
  stop: 'Parar',
  pick: 'Mes',
  less: 'Menos',
  more: 'Más@@cantidad',
  /** El mes con el que se abre: uno en el que unas cosas suben y otras bajan. */
  startMonth: '10',
}], 'sample', 'all', 'play', 'stop', 'pick', 'less', 'more')[0]

export const mapNames: Readonly<Record<string, string>> = labels({
  Abrigos: 'Abrigos',
  Punto: 'Punto@@ropa',
  Calzado: 'Calzado',
  Vestidos: 'Vestidos',
  Pantalones: 'Pantalones',
  Camisas: 'Camisas',
  Accesorios: 'Accesorios',
  Camisetas: 'Camisetas',
  Mayorista: 'Mayorista',
})

/** Las tiendas que se llaman igual en los tres idiomas, más cortas que en la aplicación. */
export const storeNames: Record<string, string> = {
  'Tienda online': 'Online', // i18n: no
  'Lindera Madrid': 'Madrid', // i18n: no
  'Lindera Barcelona': 'Barcelona', // i18n: no
  'Lindera Valencia': 'Valencia', // i18n: no
}

export const demo = options([{
  label: 'Pedir una demo',
  subject: 'Demo de InsightFlow',
  body: 'Hola:\n\nMe gustaría ver una demo de InsightFlow.\n\nMi negocio:\nEl programa del que exporto las ventas (TPV, tienda online…):\n',
}], 'label', 'subject', 'body')[0]

/* --- Importar: las columnas de cada archivo y a qué campo van ------------------------- */

export type FieldId = 'date' | 'amount' | 'order' | 'product' | 'customer' | 'country' | 'status'

/** Los campos de InsightFlow, siempre los mismos, y para qué sirve cada uno. */
export const fields = options<{ id: FieldId, label: string, use: string }, 'label' | 'use'>([
  { id: 'date', label: 'Fecha', use: 'Evolución por día, semana o mes' },
  { id: 'amount', label: 'Importe', use: 'Ventas netas' },
  { id: 'order', label: 'Pedido', use: 'Pedidos e importe medio' },
  { id: 'product', label: 'Producto', use: 'Qué se vende más' },
  { id: 'customer', label: 'Cliente', use: 'Quién vuelve y quién no' },
  { id: 'country', label: 'País', use: 'Dónde vendes' },
  { id: 'status', label: 'Estado', use: 'Devoluciones y anulaciones' },
], 'label', 'use')

/** Columnas de los tres archivos de ejemplo del proyecto, en el orden en que vienen. */
export const sampleFiles: { id: string, label: string, columns: { name: string, to: FieldId[] }[] }[] = options([
  {
    id: 'tpv',
    label: 'TPV',
    columns: [
      { name: 'Ticket', to: ['order'] }, // i18n: no
      { name: 'Fecha', to: ['date'] }, // i18n: no
      { name: 'Artículo', to: ['product'] }, // i18n: no
      { name: 'Unidades', to: ['amount'] }, // i18n: no
      { name: 'PVP', to: ['amount'] }, // i18n: no
      { name: 'Descuento', to: ['amount'] }, // i18n: no
      { name: 'IVA %', to: ['amount'] }, // i18n: no
      { name: 'Estado', to: ['status'] }, // i18n: no
      { name: 'Cliente', to: ['customer'] }, // i18n: no
      { name: 'País', to: ['country'] }, // i18n: no
    ],
  },
  {
    id: 'shop',
    label: 'Tienda online',
    columns: [
      { name: 'Order ID', to: ['order'] }, // i18n: no
      { name: 'Date', to: ['date'] }, // i18n: no
      { name: 'Product', to: ['product'] }, // i18n: no
      { name: 'Qty', to: ['amount'] }, // i18n: no
      { name: 'Unit Price', to: ['amount'] }, // i18n: no
      { name: 'Customer', to: ['customer'] }, // i18n: no
      { name: 'Country', to: ['country'] }, // i18n: no
      { name: 'Status', to: ['status'] }, // i18n: no
    ],
  },
  {
    id: 'invoices',
    label: 'Facturas',
    columns: [
      // Una factura que empieza por «C» es una anulación: la misma columna da dos campos.
      { name: 'InvoiceNo', to: ['order', 'status'] }, // i18n: no
      { name: 'Description', to: ['product'] }, // i18n: no
      { name: 'Quantity', to: ['amount'] }, // i18n: no
      { name: 'InvoiceDate', to: ['date'] }, // i18n: no
      { name: 'UnitPrice', to: ['amount'] }, // i18n: no
      { name: 'CustomerID', to: ['customer'] }, // i18n: no
      { name: 'Country', to: ['country'] }, // i18n: no
    ],
  },
], 'label')

export const importing = options([{
  title: 'Cada programa exporta a su manera. Los análisis son los mismos.',
  lead: 'La primera vez dices qué es cada columna. InsightFlow lo guarda y la siguiente carga ya sabe leerla. Cambia de archivo y mira a dónde va cada una.',
  pickLabel: 'Archivo de ejemplo',
  fromLabel: 'Columnas del archivo',
  toLabel: 'En InsightFlow',
  steps: options([
    { title: 'Subes el archivo', text: 'CSV o Excel. Si el libro tiene varias hojas, eliges cuál.' },
    {
      title: 'Revisas lo que ha leído',
      text: 'Cuántas filas valen, cuáles tienen errores y por qué, y si alguna venta ya estaba en otra carga.',
    },
    {
      title: 'Confirmas, y entonces cuenta',
      text: 'Hasta ese momento no cambia ninguna cifra, y se puede revertir entera. Si lo prefieres, las cargas sin nada raro se confirman solas.',
    },
  ], 'title', 'text'),
}], 'title', 'lead', 'pickLabel', 'fromLabel', 'toLabel')[0]

/* --- Análisis: una pregunta, su respuesta y la pantalla que la da --------------------- */

type Question = { id: string, question: string, answer: string, shot: ShotName, alt: string }

export const analysis: {
  title: string
  lead: string
  questions: Question[]
} = options([{
  title: 'Preguntas que ya puedes contestar',
  lead: 'Elige una y mira la pantalla que la responde.',
  questions: options<Question, 'question' | 'answer' | 'alt'>([
    {
      id: 'hoy',
      question: '¿Cómo va el mes?',
      answer: 'Lo dice en una frase al entrar: cuánto llevas y si vas por delante de tu objetivo. Debajo, qué sube y qué baja en cada tienda, y qué mirar esta semana.',
      shot: 'hoy',
      alt: 'Pantalla «Hoy»: las ventas del mes frente a las del año anterior, el objetivo, la tabla de colores por categoría y tienda, y la lista de lo que hay que mirar.',
    },
    {
      id: 'perdidos',
      question: '¿Qué clientes están dejando de comprar?',
      answer: 'Compara cada cuánto venía cada cliente habitual con lo que lleva sin comprar. Si es más del doble, sale en la lista, empezando por los que más gastaban.',
      shot: 'perdidos',
      alt: 'Lista de clientes que se están perdiendo: cada cuánto compraban, su última compra, los días que llevan sin comprar y lo que gastaron en 12 meses.',
    },
    {
      id: 'productos',
      question: '¿Qué productos tiran de las ventas?',
      answer: 'Los ordena por ventas netas o por unidades, y dice cuánto ha cambiado cada uno. Al elegir uno ves su evolución, y puedes poner hasta cinco en el mismo gráfico.',
      shot: 'productos',
      alt: 'Lista de modelos de más a menos ventas netas y, al lado, el elegido con sus ventas, sus unidades y su evolución.',
    },
    {
      id: 'retencion',
      question: '¿Cuántos vuelven tras la primera compra?',
      answer: 'Agrupa a los clientes por el mes en que compraron por primera vez y sigue qué parte vuelve en cada uno de los meses siguientes.',
      shot: 'retencion',
      alt: 'Tabla de retención: por cada mes de primera compra, el porcentaje de clientes que volvió a comprar en los meses siguientes.',
    },
    {
      id: 'devoluciones',
      question: '¿Cuánto se devuelve y se anula?',
      answer: 'Separa las devoluciones, las anulaciones y los descuentos, y dice en qué productos se concentran.',
      shot: 'devoluciones',
      alt: 'Qué parte de lo vendido vuelve, con el importe de las devoluciones, las anulaciones y los descuentos, y su evolución.',
    },
    {
      id: 'paises',
      question: '¿En qué países se vende más?',
      answer: 'Ventas, pedidos y clientes de cada país y de cada región, con su evolución y sus productos.',
      shot: 'paises',
      alt: 'Lista de países de más a menos ventas netas, con su peso en el total, y el elegido con sus pedidos, sus clientes y su evolución.',
    },
  ], 'question', 'answer', 'alt'),
}], 'title', 'lead')[0]

/* --- Lo demás, en una frase o dos cada cosa -------------------------------------------- */

export const extras = options([{
  title: 'Y cuando quieras saber más',
  items: options([
    {
      title: 'Informes a medida',
      text: 'Agrupas las ventas por una o dos cosas, eliges las cifras y lo descargas en Excel o CSV. También puede llegarte por correo cada semana o cada mes.',
    },
    {
      title: 'Por qué cambian las ventas',
      text: 'Reparte la subida o la bajada entre el número de pedidos y el importe de cada uno, y enseña qué productos, tiendas y países pesan más en ella.',
    },
    {
      title: 'La segunda compra',
      text: 'Qué parte de los clientes nuevos vuelve a los 30, 60, 90 y 365 días, y con qué productos empezaron.',
    },
    {
      title: 'Existencias',
      text: 'Subes aparte un archivo con lo que te queda y ves qué lleva 90 días sin venderse, qué se acaba y cuánto pedir a cada proveedor.',
    },
    {
      title: 'Avisos@@en la presentación',
      text: 'Con tres meses de ventas, la aplicación avisa si caen un 20 % o más, si las devoluciones se doblan o si pasan 35 días sin datos.',
    },
    {
      title: 'Impuestos',
      text: 'Base, impuesto y total por mes o trimestre, país y tipo, para la gestoría. El tipo sale de tu archivo o de lo que indiques al importarlo. No es una declaración.',
    },
    {
      title: 'Pregunta a tu asistente de IA',
      text: 'Un asistente compatible, como Claude, puede consultar tus cifras, sin cambiar nada. Está apagado hasta que el propietario crea una clave, y lo que consulta llega a la empresa del asistente.',
    },
    {
      title: 'En tu idioma y en el móvil',
      text: 'En español, inglés o francés. Se puede instalar como un icono en el móvil, y sin conexión no enseña cifras.',
    },
  ], 'title', 'text'),
}], 'title')[0]

/* --- Equipo: quién puede hacer qué (backend/app/services/access.py) -------------------- */

export const team = options([{
  title: 'Cada persona entra con su papel',
  lead: 'Invitas con un enlace y eliges qué puede hacer cada una. Las ventas de una empresa solo las ven sus miembros, salvo que el propietario conecte un asistente de IA. Con la misma cuenta puedes llevar varias empresas.',
  roles: options([
    { name: 'Propietario', can: 'Lo decide todo: invita, cambia los papeles y puede borrar la empresa.' },
    { name: 'Administrador', can: 'Importa, revierte cargas, prepara la lectura de cada archivo y cambia los ajustes.' },
    { name: 'Analista', can: 'Consulta y descarga las tablas en Excel o CSV. Importa si el propietario lo permite.' },
    { name: 'Lector', can: 'Consulta los análisis en pantalla, sin descargar nada.' },
  ], 'name', 'can'),
}], 'title', 'lead')[0]

export const faq = options([{
  title: 'Dudas frecuentes',
  items: options([
    {
      question: '¿Se conecta con mi TPV o con mi tienda online?',
      answer: 'Con WooCommerce y con Shopify, sí: los pedidos llegan una vez al día. De los demás exportas las ventas y subes el archivo; para PrestaShop hay una plantilla que propone qué es cada columna. Y si tu programa puede dejar el archivo en una carpeta, se puede subir solo.',
    },
    {
      question: '¿Qué tiene que traer el archivo?',
      answer: 'Una fecha y un importe, o la cantidad y el precio para calcularlo. Con el pedido, el cliente, el producto, el país, la hora, la tienda o el coste se abren los demás análisis. Si falta alguno, la aplicación dice cuál no puede hacer y por qué.',
    },
    {
      question: '¿Y si subo las mismas ventas dos veces?',
      answer: 'Avisa si el archivo ya se importó, o si trae ventas que ya están en otra carga. Entonces puedes confirmar solo las nuevas.',
    },
    {
      question: '¿Suma ventas en monedas distintas?',
      answer: 'No. Cada moneda se analiza por separado, para no dar un total que no existe.',
    },
    {
      question: '¿Puedo borrar mis datos?',
      answer: 'Sí, y descargarlos antes. El propietario puede borrar la empresa cuando quiera. Hay siete días para recuperarla; después se eliminan sus ventas y sus archivos.',
    },
  ], 'question', 'answer'),
  /** Mientras el registro está cerrado, la última; con él abierto van las de `signup`. */
  withoutSignup: options([{
    question: '¿Cómo consigo una cuenta?',
    answer: 'Con la invitación de una empresa que ya use InsightFlow, o pidiéndola. No hay registro abierto.',
  }], 'question', 'answer')[0],
}], 'title')[0]

/** Con el registro abierto (SIGNUP_ENABLED, D94): el botón principal y lo que cambia con él. */
export const signup = options([{
  label: 'Pruébalo 30 días',
  closing: options([{ title: 'Míralo con tus propias ventas', lead: 'Crea tu cuenta y sube tu primer archivo.' }], 'title', 'lead')[0],
  faq: options([
    {
      question: '¿Cómo consigo una cuenta?',
      answer: 'Créala aquí con tu correo y confírmala con el enlace que te llega. Si alguien te ha invitado a su empresa, usa el enlace de la invitación.',
    },
    {
      question: '¿Qué pasa cuando acaban los 30 días?',
      answer: 'Sigues viendo los análisis y descargándolos, pero ya no puedes importar más ventas. Tus datos no se borran, y puedes borrarlos tú cuando quieras.',
    },
  ], 'question', 'answer'),
}], 'label')[0]

export const closing = options([{
  title: 'Míralo con tus propias ventas',
  lead: 'Escríbenos y dinos con qué programa vendes.',
  /** Mientras no hay correo de contacto (VITE_CONTACT_EMAIL). */
  withoutContact: options([{ title: '¿Ya tienes cuenta?', lead: 'Entra y sube tu primer archivo de ventas.' }], 'title', 'lead')[0],
}], 'title', 'lead')[0]

/** El enlace de «Ayuda» del pie (las dudas y el contacto están en `/ayuda`, D98). */
export const help = options([{ label: 'Ayuda y contacto', href: '/ayuda' }], 'label')[0]

/** De quién son las cifras de las pantallas: no es un cliente. */
export const credit = options([{
  text: 'El mapa y las pantallas son de la aplicación, con los datos de Lindera Moda, una marca inventada para enseñarla.',
}], 'text')[0]
