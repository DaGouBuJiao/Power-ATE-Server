import { createHash } from 'node:crypto'
import { readFileSync, readdirSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { build } from 'vite'

const frontend = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const mobile = path.resolve(frontend, '../android/app/src/main/assets/mobile')
const moduleId = '\0virtual:drawings-viewer-url'
const scripts = ['vendor/altium-parser.min.js', 'vendor/cfb.min.js', 'cad-cfb.js',
  'cad-sch-writer.js', 'cad-pcb-writer.js', 'cad-edit-session.js', 'cad-core.js', 'cad-3d.js', 'sheet-shapes.js',
  'sheet-charts.js', 'sheet-drawings.js', 'sheet-core.js', 'document-ui.js', 'cad-editor-ui.js', 'cad-ui.js']
const files = ['styles.css', 'cad-ui.css', 'document-ui.css', 'cad-editor-ui.css', 'cad-core.js', 'cad-ui.js', 'cad-3d.js',
  'cad-cfb.js', 'cad-sch-writer.js', 'cad-pcb-writer.js', 'cad-edit-session.js', 'cad-editor-ui.js',
  'cad-worker.js', 'cad-step-worker.js', 'cad-stl-parser.js', 'drawing-core.js', 'document-ui.js',
  'sheet-shapes.js', 'sheet-charts.js', 'sheet-drawings.js', 'sheet-core.js', 'sheet-worker.js']

function walk(folder, prefix = '') {
  return readdirSync(folder, { withFileTypes: true }).sort((a, b) => a.name.localeCompare(b.name))
    .flatMap(item => item.isDirectory() ? walk(path.join(folder, item.name), prefix + item.name + '/')
      : [{ name: prefix + item.name, source: readFileSync(path.join(folder, item.name)) }])
}

export function drawingWorkspace(html) {
  const start = html.indexOf('<section id="page-drawings"')
  const end = html.indexOf('<section id="page-settings"', start)
  if (start < 0 || end < 0) throw new Error('App drawings workspace not found')
  const dialogs = ['cad-layers', 'cad-remove-dialog'].map(id => {
    const at = html.indexOf('<dialog id="' + id + '"')
    const to = html.indexOf('</dialog>', at)
    if (at < 0 || to < 0) throw new Error('Missing drawings dialog: ' + id)
    return html.slice(at, to + 9)
  })
  return html.slice(start, end).trim().replace('class="page drawings-page"', 'class="page drawings-page active"') + dialogs.join('\n')
}

function collect() {
  return [...files.map(name => ({ name, source: readFileSync(path.join(mobile, name)) })),
    ...walk(path.join(mobile, 'vendor'), 'vendor/'),
    ...walk(path.join(mobile, 'waveform'), 'waveform/'),
    ...['cmaps', 'standard_fonts', 'wasm', 'iccs'].flatMap(name => walk(path.join(frontend, 'node_modules/pdfjs-dist', name), 'pdfjs/' + name + '/')),
    { name: 'pdfjs/LICENSE', source: readFileSync(path.join(frontend, 'node_modules/pdfjs-dist/LICENSE')) },
    { name: 'licenses/fflate-LICENSE', source: readFileSync(path.join(frontend, 'node_modules/fflate/LICENSE')) }]
}

export function drawingsPlugin() {
  let prefix, resources, command
  function initialize() {
    resources = collect()
    const hash = createHash('sha256')
    for (const item of resources) hash.update(item.name).update(item.source)
    for (const item of walk(path.join(frontend, 'src/features/drawings'))) hash.update(item.name).update(item.source)
    for (const name of ['drawings-viewer.html', 'package-lock.json']) hash.update(readFileSync(path.join(frontend, name)))
    hash.update(readFileSync(fileURLToPath(import.meta.url)))
    hash.update(readFileSync(path.join(mobile, 'index.html')))
    prefix = 'assets/drawings-' + hash.digest('hex').slice(0, 16)
  }
  function transform(html) {
    const root = '/' + prefix + '/'
    return html.replace('<!-- DRAWINGS_STYLES -->',
      ['styles.css', 'cad-ui.css', 'document-ui.css', 'cad-editor-ui.css'].map(name => `<link rel="stylesheet" href="${root}${name}">`).join('\n'))
      .replace('<!-- DRAWINGS_WORKSPACE -->', drawingWorkspace(readFileSync(path.join(mobile, 'index.html'), 'utf8')))
      .replace('<!-- DRAWINGS_SCRIPTS -->', scripts.map(name => `<script src="${root}${name}"></script>`).join('\n'))
  }
  return {
    name: 'powertest-local-drawings',
    configResolved(config) { command = config.command; initialize() },
    resolveId(id) { if (id === 'virtual:drawings-viewer-url') return moduleId },
    load(id) {
      if (id === moduleId) return `export const viewerUrl = ${JSON.stringify('/' + prefix + '/index.html')}`
    },
    transformIndexHtml: { order: 'post', handler(html, context) {
      return path.resolve(context.filename) === path.join(frontend, 'drawings-viewer.html') ? transform(html) : html
    } },
    configureServer(server) {
      server.middlewares.use((request, response, next) => {
        const relative = (request.url || '').split('?')[0].slice(prefix.length + 2)
        if (!(request.url || '').startsWith('/' + prefix + '/')) return next()
        if (relative === 'index.html') {
          server.transformIndexHtml('/drawings-viewer.html', readFileSync(path.join(frontend, 'drawings-viewer.html'), 'utf8'))
            .then(html => { response.setHeader('Content-Type', 'text/html; charset=utf-8'); response.end(html) }).catch(next)
          return
        }
        const item = resources.find(resource => resource.name === relative)
        if (!item) { response.statusCode = 404; response.end(); return }
        const ext = path.extname(relative)
        response.setHeader('Content-Type', ({ '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css', '.wasm': 'application/wasm', '.bcmap': 'application/octet-stream', '.otf': 'font/otf', '.ttf': 'font/ttf' })[ext] || 'application/octet-stream')
        response.end(item.source)
      })
    },
    async buildStart() {
      if (command !== 'build') return
      const viewer = await build({ root: frontend, configFile: false, base: '/' + prefix + '/',
        logLevel: 'warn', plugins: [{ name: 'drawings-template', transformIndexHtml: { order: 'post', handler: transform } }],
        build: { target: 'es2022', write: false, emptyOutDir: false, sourcemap: false,
          rollupOptions: { input: path.join(frontend, 'drawings-viewer.html') } } })
      for (const item of viewer.output) {
        this.emitFile({ type: 'asset', fileName: prefix + '/' + (item.fileName === 'drawings-viewer.html' ? 'index.html' : item.fileName), source: item.type === 'chunk' ? item.code : item.source })
      }
      for (const item of resources) this.emitFile({ type: 'asset', fileName: prefix + '/' + item.name, source: item.source })
    },
  }
}
