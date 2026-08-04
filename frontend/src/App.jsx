import { useEffect } from 'react'
import { BrowserRouter, Routes, Route } from 'react-router-dom'
import { useTheme } from './hooks/useTheme'
import Library from './components/Library'
import Reader from './components/Reader'
import ToastContainer from './components/Toast'

function AppInner() {
  const { theme } = useTheme()

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme)
  }, [theme])

  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Library />} />
        <Route path="/read/:bookId" element={<Reader />} />
      </Routes>
      <ToastContainer />
    </BrowserRouter>
  )
}

export default function App() {
  return <AppInner />
}
