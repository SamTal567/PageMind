import test from 'node:test'
import assert from 'node:assert/strict'
import {
  buildNestedListTree,
  estimateContentBlockSize,
  findFirstVisibleParagraphIndex,
  getContentBlockKey,
  getPdfMediaFrameStyle,
  getReadingAnchors,
  readSavedChapter,
  pdfPosition,
  libraryPosition,
  resolveReadingPosition,
  saveCurrentChapter,
  serializeReadingPosition,
} from './readerContent.js'

test('caps tall media by width while preserving its stored aspect ratio', () => {
  const style = getPdfMediaFrameStyle({ width: 400, height: 800 })

  assert.deepEqual(style, {
    aspectRatio: '400 / 800',
    width: 'min(100%, 350px, 35vh)',
  })
})

test('changes a media key when its URL changes', () => {
  const first = getContentBlockKey({ type: 'image', id: 2, url: '/media/old.png' }, 4)
  const replacement = getContentBlockKey({ type: 'image', id: 2, url: '/media/new.png' }, 4)

  assert.notEqual(first, replacement)
})

test('changes a media key when its identity changes', () => {
  const first = getContentBlockKey({ type: 'table', id: 2, url: '/media/table.png' }, 4)
  const replacement = getContentBlockKey({ type: 'table', id: 3, url: '/media/table.png' }, 4)

  assert.notEqual(first, replacement)
})

test('keeps repeated paragraph hashes unique by paragraph index', () => {
  const first = getContentBlockKey({ type: 'paragraph', index: 0, para_hash: 'repeated' }, 0)
  const repeated = getContentBlockKey({ type: 'paragraph', index: 1, para_hash: 'repeated' }, 1)

  assert.notEqual(first, repeated)
})

test('keeps semantic and compound block keys stable when surrounding positions change', () => {
  const heading = { type: 'heading', index: 4, para_hash: 'heading-a' }
  const list = {
    type: 'list',
    items: [
      { index: 5, para_hash: 'item-a' },
      { index: 6, para_hash: 'item-b' },
    ],
  }

  assert.equal(getContentBlockKey(heading, 2), getContentBlockKey(heading, 8))
  assert.equal(getContentBlockKey(list, 3), getContentBlockKey(list, 9))
})

test('saves the first actually visible paragraph instead of an overscanned item', () => {
  const blocks = [
    { type: 'paragraph', index: 0, para_hash: 'above' },
    { type: 'image', id: 2 },
    { type: 'paragraph', index: 1, para_hash: 'visible' },
  ]
  const virtualItems = [
    { index: 0, start: 0, end: 100 },
    { index: 1, start: 100, end: 300 },
    { index: 2, start: 300, end: 450 },
  ]

  assert.equal(findFirstVisibleParagraphIndex(virtualItems, blocks, 250, 600), 2)
})

test('restores a stable paragraph after media shifts its block index', () => {
  const before = [
    { type: 'paragraph', index: 0, para_hash: 'first' },
    { type: 'paragraph', index: 1, para_hash: 'saved' },
  ]
  const saved = serializeReadingPosition(before[1], 1)
  const after = [
    { type: 'paragraph', index: 0, para_hash: 'first' },
    { type: 'image', id: 9 },
    { type: 'table', id: 10 },
    { type: 'paragraph', index: 1, para_hash: 'saved' },
  ]

  assert.deepEqual(resolveReadingPosition(saved, after), { blockIndex: 3, childHash: null })
})

test('uses paragraph index fallback and migrates legacy numeric block positions', () => {
  const blocks = [
    { type: 'paragraph', index: 0, para_hash: 'first' },
    { type: 'image', id: 9 },
    { type: 'paragraph', index: 1, para_hash: 'second' },
    { type: 'paragraph', index: 4, para_hash: 'replacement-hash' },
    { type: 'paragraph', index: 5, para_hash: 'last' },
  ]
  const missingHash = JSON.stringify({ version: 2, paraHash: 'gone', paraIndex: 4 })

  assert.deepEqual(resolveReadingPosition(missingHash, blocks), { blockIndex: 3, childHash: null })
  assert.deepEqual(resolveReadingPosition('2', blocks), { blockIndex: 3, childHash: null })
})

test('restores a version-2 position to the matching child inside a compound list', () => {
  const blocks = [
    { type: 'heading', index: 0, para_hash: 'heading-a', text: 'Heading', level: 2 },
    {
      type: 'list',
      items: [
        { index: 1, para_hash: 'item-a', text: 'A', kind: 'unordered', level: 0 },
        { index: 2, para_hash: 'item-b', text: 'B', kind: 'unordered', level: 1 },
      ],
    },
  ]

  assert.deepEqual(resolveReadingPosition(
    JSON.stringify({ version: 2, paraHash: 'item-b', paraIndex: 2 }),
    blocks,
  ), { blockIndex: 1, childHash: 'item-b' })
})

test('exposes list children and single-block hashes as reading anchors', () => {
  const items = [{ index: 1, para_hash: 'item-a' }, { index: 2, para_hash: 'item-b' }]

  assert.deepEqual(getReadingAnchors({ type: 'list', items }), items)
  assert.deepEqual(getReadingAnchors({ type: 'heading', para_hash: 'heading-a' }), [
    { type: 'heading', para_hash: 'heading-a' },
  ])
  assert.deepEqual(getReadingAnchors({ type: 'image', id: 3 }), [])
})

