import { useCallback, useEffect, useRef, useState } from 'react'
import { Document, Page, pdfjs } from 'react-pdf'
import 'react-pdf/dist/Page/TextLayer.css'
import worker from 'pdfjs-dist/build/pdf.worker.min.mjs?url'
import { listBookmarks, createBookmark, deleteBookmark } from '../../api/bookmarks'
import usePageTurn from './usePageTurn'
import client from '../../api/client'
import { useUiStore } from '../../store'

pdfjs.GlobalWorkerOptions.workerSrc = worker

export default function Original({bookId, page, onPageCount, go, chapter, highlights, notes}) {
  const [count,setCount] = useState(0)
  const [width,setWidth] = useState(720)
  const [zoom,setZoom] = useState(1)
  const [rotation,setRotation] = useState(0)
  const [marks,setMarks] = useState([])
  const [error,setError] = useState('')
  const [busy,setBusy] = useState(false)
  const pane = useRef()
  const turn = usePageTurn(pane,page,go,count,zoom,rotation,width)
  const open = useUiStore(s=>s.openModal)
  const url = client.defaults.baseURL + '/books/' + bookId + '/original'
  useEffect(()=>{
    const observer = new ResizeObserver(([entry])=>setWidth(Math.max(180,entry.contentRect.width-28)))
    observer.observe(pane.current)
    return ()=>observer.disconnect()
  },[])
  useEffect(()=>{ pane.current.scrollTop = 0 },[page])
  useEffect(()=>{
    listBookmarks(bookId).then(setMarks).catch(()=>setError('Bookmarks unavailable'))
  },[bookId])
  const mark = marks.find(m=>m.page_number===page)
  async function toggle() {
    setBusy(true)
    try {
      if(mark) await deleteBookmark(bookId,mark.id)
      else await createBookmark({bookId,chapterNum:chapter,pageNumber:page,label:'PDF page '+page})
      setMarks(await listBookmarks(bookId))
      setError('')
    } catch(e){ setError(e.message) }
    finally { setBusy(false) }
  }
  const prefix = 'pdf-'+page+'-'
  const [layer,setLayer] = useState(0)
  const onLayer = useCallback(()=>setLayer(n=>n+1),[])
  useEffect(()=>{
    if (!window.CSS?.highlights || !window.Highlight) return
    const marks = new Highlight()
    const nodes = [...pane.current.querySelectorAll('.textLayer span')].map(s=>s.firstChild)
      .filter(node=>node?.nodeType===Node.TEXT_NODE)
    const full = nodes.map(node=>node.data).join('')
    function locate(index){
      for(const node of nodes){
        if(index<=node.length)return [node,index]
        index-=node.length
      }
    }
    highlights.filter(h=>h.para_hash?.startsWith(prefix)).forEach(h=>{
      const start = full.indexOf(h.selected_text)
      if(start<0 || !h.selected_text)return
      const range = new Range()
      range.setStart(...locate(start))
      range.setEnd(...locate(start+h.selected_text.length))
      marks.add(range)
    })
    CSS.highlights.set('pdf-quotes',marks)
    return ()=>CSS.highlights.delete('pdf-quotes')
  },[layer,highlights,prefix])
  return <section className="pmOriginal">
    <div className="pmStrip" aria-label="Page controls">
      <button disabled={page<=1} onClick={()=>turn.move(page-1)}>← Prev</button>
      <form key={page} onSubmit={e=>{e.preventDefault(); go(Number(e.target.elements.num.value))}}>
        <input aria-label="Go to PDF page" name="num" type="number" required min="1" max={count||page} defaultValue={page}/> / {count||'…'}
      </form>
      <button disabled={page>=count} onClick={()=>turn.move(page+1)}>Next →</button>
      <button onClick={()=>setZoom(Math.max(.5,zoom-.25))} aria-label="Zoom out">−</button>
      <button onClick={()=>setZoom(1)} title="Fit width">{zoom===1?'Fit width':Math.round(zoom*100)+'%'}</button>
      <button onClick={()=>setZoom(Math.min(3,zoom+.25))} aria-label="Zoom in">+</button>
      <button onClick={()=>setRotation((rotation+90)%360)}>Rotate</button>
      <button disabled={busy} aria-pressed={!!mark} onClick={toggle}>{mark?'★ Saved':'☆ Save page'}</button>
      <select value="" aria-label="Saved pages" onChange={e=>go(Number(e.target.value))}>
        <option value="" disabled>Saved pages</option>
        {marks.filter(m=>m.page_number>0).map(m=><option key={m.id} value={m.page_number}>Page {m.page_number}</option>)}
      </select>
      <button aria-pressed={turn.enabled} disabled={turn.reduced} onClick={turn.toggle}
        title={turn.reduced?'Reduced motion is enabled on this device':'Animate adjacent pages at fit width'}>
        3D turns {turn.enabled?'on':'off'}
      </button>
      <a href={url} target="_blank" rel="noreferrer">Open file ↗</a>
    </div>
    {error && <p role="alert">{error}</p>}
    <div className="pmSheets" ref={pane} style={{touchAction:zoom===1?'pan-y pinch-zoom':'auto'}} {...turn.gestures} onWheel={turn.cancel} onPointerDown={turn.cancel}>
      <Document file={url} onLoadSuccess={pdf=>{setCount(pdf.numPages); onPageCount(pdf.numPages); if(page>pdf.numPages) go(pdf.numPages)}}
        error="Cannot display this PDF. Try Open file or switch to Reader.">
        <div data-pdf-page={page} key={page}>
          <Page onRenderSuccess={turn.rendered} onRenderError={turn.cancel} onLoadError={turn.cancel}
            onRenderTextLayerSuccess={onLayer} pageNumber={page} width={Math.round(Math.min(width,980)*zoom)} rotate={rotation||undefined}
            devicePixelRatio={Math.min(devicePixelRatio,1.6)} renderAnnotationLayer={false}/>
        </div>
      </Document>
      <aside className="pmPageNotes">
        {highlights.filter(h=>h.para_hash?.startsWith(prefix)).map(h=><blockquote key={h.id}>{h.selected_text}</blockquote>)}
        {Object.entries(notes||{}).filter(([hash])=>hash.startsWith(prefix)).map(([hash,n])=>
          <button key={hash} onClick={()=>open('annotate',{paraHash:hash,noteText:n.note_text,emojis:n.emojis})}>Note · {n.note_text}</button>)}
      </aside>
    </div>
  </section>
}
