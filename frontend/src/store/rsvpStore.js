import { create } from 'zustand'
import { persist } from 'zustand/middleware'

const useRsvpStore = create(
  persist(
    (set, get) => ({
      wpm: 300,               // words per minute — persisted
      phrases: false,
      togglePhrases: () => set(s=>({phrases:!s.phrases})),
      isPlaying: false,
      currentWordIndex: 0,
      words: [],              // current word array being read
      isOverlayOpen: false,

      setWpm: (w) => set({ wpm: Math.max(100, Math.min(800, w)) }),

      loadWords: (text) => {
        const words = text
          .split(/\s+/)
          .filter(Boolean)
        set({ words, currentWordIndex: 0, isPlaying: false })
      },

      play: () => set({ isPlaying: true }),
      pause: () => set({ isPlaying: false }),
      reset: () => set({ isPlaying: false, currentWordIndex: 0 }),

      stepForward: () =>
        set((s) => ({
          currentWordIndex: Math.min(s.currentWordIndex + 1, s.words.length - 1),
        })),

      stepBack: () =>
        set((s) => ({
          currentWordIndex: Math.max(s.currentWordIndex - 1, 0),
        })),

      setWordIndex: (i) => set({ currentWordIndex: i }),

      openOverlay: () => set({ isOverlayOpen: true }),
      closeOverlay: () => set({ isOverlayOpen: false, isPlaying: false }),

      get currentWord() {
        const { words, currentWordIndex } = get()
        return words[currentWordIndex] ?? ''
      },

      get progress() {
        const { words, currentWordIndex } = get()
        return words.length ? currentWordIndex / words.length : 0
      },
    }),
    {
      name: 'pagemind-rsvp',
      partialize: (state) => ({ wpm: state.wpm }),
    }
  )
)

export default useRsvpStore
