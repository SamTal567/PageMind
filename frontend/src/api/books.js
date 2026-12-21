import client from './client'

/**
 * Upload a PDF or EPUB file and trigger chapter detection.
 * @param {File} file
 * @param {function} onProgress - upload progress callback (0–100)
 * @returns {Promise<{id, title, author, cover_url, chapters_count, format}>}
 */
export async function uploadBook(file, onProgress) {
  const formData = new FormData()
  formData.append('file', file)

  const { data } = await client.post('/books/upload', formData, {
    timeout: 0, // Local layout extraction can outlast the normal 30s request timeout.
    headers: { 'Content-Type': 'multipart/form-data' },
    onUploadProgress: (e) => {
      if (onProgress && e.total) {
        onProgress(Math.round((e.loaded * 100) / e.total))
      }
    },
  })
  return data
}

/**
 * List all books in the library.
 * @returns {Promise<Array>}
 */
export async function listBooks() {
  const { data } = await client.get('/books')
  return data
}

/**
 * Get a single book by ID.
 * @param {number|string} id
 * @returns {Promise<object>}
 */
export async function getBook(id) {
  const { data } = await client.get(`/books/${id}`)
  return data
}

/**
 * Get Google Books metadata (cover, description) for a book.
 * @param {number|string} id
 * @returns {Promise<{cover_url, description, published_date, categories}>}
 */
export async function getBookMetadata(id) {
  const { data } = await client.get(`/books/${id}/metadata`)
  return data
}

/**
 * Trigger EPUB conversion for a book.
 * @param {number|string} id
 * @returns {Promise<{epub_url}>}
 */
export async function convertToEpub(id) {
  const { data } = await client.post(`/books/${id}/epub`)
  return data
}

/**
 * Delete a book and its related data from the library.
 * @param {number|string} id
 * @returns {Promise<object>}
 */
export async function deleteBook(id) {
  const { data } = await client.delete(`/books/${id}`)
  return data
}

/**
 * Update book metadata (title, author).
 * @param {number|string} id
 * @param {object} updates - { title, author }
 * @returns {Promise<object>}
 */
export async function updateBookMetadata(id, updates) {
  const { data } = await client.patch(`/books/${id}`, updates)
  return data
}
