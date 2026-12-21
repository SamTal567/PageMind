export const PHRASES_KEY = 'pm_active'
export const stages = ['Understood', 'Recalled', 'Used independently']
const clean = value => value.normalize().trim().replace(/\s+/gu, ' ')
const identity = value => clean(value).toLowerCase().replace(/[’‘]/gu, "'")

export function readPhrases(storage) {
  const raw = storage.getItem(PHRASES_KEY)
  if (raw === null) return []
  const data = JSON.parse(raw)
  if (!Array.isArray(data) || !data.every(item => item && typeof item.label === 'string' &&
      clean(item.label) && (item.example == null || typeof item.example === 'string') &&
      (item.context == null || typeof item.context === 'string') &&
      (item.chapter == null || Number.isSafeInteger(item.chapter)) &&
      (item.page == null || Number.isSafeInteger(Number(item.page))) &&
      (item.due == null || Number.isFinite(new Date(item.due).getTime()) && typeof item.due === 'number') &&
      (item.streak == null || Number.isInteger(item.streak) && item.streak >= 0) &&
      (item.stage == null || stages.includes(item.stage)))) {
    throw new Error('Invalid phrase data')
  }
  return data
}

export function changePhrases(transform, storage) {
  try {
    const target = storage ?? window.localStorage
    const deck = readPhrases(target)
    const next = transform(deck)
    if (next === deck) return { changed: false }
    target.setItem(PHRASES_KEY, JSON.stringify(next))
    if (!storage) window.dispatchEvent(new Event('pagemind-phrases'))
    return { changed: true }
  } catch {
    return { error: 'Could not save. Check browser storage. Existing phrases were left intact.' }
  }
}

export function addPhrase(value, source = {}, storage) {
  const label = clean(value || '')
  if (!label || !/[\p{L}\p{N}]/u.test(label)) return { error: 'Select a word or expression.' }
  if (label.length > 100) return { error: 'Choose a shorter phrase (up to 100 characters).' }
  return changePhrases(deck => {
    if (deck.some(d => identity(d.label) === identity(label))) return deck
    const { bookId, chapter, page } = source
    const text = clean(source.context || '')
    const start = text.indexOf(label)
    // Retain a short local clue, never a full chapter or PDF page.
    const context = start < 0 ? '' : text.slice(Math.max(0, start - 96), start + label.length + 96)
    return [{ label, bookId, chapter, page, context, stage: stages[0], example: '' }, ...deck]
  }, storage)
}

export function saveMessage(result) {
  return result.error || (result.changed ? 'Saved to Practice' : 'Already saved in Practice')
}

export function recallClue(item) {
  const literal = item.label.replace(/[.*+?^${}()[\]\\]/g, '\\$&')
  const match = new RegExp(literal, 'giu')
  for (const text of [item.context, item.example]) {
    if (!text) continue
    const clue = text.replace(match, '_____')
    if (clue !== text && /[\p{L}\p{N}]/u.test(clue)) return clue
  }
  return item.label.split(/\s+/u).map(word => {
    const letters = [...word]
    return letters.length <= 1 ? '＿' : letters[0] + '·'.repeat(Math.min(letters.length - 1, 12))
  }).join(' ')
}

export function review(item, outcome, example, now = Date.now()) {
  const success = outcome !== 'again'
  const streak = success ? Math.min((item.streak || 0) + 1, 5) : 0
  const delay = [10 * 60_000, 1 * 86400000, 3 * 86400000, 7 * 86400000, 14 * 86400000, 30 * 86400000]
  const used = outcome === 'used' || item.stage === stages[2]
  return {
    ...item, example: example.trim(), streak, due: now + delay[streak],
    stage: used ? stages[2] : stages[success ? 1 : 0],
    lastUsed: outcome === 'used' ? now : item.lastUsed,
  }
}

export function duePhrases(deck, now = Date.now()) {
  return deck.filter(item => !item.due || item.due <= now)
    .sort((a, b) => (a.due || 0) - (b.due || 0))
}

export function exportPhrases(deck) {
  return ['# My phrases', ...deck.map(item => [
    '## ' + item.label, item.stage, item.example, item.context && '> ' + item.context,
  ].filter(Boolean).join('\n\n'))].join('\n\n')
}
