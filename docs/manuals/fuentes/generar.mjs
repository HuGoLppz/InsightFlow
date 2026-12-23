/**
 * Genera los dos PDFs de docs/manuals/ con el Chrome de Playwright.
 *
 * Solo se ejecuta si el usuario pide actualizarlos (docs/AGENTS.md §2). Desde la raíz:
 *
 *     node docs/manuals/fuentes/generar.mjs            los dos
 *     node docs/manuals/fuentes/generar.mjs manual     solo uno: manual o tecnica
 *
 * Los textos están en manual.html y tecnica.html. La referencia del código (endpoints,
 * tablas, módulos…) la saca referencia.py del último commit: haz antes el del código. Cada PDF se hace dos veces:
 * la primera dice en qué página cae cada apartado y la segunda lo escribe en el índice.
 */

import { execFileSync } from 'node:child_process'
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { createRequire } from 'node:module'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { pathToFileURL } from 'node:url'

const here = import.meta.dirname
const root = path.resolve(here, '..', '..', '..')
const { chromium } = createRequire(path.join(root, 'frontend', 'package.json'))('@playwright/test')
const DOCUMENTS = {
  manual: { file: 'InsightFlow - Manual de uso.pdf', title: 'InsightFlow: manual de uso', depth: 2 },
  tecnica: { file: 'InsightFlow - Documentacion del codigo.pdf', title: 'InsightFlow: documentación del código', depth: 3 },
}

const git = (...args) => execFileSync('git', args, { cwd: root, encoding: 'utf-8' }).trim()

