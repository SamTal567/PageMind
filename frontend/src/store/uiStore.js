import { create } from 'zustand'

const useUiStore = create((set) => ({
  // Panels
  isChatOpen: false,
  isWordDeckOpen: false,
  isVisualizerOpen: false,
  isAnnotationsOpen: false,
  isGalleryOpen: false,

  // Active modal: null | 'quiz' | 'slang' | 'epub' | 'highlight-menu'
  activeModal: null,
  modalPayload: null,

  // Toast notifications
  toasts: [],

  // Word deck refresh trigger (incremented when a word is added)
  wordDeckRefreshToken: 0,

  toggleChat: () => set((s) => ({ isChatOpen: !s.isChatOpen })),
  closeChat: () => set({ isChatOpen: false }),

  toggleWordDeck: () => set((s) => ({ isWordDeckOpen: !s.isWordDeckOpen })),
  toggleVisualizer: () => set((s) => ({ isVisualizerOpen: !s.isVisualizerOpen })),
  toggleAnnotations: () => set((s) => ({ isAnnotationsOpen: !s.isAnnotationsOpen })),
  toggleGallery: () => set((s) => ({ isGalleryOpen: !s.isGalleryOpen })),

  openModal: (name, payload = null) => set({ activeModal: name, modalPayload: payload }),
  closeModal: () => set({ activeModal: null, modalPayload: null }),

  addToast: (message, type = 'info') => {
    const id = Date.now()
    set((s) => ({ toasts: [...s.toasts, { id, message, type }] }))
    setTimeout(() => {
      set((s) => ({ toasts: s.toasts.filter((t) => t.id !== id) }))
    }, 4000)
  },
  removeToast: (id) => set((s) => ({ toasts: s.toasts.filter((t) => t.id !== id) })),
  incrementWordDeckRefresh: () => set((s) => ({ wordDeckRefreshToken: s.wordDeckRefreshToken + 1 })),
}))

export default useUiStore
