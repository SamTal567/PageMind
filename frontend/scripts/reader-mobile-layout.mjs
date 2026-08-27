import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { existsSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs'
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
          .intrinsic-header-content { flex: 0 0 674px; height: 1px; }
          #media { width: 100%; height: 100px; }
        </style>
      </head>
      <body>
        <div class="layout" id="layout">
          <div class="readerArea" id="reader">
            <header class="topBar"><div class="intrinsic-header-content"></div></header>
            <div class="scroll"><article class="content"><div id="media"></div></article></div>
          </div>
        </div>
        <pre id="metrics"></pre>
        <script>
          const layout = document.querySelector('#layout').getBoundingClientRect()
          const reader = document.querySelector('#reader').getBoundingClientRect()
          const media = document.querySelector('#media').getBoundingClientRect()
          const metrics = document.querySelector('#metrics')
          metrics.dataset.layoutWidth = layout.width
          metrics.dataset.readerWidth = reader.width
          metrics.dataset.mediaRight = media.right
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
  const readerWidth = readMetric('reader-width')
  const mediaRight = readMetric('media-right')

  assert.ok(
    readerWidth <= layoutWidth,
    `reader width ${readerWidth} exceeds ${layoutWidth}px viewport`,
  )
  assert.ok(
    mediaRight <= layoutWidth,
    `media right edge ${mediaRight} exceeds ${layoutWidth}px viewport`,
  )
  console.log('ok - reader flex pane shrinks within a mobile viewport despite a wide header')
} finally {
  rmSync(fixtureDir, { recursive: true, force: true })
}
