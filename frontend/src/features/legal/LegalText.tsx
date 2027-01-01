/**
 * Política de privacidad y condiciones de uso (D147). Son un borrador que tiene que revisar quien
 * sepa de leyes: describen lo que hace la aplicación, no la situación de quien la publica.
 * Solo en español, para que haya un único texto válido: el comprobador de idiomas no mira este archivo.
 */

import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { isComplete, type Owner } from './legal'

const UPDATED = '1 de enero de 2027'

export const TITLES = { privacy: 'Política de privacidad', terms: 'Condiciones de uso' }

export function LegalText({ kind, owner }: { kind: keyof typeof TITLES, owner: Owner }) {
  return (
    <div lang="es" className="legal-text">
      <p>Actualizado el {UPDATED}.</p>
      {!isComplete(owner) && (
        <p className="notice" role="note">Borrador: faltan los datos de quien publica esta web. Todavía no vale.</p>
      )}
      {kind === 'privacy' ? <Privacy owner={owner} /> : <Terms owner={owner} />}
      <p>
        {kind === 'privacy' ? <Link to="/condiciones">{TITLES.terms}</Link> : <Link to="/privacidad">{TITLES.privacy}</Link>}
      </p>
    </div>
  )
}

const or = (value: string | null, what: string) => value ?? <mark>[falta {what}]</mark>

function Part({ title, children }: { title: string, children: ReactNode }) {
  return <section><h2>{title}</h2>{children}</section>
}

function Who({ owner }: { owner: Owner }) {
  return (
    <p>
      {or(owner.name, 'el nombre')}, con identificador fiscal {or(owner.taxId, 'el NIF')} y domicilio en{' '}
      {or(owner.address, 'la dirección')}. Correo: {or(owner.email, 'el correo')}.
    </p>
  )
}

function Privacy({ owner }: { owner: Owner }) {
  return (
    <>
      <Part title="Quién es el responsable">
        <Who owner={owner} />
        <p>
          Hay dos clases de datos. De los de tu cuenta respondemos nosotros. De los de tus clientes, que llegan en
          los archivos que importas o desde tu tienda, respondes tú: nosotros los tratamos por encargo tuyo, con las
          reglas que están en las <Link to="/condiciones">condiciones de uso</Link>.
        </p>
      </Part>
      <Part title="Qué datos de tu cuenta se guardan y para qué">
        <ul>
          <li><strong>Nombre y correo,</strong> para que puedas entrar, para decir a tu equipo quién hizo cada cosa y para enviarte lo que pidas.</li>
          <li><strong>La contraseña,</strong> transformada de modo que nadie puede leerla, tampoco nosotros.</li>
          <li><strong>Lo que haces en cada empresa</strong> (importar, confirmar, invitar…), durante 12 meses, para que sus responsables puedan comprobarlo.</li>
          <li><strong>Registros técnicos,</strong> que incluyen la dirección IP, para proteger el servicio y arreglar fallos.</li>
        </ul>
        <p>La base legal es prestarte el servicio que has pedido y, en los registros técnicos, el interés legítimo en que sea seguro.</p>
      </Part>
      <Part title="Cookies">
        <p>
          Solo hay una, y hace falta: la que mantiene tu sesión abierta. En tu navegador se guarda además cuál fue la última
          empresa que abriste y el idioma. No hay publicidad ni programas que midan lo que haces.
        </p>
      </Part>
      <Part title="Con quién se comparten">
        <p>No se venden ni se ceden. Los tratan por cuenta nuestra:</p>
        <ul>
          <li>La empresa donde está alojado el servicio: {or(owner.hosting, 'el proveedor de alojamiento y su país')}.</li>
          <li>El proveedor de correo, que recibe tu dirección y el texto de los mensajes que te enviamos.</li>
        </ul>
        <p>Si conectas tú un asistente de inteligencia artificial, le das permiso para leer las cifras que elijas: desde ese momento, lo que reciba se rige por las condiciones de su empresa.</p>
      </Part>
      <Part title="Cuánto tiempo">
        <p>
          Mientras tengas la cuenta. Al borrar una empresa hay 7 días para arrepentirse y después se borra con todas sus ventas
          y archivos. Las copias de seguridad caducan solas, en un mes más o menos.
        </p>
      </Part>
      <Part title="Tus derechos">
        <p>
          Puedes pedir ver, corregir, borrar o llevarte tus datos, y limitar u oponerte a su uso, escribiendo a {or(owner.email, 'el correo')}.
          Muchas cosas las puedes hacer tú: descargar todo en «Ajustes › Copia y borrado» y borrar tu cuenta en «Mi cuenta».
          Si crees que no lo hacemos bien, puedes reclamar ante la Agencia Española de Protección de Datos (aepd.es).
        </p>
        <p>Si eres cliente de una tienda que usa InsightFlow, dirígete a ella: es quien decide sobre tus datos.</p>
      </Part>
    </>
  )
}

