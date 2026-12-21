import { useEffect, useRef, useState } from 'react'
import client from '../api/client'
import Study from './Reader/Study'
import usePhrases from '../hooks/usePhrases'
import { addPhrase, changePhrases, saveMessage, stages } from '../utils/phrases'
import './Reader/workspace.css'

function stored(key, fallback) {
  try { return JSON.parse(localStorage.getItem(key)) ?? fallback } catch { return fallback }
}

function Recorder() {
  const recorder = useRef(null)
  const [url,setUrl] = useState('')
  const [status,setStatus] = useState('')
  useEffect(()=>()=>{ if(url) URL.revokeObjectURL(url) },[url])
  const live = useRef(false)
  useEffect(()=>{
    live.current=true
    return ()=>{
      live.current=false
      recorder.current?.stream.getTracks().forEach(t=>t.stop())
    }
  },[])
  async function record(){
    setStatus('Requesting microphone…')
    let stream
    try {
      stream=await navigator.mediaDevices.getUserMedia({audio:true})
      if(!live.current) return stream.getTracks().forEach(t=>t.stop())
      const mic=new MediaRecorder(stream)
      recorder.current=mic
      mic.ondataavailable=e=>{ if(live.current) setUrl(URL.createObjectURL(e.data)) }
      mic.onstop=()=>{stream.getTracks().forEach(t=>t.stop()); if(live.current)setStatus('')}
      mic.start()
      setStatus('Recording')
      setTimeout(()=>{if(mic.state==='recording')mic.stop()},60000)
    } catch {
      stream?.getTracks().forEach(t=>t.stop())
      setStatus('Microphone unavailable')
    }
  }
  return <div><button disabled={status.startsWith('Requesting')} onClick={()=>status==='Recording'?recorder.current.stop():record()}>
    {status==='Recording'?'Stop recording':'Record my voice'}</button> {status}
    {url && <audio controls src={url}/>}
    <small>Up to 60 seconds. Recording stays in this window. Compare by ear.</small></div>
}