test('estimates a finite positive virtualizer size for every content block type', () => {
  const fixtures = [
    { type: 'paragraph', text: 'Body' },
    { type: 'heading', text: 'Heading', level: 2 },
    { type: 'list', items: [{ text: 'Item' }, { text: 'Nested item' }] },
    { type: 'definition', label: 'Term', text: 'Meaning' },
    { type: 'quote', text: 'Quote' },
    { type: 'code', text: 'const value = 1' },
    { type: 'scene_break', text: '* * *' },
    { type: 'image', width: 800, height: 400 },
    { type: 'table', width: 600, height: 900 },
  ]

  for (const block of fixtures) {
    const size = estimateContentBlockSize(block)
    assert.equal(Number.isFinite(size), true, `${block.type} size must be finite`)
    assert.equal(size > 0, true, `${block.type} size must be positive`)
  }
})

test('builds valid nested lists while clamping unavailable source levels', () => {
  const first = { para_hash: 'first', kind: 'unordered', level: 1 }
  const second = { para_hash: 'second', kind: 'unordered', level: 1 }
  const nested = { para_hash: 'nested', kind: 'ordered', level: 4 }
  const nestedPeer = { para_hash: 'nested-peer', kind: 'ordered', level: 4 }
  const last = { para_hash: 'last', kind: 'unordered', level: 0 }

  assert.deepEqual(buildNestedListTree([first, second, nested, nestedPeer, last]), [
    {
      kind: 'unordered',
      items: [
        { value: first, children: [] },
        {
          value: second,
          children: [{
            kind: 'ordered',
            items: [
              { value: nested, children: [] },
              { value: nestedPeer, children: [] },
            ],
          }],
        },
        { value: last, children: [] },
      ],
    },
  ])
})

test('keeps a shallower source level nested after an earlier level jump was clamped', () => {
  const root = { para_hash: 'root', kind: 'unordered', level: 0 }
  const jumped = { para_hash: 'jumped', kind: 'unordered', level: 2 }
  const shallower = { para_hash: 'shallower', kind: 'unordered', level: 1 }

  assert.deepEqual(buildNestedListTree([root, jumped, shallower]), [
    {
      kind: 'unordered',
      items: [{
        value: root,
        children: [{
          kind: 'unordered',
          items: [
            { value: jumped, children: [] },
            { value: shallower, children: [] },
          ],
        }],
      }],
    },
  ])
})

test('saves and restores the current chapter independently for each book', () => {
  const values = new Map()
  const storage = {
    getItem: (key) => values.get(key) ?? null,
    setItem: (key, value) => values.set(key, value),
  }

  saveCurrentChapter(storage, 7, 2)
  saveCurrentChapter(storage, 9, 5)

  assert.equal(readSavedChapter(storage, 7), 2)
  assert.equal(readSavedChapter(storage, 9), 5)
})

test('falls back to chapter one for invalid saved chapter values', () => {
  const values = new Map([
    ['pm_chapter_7', '0'],
    ['pm_chapter_8', 'not-a-number'],
    ['pm_chapter_9', '13'],
  ])
  const storage = { getItem: (key) => values.get(key) ?? null }

  assert.equal(readSavedChapter(storage, 7, 12), 1)
  assert.equal(readSavedChapter(storage, 8, 12), 1)
  assert.equal(readSavedChapter(storage, 9, 12), 1)
  assert.equal(readSavedChapter(storage, 10, 12), 1)
})


test('restores a repeated paragraph at the saved index even when text hashes match', () => {
  const blocks = [0, 1, 2].map(index => ({ type: 'paragraph', para_hash: 'repeat', index }))
  assert.equal(resolveReadingPosition(serializeReadingPosition(blocks[2], 2), blocks).blockIndex, 2)
  assert.equal(resolveReadingPosition(JSON.stringify({version: 2, paraHash: 'repeat'}), blocks).blockIndex, 0)
})


test('opening the first chapter does not mark a single-chapter book as read', () => {
  const book = {id: 4, progress_chapter: 1, chapters_count: 1}
  const values = {}
  const storage = {getItem: key => values[key] ?? null}
  assert.equal(libraryPosition(storage, book).ratio, 0)
  values.pm_scroll_4_1 = serializeReadingPosition({para_hash: 'p'}, 0, 0.42)
  assert.equal(libraryPosition(storage, book).ratio, 0.42)
  values.pm_pdf_resume_4 = JSON.stringify({page: 3, total: 10})
  assert.deepEqual(libraryPosition(storage, book), {label: 'PDF page 3 of 10', ratio: 0.3})
  assert.equal(libraryPosition(storage, {...book, format:'epub'}).ratio, 0.42)
  for (const bad of ['{}', 'broken', '{"page":0,"total":10}', '{"page":11,"total":10}']) {
    values.pm_pdf_resume_4 = bad
    assert.equal(pdfPosition(storage, 4), null)
  }
})