function Terms({ owner }: { owner: Owner }) {
  return (
    <>
      <Part title="Quién presta el servicio"><Who owner={owner} /></Part>
      <Part title="Qué es">
        <p>
          InsightFlow analiza las ventas que importas o que llegan de tu tienda. Sus cifras dependen de esos datos y de cómo
          digas que se lean. Ayudan a decidir, pero no sustituyen a tu contabilidad ni son asesoramiento fiscal o financiero.
          Las previsiones y las propuestas de pedido son cálculos con lo vendido hasta ahora: pueden fallar.
        </p>
      </Part>
      <Part title="Tu cuenta">
        <ul>
          <li>Tienes que ser mayor de edad y usar datos ciertos.</li>
          <li>Guarda tu contraseña y las claves que crees: lo que se haga con ellas cuenta como hecho por ti.</li>
          <li>Si hay un periodo de prueba, dura 30 días. Después puedes seguir consultando y descargando, pero no importar.</li>
        </ul>
      </Part>
      <Part title="Lo que no se puede hacer">
        <ul>
          <li>Importar datos que no tengas derecho a usar, ni categorías especiales (salud, religión, ideología…).</li>
          <li>Intentar entrar en los datos de otra empresa, o sobrecargar o estropear el servicio.</li>
        </ul>
      </Part>
      <Part title="Tus datos son tuyos">
        <p>Las ventas que subes siguen siendo tuyas. Puedes descargarlas todas y borrarlas cuando quieras. Solo se usan para darte el servicio.</p>
      </Part>
      <Part title="Encargo de tratamiento de los datos de tus clientes">
        <p>Cuando lo que importas identifica a personas, tú eres el responsable y nosotros, el encargado (artículo 28 del RGPD):</p>
        <ul>
          <li><strong>Qué:</strong> códigos, nombres y correos de clientes, y sus compras, si tus archivos o tu tienda los traen.</li>
          <li><strong>Para qué:</strong> solo para analizarlos según lo que tú pidas, mientras uses el servicio.</li>
          <li><strong>Secreto y seguridad:</strong> quien pueda acceder a ellos está obligado a guardarlos en secreto. Cada empresa está separada de las demás, las conexiones van cifradas y las claves de tu tienda se guardan cifradas.</li>
          <li><strong>Otros encargados:</strong> los de la <Link to="/privacidad">política de privacidad</Link>. Si cambian, te avisaremos antes para que puedas oponerte.</li>
          <li><strong>Derechos:</strong> puedes borrar los datos de un cliente desde su ficha. Si nos escribe a nosotros, te lo pasaremos.</li>
          <li><strong>Si hay una brecha,</strong> te avisaremos sin demora, con lo que necesites para comunicarla.</li>
          <li><strong>Al terminar,</strong> puedes llevarte los datos y se borran como dice la política de privacidad.</li>
          <li><strong>Comprobaciones:</strong> te daremos la información necesaria para demostrar que esto se cumple.</li>
        </ul>
      </Part>
      <Part title="Disponibilidad y responsabilidad">
        <p>
          Procuramos que funcione siempre, pero puede haber paradas y fallos. Guarda tus archivos originales. En lo que permita
          la ley, no respondemos de las decisiones que tomes con las cifras ni de las ganancias que dejes de tener. Nada de esto
          limita los derechos que la ley te dé como consumidor.
        </p>
      </Part>
      <Part title="Cambios y final">
        <p>
          Si cambiamos estas condiciones, te avisaremos con tiempo; si no estás de acuerdo, puedes irte con tus datos. Podemos cerrar una
          cuenta que las incumpla, avisando antes salvo que haya peligro. Se aplica la ley española.
        </p>
      </Part>
    </>
  )
}
