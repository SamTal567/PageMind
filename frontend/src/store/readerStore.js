import { create } from 'zustand'
import { persist } from 'zustand/middleware'

const useReaderStore = create(
  persist(
    (set) => ({
      currentChapter: 1,      // chapter number (1-indexed)
      currentPage: 1,         // PDF page number
      scrollPosition: 0,      // pixel scroll offset within chapter
      theme: 'light',         // 'light' | 'dark' | 'sepia'
      fontSize: 17,           // px — applied as CSS var override
      lineHeight: 1.8,
      fontFamily: 'serif',    // 'serif' | 'sans'
      readingMode: 'scroll',  // 'scroll' | 'paged'
      isSidebarOpen: false,

      setCurrentChapter: (n) => set({ currentChapter: n, scrollPosition: 0 }),
      setCurrentPage: (p) => set({ currentPage: p }),
      setScrollPosition: (pos) => set({ scrollPosition: pos }),
      setTheme: (t) => set({ theme: t }),
      setFontSize: (size) => set({ fontSize: Math.max(14, Math.min(24, size)) }),
      setLineHeight: (lh) => set({ lineHeight: lh }),
      setFontFamily: (f) => set({ fontFamily: f }),
      setReadingMode: (m) => set({ readingMode: m }),
      toggleSidebar: () => set((s) => ({ isSidebarOpen: !s.isSidebarOpen })),
      closeSidebar: () => set({ isSidebarOpen: false }),
    }),
    {
      name: 'pagemind-reader',
      partialize: (state) => ({
        theme: state.theme,
        fontSize: state.fontSize,
        lineHeight: state.lineHeight,
        fontFamily: state.fontFamily,
        readingMode: state.readingMode,
      }),
    }
  )
)

export default useReaderStore
