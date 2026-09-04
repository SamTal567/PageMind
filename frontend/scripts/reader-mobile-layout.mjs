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

const readerCssPath = fileURLToPath(
  new URL('../src/components/Reader/Reader.module.css', import.meta.url),
)
const structuredCssPath = fileURLToPath(
  new URL('../src/components/Reader/StructuredTextBlock.module.css', import.meta.url),
)
const readerUtilsPath = fileURLToPath(
  new URL('../src/utils/readerContent.js', import.meta.url),
)
const readerUtilsSource = readFileSync(readerUtilsPath, 'utf8').replaceAll('export function', 'function')
const fixtureDir = mkdtempSync(path.join(tmpdir(), 'pagemind-reader-layout-'))

const readNumberMetric = (output, name) => Number(
  output.match(new RegExp(`data-${name}="([^"]+)"`))?.[1],
)

function runViewport(width, height) {
  const fixturePath = path.join(fixtureDir, `index-${width}x${height}.html`)
  const profilePath = path.join(fixtureDir, `profile-${width}x${height}`)

  writeFileSync(fixturePath, `<!doctype html>
    <html>
      <head>
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <link rel="stylesheet" href="${pathToFileURL(readerCssPath).href}">
        <link rel="stylesheet" href="${pathToFileURL(structuredCssPath).href}">
        <style>
          :root {
            --pm-color-bg: #fff;
            --pm-color-bg-secondary: #f5f5f5;
            --pm-color-border: #ccc;
            --pm-color-text-primary: #111;
            --pm-color-text-secondary: #444;
            --pm-font-display: Georgia, serif;
            --pm-header-height: 48px;
            --pm-radius-md: 8px;
          }
          * { box-sizing: border-box; }
          html, body { width: 100%; height: 100%; margin: 0; }
          #fixture-shell { width: ${width}px; height: ${height}px; overflow: hidden; }
          .intrinsic-header-content { flex: 0 0 674px; height: 1px; }
          #media { width: 100%; height: 100px; }
        </style>
      </head>
      <body>
        <div id="fixture-shell">
          <div class="layout" id="layout">
            <div class="readerArea" id="reader">
              <header class="topBar"><div class="intrinsic-header-content"></div></header>
              <div class="scroll">
                <article class="content">
                  <div id="media"></div>
                  <h2 class="heading">AI Models: The Landscape for Code Generation</h2>
                  <div class="listGroup">
                    <ul class="list" id="semantic-list">
                      <li class="listItem">Model categories
                        <ul class="list"><li class="listItem">Speed optimized</li></ul>
                      </li>
                      <li class="listItem">Reasoning optimized</li>
                    </ul>
                  </div>
                  <dl class="definition">
                    <dt class="definitionTerm">Speed optimized</dt>
                    <dd class="definitionDescription"><p>Fast feedback for bounded coding tasks.</p></dd>
                  </dl>
                  <blockquote class="quote">Choose the smallest model that can solve the task reliably.</blockquote>
                  <div id="code-container">
                    <pre class="code" id="code"><code>const deliberatelyLongIdentifierForHorizontalScrolling = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz';</code></pre>
                  </div>
                </article>
              </div>
            </div>
          </div>
        </div>
        <pre id="metrics"></pre>
        <script>
          ${readerUtilsSource}
          const fixtureShell = document.querySelector('#fixture-shell').getBoundingClientRect()
          const reader = document.querySelector('#reader').getBoundingClientRect()
          const code = document.querySelector('#code').getBoundingClientRect()
          const codeContainer = document.querySelector('#code-container').getBoundingClientRect()
          const list = document.querySelector('#semantic-list')
          const metrics = document.querySelector('#metrics')
          metrics.dataset.fixtureShellWidth = fixtureShell.width
          metrics.dataset.fixtureShellHeight = fixtureShell.height
          metrics.dataset.shellRight = fixtureShell.right
          metrics.dataset.readerRight = reader.right
          metrics.dataset.codeRight = code.right
          metrics.dataset.codeContainerRight = codeContainer.right
          metrics.dataset.codeClientWidth = document.querySelector('#code').clientWidth
          metrics.dataset.codeScrollWidth = document.querySelector('#code').scrollWidth
          metrics.dataset.codeOverflowX = getComputedStyle(document.querySelector('#code')).overflowX
          metrics.dataset.listStyleType = getComputedStyle(list).listStyleType

          const progressKey = 'pm_scroll_browser_gate_${width}_${height}'
          const reloadKey = 'pm_scroll_browser_gate_reloads_${width}_${height}'
          const restoreKey = 'pm_scroll_browser_gate_first_restore_${width}_${height}'
          const reloadCount = Number(sessionStorage.getItem(reloadKey) || '0')
          const savedListChild = {
            type: 'list_item',
            index: 2,
            para_hash: 'saved-list-child',
            text: 'Reasoning optimized',
          }
          const initialBlocks = [
            { type: 'paragraph', index: 0, para_hash: 'opening' },
            { type: 'image', id: 1 },
            {
              type: 'list',
              items: [
                { type: 'list_item', index: 1, para_hash: 'first-list-child' },
                savedListChild,
              ],
            },
          ]
          const shiftedBlocks = [
            { type: 'paragraph', index: 0, para_hash: 'opening' },
            { type: 'image', id: 1 },
            { type: 'table', id: 2 },
            {
              type: 'list',
              items: [
                { type: 'list_item', index: 1, para_hash: 'first-list-child' },
                savedListChild,
              ],
            },
          ]

          if (reloadCount === 0) {
            localStorage.setItem(progressKey, serializeReadingPosition(savedListChild, 2))
            sessionStorage.setItem(reloadKey, '1')
            location.reload()
          } else {
            const restoredPosition = resolveReadingPosition(localStorage.getItem(progressKey), shiftedBlocks)
            if (reloadCount === 1) {
              localStorage.setItem(restoreKey, JSON.stringify(restoredPosition))
              sessionStorage.setItem(reloadKey, '2')
              location.reload()
            } else {
              const firstRestore = JSON.parse(localStorage.getItem(restoreKey))
              metrics.dataset.reloadCount = reloadCount
              metrics.dataset.firstRestoreBlock = firstRestore.blockIndex
              metrics.dataset.firstRestoreChildHash = firstRestore.childHash
              metrics.dataset.secondRestoreBlock = restoredPosition.blockIndex
              metrics.dataset.secondRestoreChildHash = restoredPosition.childHash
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
    `--user-data-dir=${profilePath}`,
    `--window-size=${width},${height}`,
    '--dump-dom',
    pathToFileURL(fixturePath).href,
  ], { encoding: 'utf8', timeout: 30000 })

  const fixtureShellWidth = readNumberMetric(output, 'fixture-shell-width')
  const fixtureShellHeight = readNumberMetric(output, 'fixture-shell-height')
  const shellRight = readNumberMetric(output, 'shell-right')
  const readerRight = readNumberMetric(output, 'reader-right')
  const codeRight = readNumberMetric(output, 'code-right')
  const codeContainerRight = readNumberMetric(output, 'code-container-right')
  const codeClientWidth = readNumberMetric(output, 'code-client-width')
  const codeScrollWidth = readNumberMetric(output, 'code-scroll-width')
  const codeOverflowX = output.match(/data-code-overflow-x="([^"]+)"/)?.[1]
  const listStyleType = output.match(/data-list-style-type="([^"]+)"/)?.[1]
  const reloadCount = readNumberMetric(output, 'reload-count')
  const firstRestoreBlock = readNumberMetric(output, 'first-restore-block')
  const firstRestoreChildHash = output.match(/data-first-restore-child-hash="([^"]+)"/)?.[1]
  const secondRestoreBlock = readNumberMetric(output, 'second-restore-block')
  const secondRestoreChildHash = output.match(/data-second-restore-child-hash="([^"]+)"/)?.[1]
  const savedHash = output.match(/data-saved-hash="([^"]+)"/)?.[1]

  assert.equal(fixtureShellWidth, width, `fixture shell must measure exactly ${width}px wide`)
  assert.equal(fixtureShellHeight, height, `fixture shell must measure exactly ${height}px high`)
  assert.ok(
    readerRight <= shellRight,
    `reader right edge ${readerRight} exceeds shell right edge ${shellRight}`,
  )
  assert.ok(
    codeRight <= codeContainerRight,
    `code right edge ${codeRight} exceeds container right edge ${codeContainerRight}`,
  )
  assert.equal(listStyleType === 'none', false, 'semantic list marker must remain visible')
  assert.equal(codeOverflowX, 'auto', 'long code overflow must use a horizontal scroller')
  assert.ok(
    codeScrollWidth > codeClientWidth,
    `long code line must overflow its scroller (${codeScrollWidth} <= ${codeClientWidth})`,
  )
  assert.equal(reloadCount, 2, 'progress fixture must complete two real browser reloads')
  assert.equal(firstRestoreBlock, 3, 'first reload must restore the shifted grouped list')
  assert.equal(firstRestoreChildHash, 'saved-list-child')
  assert.equal(secondRestoreBlock, 3, 'second reload must restore the shifted grouped list')
  assert.equal(secondRestoreChildHash, 'saved-list-child')
  assert.equal(savedHash, 'saved-list-child')

  console.log(
    `ok - ${width}x${height}: reader ${readerRight}/${shellRight}, code ${codeRight}/${codeContainerRight}, `
      + `code scroll ${codeClientWidth}/${codeScrollWidth}, list ${listStyleType}, two reloads`,
  )
}

try {
  runViewport(390, 844)
  runViewport(820, 1180)
} finally {
  rmSync(fixtureDir, { recursive: true, force: true })
}
