import apiClient from './client'

export async function createBookmark({ bookId, chapterNum, pageNumber = 0, label }) {
  const { data } = await apiClient.post(`/books/${bookId}/bookmarks`, {
    chapter_num: chapterNum,
    page_number: pageNumber,
    label: label || null,
  })
  return data
}

export async function listBookmarks(bookId) {
  const { data } = await apiClient.get(`/books/${bookId}/bookmarks`)
  return data
}

export async function deleteBookmark(bookId, bookmarkId) {
  const { data } = await apiClient.delete(`/books/${bookId}/bookmarks/${bookmarkId}`)
  return data
}

export async function checkBookmark(bookId, chapterNum, pageNumber = 0) {
  const { data } = await apiClient.get(`/books/${bookId}/bookmarks/check`, {
    params: { chapter: chapterNum, page: pageNumber },
  })
  return data
}
