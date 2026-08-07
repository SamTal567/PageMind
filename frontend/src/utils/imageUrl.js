/**
 * Resolve full backend URL for image assets.
 * Handles absolute HTTP URLs, relative /storage paths, and fallbacks.
 */
const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'

export function resolveImageUrl(url) {
  if (!url) return ''
  if (url.startsWith('http://') || url.startsWith('https://') || url.startsWith('data:')) {
    return url
  }
  const cleanPath = url.startsWith('/') ? url : `/${url}`
  return `${API_BASE.replace(/\/$/, '')}${cleanPath}`
}
