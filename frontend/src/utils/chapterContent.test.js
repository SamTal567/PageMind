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

test('keeps every valid semantic block and exact public list metadata in source order', () => {
  const blocks = normalizeContentBlocks({
    content_blocks: [
      { type: 'heading', index: 0, para_hash: 'heading', text: 'Architecture', level: 2, source_page: 1 },
      {
        type: 'list',
        items: [
          { index: 1, para_hash: 'item-a', text: 'First', kind: 'unordered', marker: '•', level: 0, source_page: 2 },
          { index: 2, para_hash: 'item-b', text: 'Nested', kind: 'ordered', marker: '1.', level: 1, source_page: 3 },
        ],
      },
      { type: 'definition', index: 3, para_hash: 'definition', label: 'Term', text: 'Meaning', source_page: 4 },
      { type: 'quote', index: 4, para_hash: 'quote', text: 'Quoted text', source_page: 5 },
      { type: 'code', index: 5, para_hash: 'code', text: 'const value = 1\n', source_page: 6 },
      { type: 'scene_break', index: 6, para_hash: 'scene', text: '* * *', source_page: 7 },
      { type: 'paragraph', index: 7, para_hash: 'paragraph', text: 'Body text', source_page: 8 },
      { type: 'image', id: 9, source_page: 9, url: '/pdf-media/image.png', width: 800, height: 400 },
    ],
  }, 1)

  assert.deepEqual(blocks.map((block) => block.type), [
    'heading', 'list', 'definition', 'quote', 'code', 'scene_break', 'paragraph', 'image',
  ])
  assert.deepEqual(blocks[1].items, [
    { index: 1, para_hash: 'item-a', text: 'First', kind: 'unordered', marker: '•', level: 0, source_page: 2 },
    { index: 2, para_hash: 'item-b', text: 'Nested', kind: 'ordered', marker: '1.', level: 1, source_page: 3 },
  ])
})

test('falls back from malformed semantic metadata without discarding usable text', () => {
  const blocks = normalizeContentBlocks({
    content_blocks: [
      { type: 'heading', index: 2, para_hash: 'still-readable', text: 'Readable heading', level: 7, source_page: 1 },
      { type: 'quote', index: 3, para_hash: 'blank', text: '   ', source_page: 1 },
    ],
  }, 1)

  assert.deepEqual(blocks, [
    { type: 'paragraph', index: 2, para_hash: 'still-readable', text: 'Readable heading', source_page: 1 },
  ])
})

test('falls back from a malformed grouped list when the block has readable text', () => {
  const blocks = normalizeContentBlocks({
    content_blocks: [{
      type: 'list',
      index: 4,
      para_hash: 'recover',
      text: 'Readable list fallback',
      source_page: 3,
      items: [],
    }],
  }, 1)

  assert.deepEqual(blocks, [{
    type: 'paragraph',
    index: 4,
    para_hash: 'recover',
    text: 'Readable list fallback',
    source_page: 3,
  }])
})

test('ignores an unknown block type without removing adjacent paragraphs', () => {
  const blocks = normalizeContentBlocks({
    content_blocks: [
      { type: 'paragraph', index: 0, para_hash: 'before', text: 'Before' },
      { type: 'unknown' },
      { type: 'paragraph', index: 1, para_hash: 'after', text: 'After' },
    ],
  }, 1)

  assert.deepEqual(blocks.map((block) => block.para_hash), ['before', 'after'])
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
    { type: 'image', id: 3, source_page: 0, url: '/pdf-media/invalid-page.png', width: 400, height: 300 },
    { type: 'paragraph', index: 0, para_hash: 'kept', text: 'Keep me' },
  ] }, 1)
  assert.deepEqual(blocks.map((block) => block.para_hash), ['kept'])
})
