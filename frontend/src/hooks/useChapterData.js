import { useQuery } from '@tanstack/react-query'
import { getChapterText } from '../api/chapters'
import { normalizeContentBlocks } from '../utils/chapterContent'

export function useChapterData(bookId, chapterNum, readingMode) {
  return useQuery({
    queryKey: ['chapter', bookId, chapterNum],
    queryFn: async () => {
      if (!bookId || !chapterNum) return null
      
      const res = await getChapterText(bookId, chapterNum)
      // Make sure we have a valid structure
      return {
        book_id: res.book_id,
        chapter_num: res.chapter_num,
        title: res.title || '',
        paragraphs: Array.isArray(res.paragraphs) ? res.paragraphs : [],
        content_blocks: normalizeContentBlocks(res, chapterNum),
        raw_text: res.text_content || ''
      }
    },
    enabled: !!bookId && !!chapterNum,
  })
}
