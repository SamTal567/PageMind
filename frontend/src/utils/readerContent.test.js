import test from 'node:test'
import assert from 'node:assert/strict'
import { getContentBlockKey, getPdfMediaFrameStyle } from './readerContent.js'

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