export default function Lab({bookId,chapter,text='',close}) {
  const dialog=useRef()
  const [mode,setMode]=useState(text?'Mine phrases':'Say it better')
  const [source,setSource]=useState(text.slice(0,4500))
  const [sentence,setSentence]=useState('')
  const [scenario,setScenario]=useState('Job interview')
  const [turns,setTurns]=useState([])
  const [result,setResult]=useState('')
  const [voice,setVoice]=useState('')
  const [phrase,setPhrase]=useState('')
  const { deck, error: deckError } = usePhrases()
  const [status,setStatus]=useState('')
  const [busy,setBusy]=useState(false)
  const [notes,setNotes]=useState([])
  const key='pm_tasks_'+(bookId||'all')
  const [tasks,setTasks]=useState(()=>stored(key,[]))
  const [draft,setDraft]=useState('')
  const [wiki,setWiki]=useState(()=>stored('pm_wiki_'+bookId,[]))
  const [picked,setPicked]=useState([])
  const modes=['Mine phrases','Say it better','Role-play','Shadowing','My phrases','Insights','Take action','Connections','Character map']
  useEffect(()=>{
    dialog.current.showModal()
    client.get('/notebook').then(r=>setNotes(r.data)).catch(()=>setStatus('Notebook unavailable'))
  },[])
  function updatePhrase(item, patch) {
    const result = changePhrases(items => patch
      ? items.map(d => d.label === item.label ? {...d, ...patch} : d)
      : items.filter(d => d.label !== item.label))
    setStatus(result.error || '')
  }
  function savePhrase(value) {
    const result = addPhrase(value, {bookId, chapter, context: source})
    if (result.changed) setPhrase('')
    setStatus(saveMessage(result))
  }
  const targets=deck.slice(0,6).map(d=>d.label).join(', ')
  const conversation=turns.join('\n')
  const material=mode==='Connections'?picked.map(i=>notes[i].title+' — '+notes[i].body).join('\n'):
    mode==='Say it better'?'My sentence: '+sentence+'\nExpressions: '+targets:
    mode==='Role-play'?'Scenario: '+scenario+'\nExpressions: '+targets+'\n'+conversation.slice(-4300)+(sentence?'\nLearner: '+sentence:''):source
  async function ask(task){
    setBusy(true)
    setStatus('')
    try {
      const {data}=await client.post('/lab',{task,material:material.slice(0,6500)},{timeout:65000})
      setResult(data.answer)
      if(task==='Role-play'){
        setTurns([...turns,...(sentence?['Learner: '+sentence]:[]),'Partner: '+data.answer])
        setSentence('')
      }
      if(task==='Take action')setDraft(data.answer)
    } catch(e){setStatus(e.message)}
    finally {setBusy(false)}
  }
  const role=mode==='Role-play'
  const typing=role || mode==='Say it better'
  const local=['My phrases','Shadowing'].includes(mode)
  const edges=result.split('\n').map(s=>s.split('|').map(v=>v.trim())).filter(a=>a.length===4 && a.every(Boolean))
  const [focus,setFocus]=useState('')
  const [hide,setHide]=useState(false)
  return <dialog ref={dialog} className="pmLab" onCancel={close} aria-label="Communication lab">
    <header><button onClick={close}>Close ×</button><small>{bookId?'Chapter '+chapter:'Across your books'}</small><h2>Communication lab</h2></header>
    <div className="pmLabBody">
      <nav>{modes.map(m=><button key={m} disabled={busy} aria-pressed={mode===m} onClick={()=>{setMode(m);setResult('');setStatus('');setSentence('')}}>{m}</button>)}</nav>
      <section>
        <h3>{mode}</h3>
        {deckError && <p role="alert">{deckError}</p>}
        {role && <>
          <select aria-label="Conversation setting" value={scenario} disabled={busy} onChange={e=>{setScenario(e.target.value);setTurns([]);setResult('')}}>
            {['Job interview','Disagree politely','Meet a classmate','Talk to a professor','Networking','Negotiate a deadline','Tell a story'].map(s=><option key={s}>{s}</option>)}
          </select>
          <button disabled={busy} onClick={()=>{setTurns([]);setResult('')}}>Restart</button>
          {turns.map((line,i)=><p key={i}>{line}</p>)}
        </>}
        {typing && <><small>Suggested expressions · {targets||'Save a phrase to personalise practice'}</small>
          <textarea aria-label="Your words" value={sentence} onChange={e=>setSentence(e.target.value)} maxLength={900}
            placeholder={role?'Type or dictate a reply, or let the partner start':'What would you normally say?'}/>
          {role && <Dictate onText={setSentence}/>}</>}
        {mode==='Connections' && <div className="pmChoices"><small>Choose entries from at least two books</small>
          {notes.map((n,i)=><label key={i}><input type="checkbox" checked={picked.includes(i)}
            onChange={e=>setPicked(e.target.checked?[...picked,i]:picked.filter(v=>v!==i))}/> {n.title} · {n.body}</label>)}</div>}
        {!typing && !['Connections','My phrases'].includes(mode) && <>
          <small>Source · {source.length} / 4500 characters. Edit or select a passage in either reader.</small>
          <textarea value={source} aria-label="Source passage" maxLength={4500} onChange={e=>setSource(e.target.value)}/>
        </>}
        {mode==='Shadowing' && <>
          <button disabled={!source} onClick={()=>setVoice(source)}>Listen to model</button>
          <Recorder/>
        </>}
        {mode==='My phrases' && <>
          <small>Self-assessment · {deck.filter(d=>d.stage==='Used independently').length} of {deck.length} used independently</small>
          <button onClick={()=>setHide(!hide)}>{hide?'Reveal phrases':'Hide for recall'}</button>
          {deck.map((item,i)=>{
            const change=patch=>updatePhrase(item,patch)
            return <article key={i + ':' + item.label}>
              <strong>{hide?'Recall expression '+(i+1):item.label}</strong>
              <input aria-label="Your usage example" placeholder="Write your own example" value={item.example || ''} onChange={e=>change({example:e.target.value})}/>
              <select aria-label="Practice stage" value={item.stage || stages[0]} onChange={e=>change({stage:e.target.value})}>
                {stages.map(s=><option key={s}>{s}</option>)}
              </select>
              <button onClick={()=>setVoice(item.label)}>Listen</button>
              <button onClick={()=>{if(window.confirm('Remove this phrase and its practice history?')) change(null)}}>Remove</button>
            </article>
          })}
        </>}
        {!local && <>
          <details><summary>Preview text sent to AI · may use credits</summary><p>{material.slice(0,6500)}</p></details>
          <button className="pmPrimary" disabled={busy || !material.trim() || ((mode==='Say it better'||(role&&turns.length>0))&&!sentence.trim()) || (mode==='Connections'&&new Set(picked.map(i=>notes[i].book_id)).size<2)}
            onClick={()=>ask(mode)}>{busy?'Working…':role?(turns.length?'Send reply':'Start conversation'):'Run '+mode.toLowerCase()}</button>
          {role && turns.length>0 && <button disabled={busy} onClick={()=>ask('Feedback')}>Review conversation</button>}
          {result && <>
            {!turns.includes('Partner: '+result) && <p className="pmAnswer">{result}</p>}
            <button onClick={()=>setVoice(result)}>Listen / shadow</button>
          </>}
        </>}
        {mode==='Character map' && <>
          {edges.length>0 && bookId && <button onClick={()=>{
            const next=[...wiki,...edges.map(edge=>({edge,chapter}))]
            localStorage.setItem('pm_wiki_'+bookId,JSON.stringify(next));setWiki(next);setResult('')
          }}>Save to book wiki</button>}
          <input placeholder="Filter by character" aria-label="Character" value={focus} onChange={e=>setFocus(e.target.value)}/>
          {[...wiki.filter(w=>w.chapter<=chapter),...edges.map(edge=>({edge,chapter}))].filter(w=>w.edge.join(' ').toLowerCase().includes(focus.toLowerCase())).map(({edge,chapter:c},i)=>
            <article key={i}><strong>{edge[0]} → {edge[1]} → {edge[2]}</strong><p>{edge[3]}</p><small>Chapter {c} · Check against source</small></article>)}
        </>}
        {mode==='Take action' && <>
          <textarea aria-label="Action plan" value={draft} onChange={e=>setDraft(e.target.value)} placeholder="Plan a small experiment"/>
          <button disabled={!draft.trim()} onClick={()=>{const next=[{draft,done:false},...tasks];localStorage.setItem(key,JSON.stringify(next));setTasks(next);setDraft('')}}>Save plan</button>
          {tasks.map((t,i)=><p key={i}><label><input type="checkbox" checked={t.done} onChange={()=>{
            const next=tasks.map((v,j)=>i===j?{...v,done:!v.done}:v)
            localStorage.setItem(key,JSON.stringify(next));setTasks(next)
          }}/> {t.draft}</label></p>)}
        </>}
        <form onSubmit={e=>{e.preventDefault();savePhrase(phrase)}}>
          <input aria-label="Expression to practise" value={phrase} maxLength={100} placeholder="Expression to practise" onChange={e=>setPhrase(e.target.value)}/>
          <button>Save phrase</button>
        </form>
        <p role="status">{status}</p>
      </section>
    </div>
    {voice && <Study text={voice} close={()=>setVoice('')}/>}
  </dialog>
}

function Dictate({onText}) {
  const recognition=useRef()
  const [state,setState]=useState('')
  useEffect(()=>()=>recognition.current?.abort(),[])
  const Speech=window.SpeechRecognition||window.webkitSpeechRecognition
  if(!Speech)return <small>Use keyboard dictation or type your reply.</small>
  return <><button disabled={state==='Listening…'} onClick={()=>{
    if(!confirm('Use browser dictation? Your browser may send microphone audio to its speech service.'))return
    const rec=new Speech()
    recognition.current=rec
    rec.lang='en-IN'
    rec.onresult=e=>onText(e.results[0][0].transcript.slice(0,900))
    rec.onerror=()=>setState('Dictation unavailable. Type your reply.')
    rec.onend=()=>setState(s=>s==='Listening…'?'':s)
    rec.start()
    setState('Listening…')
  }}>Dictate</button> {state}</>
}
