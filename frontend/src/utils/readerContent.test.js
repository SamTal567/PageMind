import test from 'node:test'
import assert from 'node:assert/strict'
import {
  findFirstVisibleParagraphIndex,
  getContentBlockKey,
  getPdfMediaFrameStyle,
  resolveReadingPosition,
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

  assert.equal(resolveReadingPosition(saved, after), 3)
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

  assert.equal(resolveReadingPosition(missingHash, blocks), 3)
  assert.equal(resolveReadingPosition('2', blocks), 3)
})
