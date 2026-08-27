import test from 'node:test'
import assert from 'node:assert/strict'
import { normalizeContentBlocks } from './chapterContent.js'

test('uses mixed content blocks from the API', () => {
  const blocks = normalizeContentBlocks({
    content_blocks: [
      { type: 'paragraph', index: 0, para_hash: 'abc', text: 'Hello' },
      { type: 'table', id: 3, source_page: 2, url: 'http://api/media.png', width: 800, height: 400 },
    ],
  }, 1)
  assert.deepEqual(blocks.map((block) => block.type), ['paragraph', 'table'])
})

test('synthesizes paragraph blocks for an old response', () => {
  const blocks = normalizeContentBlocks({ paragraphs: [{ index: 0, para_hash: 'abc', text: 'Hello' }] }, 4)
  assert.deepEqual(blocks, [{ type: 'paragraph', index: 0, para_hash: 'abc', text: 'Hello' }])
})

test('builds stable fallback paragraphs from text', () => {
  const blocks = normalizeContentBlocks({ text_content: 'First.\n\nSecond.' }, 7)
  assert.deepEqual(blocks.map((block) => block.para_hash), ['fallback_7_0', 'fallback_7_1'])
})

test('drops malformed media blocks without dropping paragraphs', () => {
  const blocks = normalizeContentBlocks({ content_blocks: [
    { type: 'image', id: 2, url: '', width: 0, height: 0 },
    { type: 'paragraph', index: 0, para_hash: 'kept', text: 'Keep me' },
  ] }, 1)
  assert.deepEqual(blocks.map((block) => block.para_hash), ['kept'])
})
