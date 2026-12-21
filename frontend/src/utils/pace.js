export function groupWords(words, index, phrases) {
  const group=[]
  for(const word of words.slice(index,index+(phrases?3:1))){
    if(group.length && group.join(' ').length+word.length>23) break
    group.push(word)
    if(/[,.!?;:]$/.test(word))break
  }
  return group
}
export function paceAfter(wpm, verdict){
  if(/^correct\b/i.test(verdict.trim()))return Math.min(800,wpm+20)
  if(/^retry\b/i.test(verdict.trim()))return Math.max(100,wpm-30)
  return wpm
}

export function recallHistory() {
  try {
    const list = JSON.parse(localStorage.getItem('pm_bench') || '[]')
    return Array.isArray(list) ? list.filter(b => Number.isFinite(b?.wpm) && Number.isFinite(b.next)) : []
  } catch {
    return []
  }
}
