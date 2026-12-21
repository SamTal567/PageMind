import { useEffect, useRef, useState } from 'react'
import client from '../../api/client'
import './study.css'

export default function Study({text, close}) {
  const dialog = useRef(null)
  const [language, setLanguage] = useState('English')
  const [answer, setAnswer] = useState('')
  const [audio, setAudio] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const selection = text.slice(0, 1200)
  useEffect(() => {
    dialog.current.showModal()
    return () => window.speechSynthesis?.cancel()
  }, [])
  useEffect(() => () => { if (audio) URL.revokeObjectURL(audio) }, [audio])

  async function request(voice) {
    setBusy(true)
    setError('')
    try {
      const {data} = await client.post(voice ? '/speech' : '/coach', { text: selection, language },
        voice ? {responseType:'blob', timeout:50000} : {})
      if (voice) setAudio(URL.createObjectURL(data))
      else setAnswer(data.answer)
    } catch (err) {
      setError(voice ? 'Audio unavailable. Check Fish credentials or try device speech.' : err.message)
    } finally { setBusy(false) }
  }

  return <dialog className="pmStudy" ref={dialog} onCancel={close}>
    <button style={{float:'right'}} onClick={close}>Close</button>
    <h2>Study passage</h2>
    <blockquote>{selection}</blockquote>
    {text.length > 1200 && <p>Using the first 1,200 characters.</p>}
    <p>Explain and Fish Audio send this excerpt to a provider and may use credits.</p>
    <select aria-label="Explanation language" value={language} onChange={e => setLanguage(e.target.value)}>
      {['English','Hindi','Hinglish'].map(l => <option key={l}>{l}</option>)}
    </select>
    <button disabled={busy} onClick={() => request(false)}>Explain</button>
    <button disabled={busy} onClick={() => request(true)}>Fish Audio</button>
    {window.speechSynthesis && <button onClick={() => {
      speechSynthesis.cancel()
      speechSynthesis.speak(new SpeechSynthesisUtterance(selection))
    }}>Device speech</button>}
    <div aria-live="polite">{busy ? 'Working…' : error || answer}</div>
    {audio && <audio controls src={audio} />}
  </dialog>
}