function reference() {
  const python = process.env.E2E_PYTHON
    ?? path.join(root, 'backend', '.venv', process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python')
  // Del último commit, el que dice la portada, y no de la carpeta de trabajo: puede tener cambios a medias.
  const copy = mkdtempSync(path.join(tmpdir(), 'insightflow-'))
  try {
    git('archive', '--format=tar', '-o', path.join(copy, 'code.tar'), 'HEAD', 'backend', 'frontend/src', 'docs')
    execFileSync('tar', ['-xf', 'code.tar'], { cwd: copy })
    return JSON.parse(execFileSync(python, [path.join(here, 'referencia.py'), copy], { maxBuffer: 1 << 26, encoding: 'utf-8' }))
  } finally {
    rmSync(copy, { recursive: true, force: true })
  }
}

/** Pone cada {{nombre}} en su sitio; uno que no existe es un error, no un hueco. */
function fill(source, values) {
  return source.replace(/\{\{(\w+)\}\}/g, (_, name) => {
    if (typeof values[name] !== 'string') throw new Error(`Falta el valor de {{${name}}}`)
    return values[name]
  })
}

/** Numera los capítulos y apartados, hace el índice y pone el capítulo en la cabecera de sus páginas. */
function prepare({ depth, entries }) {
  const toc = document.querySelector('#indice-general')
  const rules = []
  document.querySelectorAll('section.chapter').forEach((chapter, i) => {
    const title = chapter.querySelector('h2')
    const name = title.textContent
    title.innerHTML = `<span class="number">${i + 1}</span> ${title.innerHTML}`
    // El manual va seguido; en la documentación técnica, cada capítulo empieza página.
    if (document.body.classList.contains('tecnica')) chapter.style.page = `chapter${i + 1}`
    rules.push(`@page chapter${i + 1} { @top-left { content: "${i + 1} · ${name}" } }`)
    const links = [[title, `${i + 1}`, name, 'level2']]
    let n = 0
    chapter.querySelectorAll('h3').forEach((heading) => {
      n += 1
      const text = heading.textContent
      heading.innerHTML = `<span class="number">${i + 1}.${n}</span> ${heading.innerHTML}`
      if (depth >= 3) links.push([heading, `${i + 1}.${n}`, text, 'level3'])
    })
    for (const [heading, number, text, level] of links) {
      heading.id ||= `s-${number.replace('.', '-')}`
      toc.append(link(heading.id, `<b>${number}</b> `, text, level))
    }
  })
  document.head.append(Object.assign(document.createElement('style'), { textContent: rules.join('\n') }))
  const alphabetical = document.querySelector('#indice-alfabetico')
  for (const { id, name, where } of alphabetical ? entries : []) {
    alphabetical.append(link(id, '', name, 'entry', where))
  }

  function link(id, prefix, text, level, where) {
    const a = document.createElement('a')
    a.href = `#${id}`
    a.className = level
    a.innerHTML = `<span class="text">${prefix}</span><span class="dots"></span><span class="page" data-for="${id}">000</span>`
    a.querySelector('.text').append(text)
    if (where) a.querySelector('.text').append(Object.assign(document.createElement('small'), { textContent: ` ${where}` }))
    return a
  }
}

/** En qué página está cada destino de un enlace interno, leído del propio PDF. */
function destinations(pdf) {
  const text = pdf.toString('latin1')
  const objects = new Map([...text.matchAll(/(?:^|\n)(\d+) 0 obj\s([\s\S]*?)\nendobj/g)].map((m) => [m[1], m[2]]))
  const pages = []
  const visit = (id) => {
    const body = objects.get(id)
    const kids = /\/Kids\s*\[([^\]]*)\]/.exec(body)
    if (kids) for (const kid of kids[1].matchAll(/(\d+) 0 R/g)) visit(kid[1])
    else pages.push(id)
  }
  const catalog = [...objects.values()].find((body) => /\/Type\s*\/Catalog/.test(body))
  visit(/\/Pages (\d+) 0 R/.exec(catalog)[1])
  const found = {}
  for (const m of text.matchAll(/\/([\w-]+)\s*\[(\d+) 0 R\s*\/XYZ/g)) {
    if (pages.includes(m[2])) found[m[1]] = pages.indexOf(m[2]) + 1
  }
  return { found, count: pages.length }
}

async function build(browser, name) {
  const { file, title, depth } = DOCUMENTS[name]
  const source = readFileSync(path.join(here, `${name}.html`), 'utf-8')
  const code = source.includes('{{') && name === 'tecnica' ? reference() : {}
  const html = fill(source, {
    ...code,
    fecha: new Intl.DateTimeFormat('es-ES', { dateStyle: 'long' }).format(new Date()),
    commit: git('rev-parse', '--short', 'HEAD'),
  })
  const temporary = path.join(here, `.${name}.generado.html`)
  writeFileSync(temporary, `<!doctype html><html lang="es"><head><meta charset="utf-8"><title>${title}</title>`
    + `<link rel="stylesheet" href="estilo.css"></head><body class="${name}">${html}</body></html>`)
  try {
    const page = await browser.newPage()
    await page.goto(pathToFileURL(temporary).href, { waitUntil: 'load' })
    await page.evaluate(prepare, { depth, entries: code.indice ?? [] })
    await page.evaluate(() => document.fonts.ready)
    const broken = await page.evaluate(() => [
      ...[...document.images].filter((i) => !i.naturalWidth).map((i) => i.getAttribute('src')),
      ...[...document.querySelectorAll('a[href^="#"]')].filter((a) => !document.getElementById(a.hash.slice(1))).map((a) => a.hash),
    ])
    if (broken.length) throw new Error(`Imágenes o enlaces rotos en ${name}: ${broken.join(', ')}`)
    const print = () => page.pdf({ preferCSSPageSize: true, printBackground: true, outline: true, tagged: true })
    const first = destinations(await print())
    const missing = await page.evaluate((pages) => [...document.querySelectorAll('.page')].filter((span) => {
      span.textContent = pages[span.dataset.for] ?? '?'
      return !pages[span.dataset.for]
    }).map((span) => span.dataset.for), first.found)
    if (missing.length) throw new Error(`Sin página en el índice: ${missing.join(', ')}`)
    const pdf = await print()
    const second = destinations(pdf)
    if (JSON.stringify(first.found) !== JSON.stringify(second.found)) throw new Error('El índice ha movido las páginas')
    writeFileSync(path.join(root, 'docs', 'manuals', file), pdf)
    console.log(`${file}: ${second.count} páginas, ${(pdf.length / 1024 / 1024).toFixed(1)} MB`)
    await page.close()
  } finally {
    rmSync(temporary, { force: true })
  }
}

const wanted = process.argv.slice(2)
const unknown = wanted.filter((name) => !DOCUMENTS[name])
if (unknown.length) throw new Error(`No existe «${unknown}». Usa: ${Object.keys(DOCUMENTS).join(' o ')}`)
const browser = await chromium.launch({ channel: process.env.E2E_BROWSER_CHANNEL ?? 'chrome' })
try {
  for (const name of wanted.length ? wanted : Object.keys(DOCUMENTS)) await build(browser, name)
} finally {
  await browser.close()
}
