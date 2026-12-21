import { useState, useEffect, useRef } from 'react'
import client from '../../api/client'
import { useRsvpStore } from '../../store'
import { addPhrase, saveMessage } from '../../utils/phrases'
import { paceAfter, recallHistory } from '../../utils/pace'

export default function Practice(){
  const {words,currentWordIndex:i,pause,wpm,setWpm,setWordIndex,phrases,togglePhrases}=useRsvpStore()
  const [question,setQuestion]=useState('')
  const [answer,setAnswer]=useState('')
  const [status,setStatus]=useState('')
  const [busy,setBusy]=useState(false)
  const [speaking,setSpeaking]=useState(false)
  const sample=useRef('')
  useEffect(()=>()=>window.speechSynthesis?.cancel(),[])
  function listen(){
    pause()
    if(speaking){speechSynthesis.cancel(); setSpeaking(false);return}
    const excerpt=words.slice(i,i+60).join(' ')
    const voice=new SpeechSynthesisUtterance(excerpt)
    voice.onboundary=e=>{
      if(e.name==='word')setWordIndex(i+(excerpt.slice(0,e.charIndex).match(/ /g)||[]).length)
    }
    voice.onend=voice.onerror=()=>setSpeaking(false)
    setSpeaking(true)
    speechSynthesis.speak(voice)
  }
  async function recall(){
    pause()
    setBusy(true)
    if(!question)sample.current=words.slice(Math.max(0,i-110),i+1).join(' ').slice(-3800)
    try {
      const material=sample.current+(question?'\nQuestion: '+question+'\nAnswer: '+answer:'')
      const {data}=await client.post('/lab',{task:'Recall',material})
      if(!question){setQuestion(data.answer);setStatus('')}
      else {
        const next=paceAfter(wpm,data.answer)
        setWpm(next)
        const history=recallHistory()
        localStorage.setItem('pm_bench',JSON.stringify([{wpm,next,at:Date.now()},...history].slice(0,30)))
        setStatus(data.answer+' · '+next+' WPM')
        setAnswer('');setQuestion('')
      }
    }catch(e){setStatus(e.message)}
    finally{setBusy(false)}
  }
  return <div className="pmStrip">
    <button aria-pressed={phrases} onClick={togglePhrases}>Phrases</button>
    {window.speechSynthesis && <button onClick={listen}>{speaking?'Stop voice':'Listen · 60 words'}</button>}
    <button onClick={()=>{
      pause()
      const context = words.slice(Math.max(0,i-10),i+1).join(' ')
      setStatus(saveMessage(addPhrase(words[i], { context })))
    }}>Save word</button>
    <button disabled={busy || i<5 || speaking || (question&&!answer.trim())} onClick={recall}>{busy?'Working…':question?'Check & adjust WPM':'AI recall'}</button>
    <small>AI shares up to 111 words and your answer. May use credits.</small>
    {question && <label>{question}<textarea aria-label="Recall answer" maxLength={600} value={answer} onChange={e=>setAnswer(e.target.value)}/></label>}
    <span role="status">{status}</span>
  </div>
}