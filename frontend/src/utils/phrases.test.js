import test from 'node:test'
import assert from 'node:assert/strict'
import { addPhrase, readPhrases, recallClue, review, duePhrases, exportPhrases } from './phrases.js'

function storage(initial) {
  let raw = initial
  return { getItem: () => raw, setItem: (_, value) => { raw = value } }
}

test('Legacy phrases keep examples and use the same deck as reader saves', () => {
  const db = storage('[{"label":"Café","example":"The café closes soon."}]')
  assert.equal(addPhrase(' CAFE\u0301 ', {}, db).changed, false)
  const source = { bookId: 5, chapter: 2, context: 'Try to   break the ice before we start.' }
  assert.equal(addPhrase('break the ice', source, db).changed, true)
  assert.equal(addPhrase('  Break  the ICE ', {}, db).changed, false)
  const deck = readPhrases(db)
  assert.equal(deck.length, 2)
  assert.equal(deck[0].chapter, 2)
  assert.equal(recallClue(deck[0]), 'Try to _____ before we start.')
  assert.equal(recallClue(deck[1]), 'The _____ closes soon.')
  assert.match(exportPhrases(deck), /The café closes soon/)
})

test('An invalid deck or full storage never reports a successful save or overwrites data', () => {
  for (const raw of ['{', 'null', '{}', '[null]', '[{"label":42}]']) {
    const db = storage(raw)
    assert.ok(addPhrase('try again', {}, db).error)
    assert.equal(db.getItem(), raw)
  }
  const full = storage('[]')
  full.setItem = () => { throw Error('full') }
  assert.ok(addPhrase('hello', {}, full).error)
})

test('Clues hide repeated text and punctuation, limit excerpts and handle non-Latin scripts', () => {
  const db = storage(null)
  for (const value of ['   ', '…', undefined, 'a'.repeat(101)]) assert.ok(addPhrase(value, {}, db).error)
  addPhrase('C++', {context: 'I taught C++ before learning c++ properly.'}, db)
  assert.equal(recallClue(readPhrases(db)[0]), 'I taught _____ before learning _____ properly.')
  addPhrase('नमस्ते', {context: 'x'.repeat(400) + ' नमस्ते ' + 'a'.repeat(400)}, db)
  const [item] = readPhrases(db)
  assert.ok(item.context.length < 210)
  assert.ok(!recallClue(item).includes(item.label))
  assert.ok(!recallClue({label: '爱'}).includes('爱'))
})

test('Local reviews handle retry boundaries, longer intervals and preserve real-life usage', () => {
  const at = 1000000
  const used = review({label:'listen closely'}, 'used', '  My own example  ', at)
  assert.equal(used.due, at + 86400000)
  assert.equal(used.example, 'My own example')
  const again = review(used, 'again', used.example, at)
  assert.equal(again.lastUsed, at)
  assert.equal(again.stage, 'Used independently')
  assert.deepEqual(duePhrases([again], at + 599999), [])
  assert.deepEqual(duePhrases([again], at + 600000), [again])
  assert.equal(review(used, 'recall', '', at).due, at + 3 * 86400000)
  assert.equal(duePhrases([{label: 'legacy'}, used], at).length, 1)
})
