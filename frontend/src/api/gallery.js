import client from './client'

/**
 * Fetch all character and world wiki entity cards for a book.
 * @param {number|string} bookId
 * @returns {Promise<Array<{id, book_id, entity_name, entity_type, image_url, bio, para_hash, created_at}>>}
 */
export async function getBookGallery(bookId) {
  const { data } = await client.get(`/books/${bookId}/gallery`)
  return data
}

/**
 * Auto-generate an AI character bio summary.
 * @param {object} params
 * @param {number|string} params.bookId
 * @param {string} params.entityName
 * @param {string} params.contextText
 * @returns {Promise<{entity_name, bio}>}
 */
export async function generateBio({ bookId, entityName, contextText }) {
  const { data } = await client.post('/gallery/generate-bio', {
    book_id: Number(bookId),
    entity_name: entityName,
    context_text: contextText,
  })
  return data
}

/**
 * Add or update a character/world entity card.
 * @param {object} params
 * @returns {Promise<{id, ok}>}
 */
export async function addGalleryEntity(params) {
  const { data } = await client.post('/gallery/add', params)
  return data
}

/**
 * Delete a character card from gallery.
 * @param {number|string} entityId
 * @returns {Promise<{id, ok}>}
 */
export async function deleteGalleryEntity(entityId) {
  const { data } = await client.delete(`/gallery/${entityId}`)
  return data
}
