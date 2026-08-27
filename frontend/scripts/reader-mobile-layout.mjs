import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'

const defaultChromeCandidates = [
  'C:\\Program Files (x86)\\Google\\Chrome\\Application\\chrome.exe',
  'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  '/usr/bin/google-chrome',
  '/usr/bin/chromium',
  '/usr/bin/chromium-browser',
]
const chromeCandidates = process.env.CHROME_PATH
  ? [process.env.CHROME_PATH]
  : defaultChromeCandidates
const chromePath = chromeCandidates.find(existsSync)

assert.ok(
  chromePath,
  `Chrome or Chromium is required. Set CHROME_PATH or install it at a common path: ${defaultChromeCandidates.join(', ')}`,
)

const cssPath = fileURLToPath(
  new URL('../src/components/Reader/Reader.module.css', import.meta.url),
)
const readerUtilsPath = fileURLToPath(
  new URL('../src/utils/readerContent.js', import.meta.url),
)
const readerUtilsSource = readFileSync(readerUtilsPath, 'utf8').replaceAll('export function', 'function')
const fixtureDir = mkdtempSync(path.join(tmpdir(), 'pagemind-reader-layout-'))
const fixturePath = path.join(fixtureDir, 'index.html')

try {
  writeFileSync(fixturePath, `<!doctype html>
    <html>
      <head>
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <link rel="stylesheet" href="${pathToFileURL(cssPath).href}">
        <style>
          * { box-sizing: border-box; }
          html, body { width: 100%; height: 100%; margin: 0; }
          #fixture-shell { width: 390px; height: 844px; overflow: hidden; }
          .intrinsic-header-content { flex: 0 0 674px; height: 1px; }
          #media { width: 100%; height: 100px; }
        </style>
      </head>
      <body>
        <div id="fixture-shell">
          <div class="layout" id="layout">
            <div class="readerArea" id="reader">
              <header class="topBar"><div class="intrinsic-header-content"></div></header>
              <div class="scroll"><article class="content"><div id="media"></div></article></div>
            </div>
          </div>
        </div>
        <pre id="metrics"></pre>
        <script>
          ${readerUtilsSource}
          const fixtureShell = document.querySelector('#fixture-shell').getBoundingClientRect()
          const layout = document.querySelector('#layout').getBoundingClientRect()
          const reader = document.querySelector('#reader').getBoundingClientRect()
          const media = document.querySelector('#media').getBoundingClientRect()
          const metrics = document.querySelector('#metrics')
          metrics.dataset.fixtureShellWidth = fixtureShell.width
          metrics.dataset.layoutWidth = layout.width
          metrics.dataset.readerWidth = reader.width
          metrics.dataset.mediaRight = media.right

          const progressKey = 'pm_scroll_browser_gate'
          const reloadKey = 'pm_scroll_browser_gate_reloads'
          const restoreKey = 'pm_scroll_browser_gate_first_restore'
          const reloadCount = Number(sessionStorage.getItem(reloadKey) || '0')
          const initialBlocks = [
            { type: 'paragraph', index: 0, para_hash: 'opening' },
            { type: 'image', id: 1 },
            { type: 'paragraph', index: 1, para_hash: 'saved-paragraph' },
          ]
          const shiftedBlocks = [
            { type: 'paragraph', index: 0, para_hash: 'opening' },
            { type: 'image', id: 1 },
            { type: 'table', id: 2 },
            { type: 'paragraph', index: 1, para_hash: 'saved-paragraph' },
          ]

          if (reloadCount === 0) {
            localStorage.setItem(progressKey, serializeReadingPosition(initialBlocks[2], 2))
            sessionStorage.setItem(reloadKey, '1')
            location.reload()
          } else {
            const restoredIndex = resolveReadingPosition(localStorage.getItem(progressKey), shiftedBlocks)
            if (reloadCount === 1) {
              localStorage.setItem(restoreKey, String(restoredIndex))
              sessionStorage.setItem(reloadKey, '2')
              location.reload()
            } else {
              metrics.dataset.reloadCount = reloadCount
              metrics.dataset.firstRestore = localStorage.getItem(restoreKey)
              metrics.dataset.secondRestore = restoredIndex
              metrics.dataset.savedHash = JSON.parse(localStorage.getItem(progressKey)).paraHash
            }
          }
        </script>
      </body>
    </html>`, 'utf8')

  const output = execFileSync(chromePath, [
    '--headless=new',
    '--disable-gpu',
    '--no-sandbox',
    '--allow-file-access-from-files',
    '--window-size=390,844',
    '--dump-dom',
    pathToFileURL(fixturePath).href,
  ], { encoding: 'utf8', timeout: 30000 })

  const readMetric = (name) => Number(
    output.match(new RegExp(`data-${name}="([^"]+)"`))?.[1],
  )
  const layoutWidth = readMetric('layout-width')
  const fixtureShellWidth = readMetric('fixture-shell-width')
  const readerWidth = readMetric('reader-width')
  const mediaRight = readMetric('media-right')
  const reloadCount = readMetric('reload-count')
  const firstRestore = readMetric('first-restore')
  const secondRestore = readMetric('second-restore')
  const savedHash = output.match(/data-saved-hash="([^"]+)"/)?.[1]

  assert.equal(fixtureShellWidth, 390, 'fixture shell must measure exactly 390px wide')

  assert.ok(
    readerWidth <= layoutWidth,
    `reader width ${readerWidth} exceeds ${layoutWidth}px viewport`,
  )
  assert.ok(
    mediaRight <= layoutWidth,
    `media right edge ${mediaRight} exceeds ${layoutWidth}px viewport`,
  )
  assert.equal(reloadCount, 2, 'progress fixture must complete two real browser reloads')
  assert.equal(firstRestore, 3, 'first reload must restore the shifted paragraph')
  assert.equal(secondRestore, 3, 'second reload must restore the shifted paragraph')
  assert.equal(savedHash, 'saved-paragraph')
  console.log('ok - 390px reader shell contains media and stable paragraph progress survives two reloads')
} finally {
  rmSync(fixtureDir, { recursive: true, force: true })
}
