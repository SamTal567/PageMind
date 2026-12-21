import {useEffect,useRef,useState} from 'react'
import {generateVisualization} from '../../api/visualizer'

export default function Illustrate({bookId,text,close,open}){
  const dialog=useRef()
  const key='pm_cast_'+bookId
  const [cast,setCast]=useState(()=>localStorage.getItem(key)||'')
  const [mode,setMode]=useState('scene')
  const [subject,setSubject]=useState(text.slice(0,1500))
  const [error,setError]=useState('')
  const [busy,setBusy]=useState(false)
  useEffect(()=>{dialog.current.showModal()},[])
  async function render(){
    setBusy(true)
    try {
      const passage=subject+(mode!=='abstract' && cast?'\nAppearance guide: '+cast:'')
      const digest=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(passage))
      const paraHash=Array.from(new Uint8Array(digest)).map(v=>v.toString(16).padStart(2,'0')).join('').slice(0,32)
      const result=await generateVisualization({bookId,selectedText:passage,mode,paraHash})
      if(dialog.current?.open)open('visualizer-result',{imageUrl:result.image_url,prompt:result.prompt,text:subject})
    } catch(e){setError(e.message)}
    finally{setBusy(false)}
  }
  return <dialog className="pmStudy" ref={dialog} onCancel={close}>
    <button style={{float:'right'}} onClick={close}>Close</button>
    <h2>Illustrate</h2>
    <select disabled={busy} aria-label="Illustration style" value={mode} onChange={e=>setMode(e.target.value)}>
      <option value="scene">Scene</option><option value="character">Character portrait</option>
      <option value="abstract">Visual dictionary</option><option value="mood">Mood</option>
    </select>
    <textarea disabled={busy} aria-label="Excerpt" maxLength={1500} value={subject} onChange={e=>setSubject(e.target.value)}/>
    {mode!=='abstract' && <label>Appearance guide · shared across this book on this device
      <textarea disabled={busy} placeholder="Name, hair, clothing, distinctive features…" value={cast} maxLength={600}
        onChange={e=>{setCast(e.target.value);localStorage.setItem(key,e.target.value)}}/></label>}
    <p>Your text provider receives the book title and excerpt{mode!=='abstract'?' with the guide':''}. fal.ai receives the image prompt. {mode==='character'?'A second text request creates a wiki bio. ':''}May use credits.</p>
    <button disabled={busy||!subject.trim()} onClick={render}>{busy?'Rendering…':'Generate with FLUX'}</button>
    <p role="alert">{error}</p>
  </dialog>
}