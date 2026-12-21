import { useCallback, useEffect, useRef, useState } from 'react'
import { canCurl, curlGeometry } from '../../utils/pageCurl'

const preference = 'pm_pdf_turns'
const media = '(prefers-reduced-motion: reduce)'

function copyCanvas(source, x=0, width=source.width) {
  const copy = document.createElement('canvas')
  copy.width = width
  copy.height = source.height
  copy.getContext('2d').drawImage(source, x, 0, width, source.height, 0, 0, width, source.height)
  return copy
}

function animateSheet(turn, incoming, finish) {
  const {frame, previous, reverse} = turn
  const source = reverse ? incoming : previous
  const width = source.clientWidth
  const height = source.clientHeight
  const count = 32
  const sheet = document.createElement('div')
  sheet.className = 'pmPaper'
  Object.assign(sheet.style, {
    width:width+'px', height:height+'px', left:source.style.left || (frame.clientWidth-width)/2+'px',
    top:previous.style.top, perspective:width*3.6+'px',
  })
  const strips = Array.from({length:count}, (_, i)=>{
    const start = Math.round(i*source.width/count)
    const end = Math.round((i+1)*source.width/count)
    const strip = copyCanvas(source,start,end-start)
    const segment = document.createElement('div')
    segment.style.width = (width/count+.6)+'px'
    segment.append(strip)
    sheet.append(segment)
    return segment
  })
  const shadow = document.createElement('div')
  shadow.className='pmPaperShadow'
  shadow.style.top = sheet.style.top
  shadow.style.height = height+'px'
  frame.append(shadow,sheet)
  if(!reverse) previous.remove()

  const left = sheet.offsetLeft
  const start = performance.now()
  function draw(now) {
    const t = Math.min(1,Math.max(0,(now-start)/430))
    const eased = (1-Math.cos(t*Math.PI))/2
    const progress = reverse ? 1-eased : eased
    const arc = curlGeometry(width,progress,count)
    const lift = Math.sin(progress*Math.PI)
    const projectedEdge=Math.max(...arc.map(s=>s.x/(1-s.z/(width*3.6))))
    shadow.style.left = (left+projectedEdge)+'px'
    shadow.style.opacity = String(.38*lift)
    arc.forEach(({x,z,angle},i)=>{
      const style = strips[i].style
      style.transform = 'translate3d('+x+'px,0,'+z+'px) rotateY('+(-angle)+'rad)'
      const shade = a=>Math.max(0,.17*Math.sin(a)-.055*Math.cos(4*a))
      const half = lift * .67 / count
      style.backgroundImage = 'linear-gradient(90deg,rgba(30,21,13,'+lift*shade(angle-half)+'),rgba(30,21,13,'+lift*shade(angle+half)+'))'
    })
    if(t===1) finish()
    else turn.raf = requestAnimationFrame(draw)
  }
  draw(start)
}

// The live PDF canvas and selectable text never rotate. A transient copy
// covers the render gap, then releases every texture on completion or cancel.
export default function usePageTurn(pane,page,go,count,zoom,rotation,width) {
  const [enabled,setEnabled] = useState(()=>localStorage.getItem(preference)!=='off')
  const [reduced,setReduced] = useState(()=>matchMedia(media).matches)
  const pending = useRef(null)
  const ready = useRef(null)
  const cancel = useCallback(()=>{
    const turn=pending.current
    if(!turn)return
    clearTimeout(turn.timeout)
    cancelAnimationFrame(turn.raf)
    turn.frame.remove()
    pending.current=null
  },[])
  useEffect(()=>{
    const query=matchMedia(media)
    const update=()=>{cancel(); setReduced(query.matches)}
    query.addEventListener('change',update)
    return ()=>query.removeEventListener('change',update)
  },[cancel])
  useEffect(()=>cancel,[cancel,zoom,rotation,width,enabled])
  useEffect(()=>{
    if(pending.current && pending.current.target!==page) cancel()
  },[page,cancel])

  const move=useCallback(target=>{
    if(target<1 || target>count || target===page)return
    const root=pane.current
    const source=root.querySelector('.react-pdf__Page canvas')
    const fast=!!pending.current
    cancel()
    if(!fast && ready.current===page && source && canCurl({
      motion:enabled,reduced,zoom,from:page,to:target,width:source.width,height:source.height
    })){
      try {
        const frame=document.createElement('div')
        frame.className='pmTurn'
        frame.setAttribute('aria-hidden','true')
        const previous=copyCanvas(source)
        const rect=source.getBoundingClientRect()
        const box=root.getBoundingClientRect()
        Object.assign(previous.style,{position:'absolute',left:rect.left-box.left+'px',
          top:rect.top-box.top+'px',width:rect.width+'px',height:rect.height+'px'})
        frame.append(previous)
        root.append(frame)
        pending.current={frame,previous,reverse:target<page,target,timeout:setTimeout(cancel,1500)}
      } catch { cancel() }
    }
    ready.current=null
    go(target)
  },[cancel,count,enabled,go,page,pane,reduced,zoom])

  const rendered=useCallback(()=>{
    ready.current=page
    const turn=pending.current
    if(!turn || turn.target!==page || turn.started)return
    turn.started=true
    const incoming=pane.current.querySelector('.react-pdf__Page canvas')
    if(!incoming || incoming.width*incoming.height>5000000) return cancel()
    if(turn.reverse) turn.previous.style.top=(incoming.getBoundingClientRect().top-pane.current.getBoundingClientRect().top)+'px'
    try { animateSheet(turn,incoming,cancel) } catch { cancel() }
  },[cancel,page,pane])

  useEffect(()=>{
    const key=e=>{
      if(e.defaultPrevented || e.ctrlKey || e.metaKey || e.altKey || e.shiftKey ||
        e.target.closest('input,select,textarea,[contenteditable]') ||
        document.querySelector('dialog[open],[role="dialog"],[aria-modal="true"]') ||
        !window.getSelection()?.isCollapsed || zoom>1)return
      if(e.key==='ArrowLeft' || e.key==='ArrowRight'){
        e.preventDefault()
        move(page+(e.key==='ArrowLeft'?-1:1))
      }
    }
    window.addEventListener('keydown',key)
    return ()=>window.removeEventListener('keydown',key)
  },[move,page,zoom])

  function toggle(){
    localStorage.setItem(preference,enabled?'off':'on')
    setEnabled(!enabled)
  }
  const swipe=useRef(null)
  const gestures={
    onTouchStart(e){
      swipe.current=null
      if(e.touches.length!==1 || zoom!==1 || !window.getSelection()?.isCollapsed)return
      const {clientX:x,clientY:y}=e.touches[0]
      const {left,right}=pane.current.getBoundingClientRect()
      if(x-left<48 || right-x<48)swipe.current={x,y,time:Date.now()}
    },
    onTouchCancel(){swipe.current=null},
    onTouchEnd(e){
      const start=swipe.current
      swipe.current=null
      if(!start || e.touches.length || !window.getSelection()?.isCollapsed)return
      const touch=e.changedTouches[0]
      const dx=touch.clientX-start.x
      if(Date.now()-start.time<550 && Math.abs(dx)>64 && Math.abs(dx)>2*Math.abs(touch.clientY-start.y)){
        move(page+(dx<0?1:-1))
      }
    },
  }
  return {move, rendered, cancel, toggle, gestures, enabled:enabled&&!reduced, reduced}
}
