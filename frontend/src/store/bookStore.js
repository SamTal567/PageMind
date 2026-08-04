import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import { listBooks, getBook } from '../api/books'

const useBookStore = create(
  persist(
    (set, get) => ({
      library: [],          // Array of book records
      currentBook: null,    // Currently opened book object
      isLoading: false,
      error: null,

      fetchLibrary: async () => {
        set({ isLoading: true, error: null })
        try {
          const books = await listBooks()
          set({ library: books, isLoading: false })
        } catch (err) {
          set({ error: err.message, isLoading: false })
        }
      },

      setCurrentBook: async (bookId) => {
        // If the book is already in library, use that; otherwise fetch
        const existing = get().library.find((b) => b.id === bookId)
        if (existing) {
          set({ currentBook: existing })
          return
        }
        set({ isLoading: true, error: null })
        try {
          const book = await getBook(bookId)
          set({ currentBook: book, isLoading: false })
        } catch (err) {
          set({ error: err.message, isLoading: false })
        }
      },

      clearCurrentBook: () => set({ currentBook: null }),

      addBookToLibrary: (book) =>
        set((state) => ({ library: [book, ...state.library] })),
        
      removeBook: (bookId) =>
        set((state) => ({ 
          library: state.library.filter(b => b.id !== bookId),
          currentBook: state.currentBook?.id === bookId ? null : state.currentBook
        })),

      updateBookData: (bookId, updates) =>
        set((state) => ({
          library: state.library.map((b) =>
            b.id === bookId ? { ...b, ...updates } : b
          ),
          currentBook:
            state.currentBook?.id === bookId
              ? { ...state.currentBook, ...updates }
              : state.currentBook,
        })),

      updateBookProgress: (bookId, chapterNum, paraIndex) =>
        set((state) => ({
          library: state.library.map((b) =>
            b.id === bookId
              ? { ...b, progress_chapter: chapterNum, progress_para: paraIndex }
              : b
          ),
          currentBook:
            state.currentBook?.id === bookId
              ? { ...state.currentBook, progress_chapter: chapterNum, progress_para: paraIndex }
              : state.currentBook,
        })),
    }),
    {
      name: 'pagemind-books',
      partialize: (state) => ({ library: state.library }),
    }
  )
)

export default useBookStore
