# PageMind reading tools

## From a book to a conversation

Select a short expression and choose **Save phrase** in Reader or PDF. Open **Library → Practice**. For example, saving “break the ice” from “One question can break the ice at a new school” leaves a blank in the sentence. Try saying the missing words before pressing **Reveal phrase**. If there is no usable surrounding text, the card shows an initial-letter clue.

Write an example or say it aloud. Choose **Try again in 10 min**, **I recalled it**, or **I used it in conversation**. Successful reviews are spaced at 1, 3, 7, 14 and then 30 days. The usage count is self-reported. A retry keeps a prior real-life use on record. The queue updates while the view is open.

Use **My phrases** to pick an expression early or remove it. Search includes your examples. **Export Markdown** saves a readable copy with examples and short source excerpts. Treat this file as private. It cannot restore the review schedule. The deck is shared with Lab and RSVP in the same browser profile and stays there when a book is removed. Clearing site data removes the deck. None of these review actions requires an AI call.

## EPUB import

PageMind uses the EPUB 3 table of contents for chapter names and boundaries. Separate page lists and landmarks are skipped. To try improved chapter grouping on an existing book, create a reader copy so your original notes and place stay intact.

Choose **Upload PDF or EPUB** in the library and select a DRM-free, reflowable EPUB 2 or 3 book up to 100 MB. PageMind reads the book locally in publication order. For heavily fragmented books it groups continuation files using the table of contents and opening headings. Other books generally retain one chapter per text document. Use Find, bookmarks, notes and Speed Read as you would in a parsed PDF.

The reader uses its own typography. Publisher CSS, interactive media, external images, fixed layouts and exact pagination are unsupported. Image-only pages are attached to adjacent text. The original-page view and 3D turns are specific to PDFs. Parsing itself requires no AI credits.

## Page turns and refreshing older imports

In PDF mode, use Next, Prev, the arrow keys, or a horizontal swipe beginning near a page edge. The 3D turns switch remembers the browser preference. Page jumps, rapid navigation, zoomed views, very large canvases and reduced motion skip the animation. Reader mode keeps its continuous scroll.

For an older book, choose **Edit details → Refresh reading layout → Create reader copy**. The copy takes extra disk space. It uses the saved file and saved book details, with no background embedding request. Existing notes, progress and bookmarks stay on the original. Follow a figure or table's page link to compare with the PDF.

The reader uses structured text and media stored locally. There is no EPUB export or external AI reconstruction. Typography, positioning and PDF bookmarks are heuristic signals. Scans, multiple columns, custom fonts and decorative graphics can still produce mistakes.

Open Books to resume your latest book on this browser. Notebook searches saved notes, quotes and words across books. Activity estimates focused reading time in ten-second intervals and totals recorded quiz scores. Reading time starts with this version and pauses after two minutes without interaction.

Select a passage and choose **Coach & audio**. Device speech uses your browser's speech engine. Explain sends up to 1,200 characters to the configured AI provider. Fish Audio sends the excerpt to Fish only when clicked. Replay the audio in the dialog without generating it again.

The chat recap uses up to five excerpts. The current chapter is included only through the last paragraph ending above the bottom of the viewport, with a small footer margin. A missing anchor excludes that chapter. Scrolling ahead can expose unread material. Source numbers refer to retrieved passages and do not verify model claims. Opening a passage changes your reading position.

## Local configuration

Keep secrets in the backend environment or ignored .env file. Restart the backend after changes. Never prefix a secret with VITE_. The frontend accepts VITE_API_BASE_URL for the API origin.

- FISH_API_KEY enables manual Fish requests. FISH_REFERENCE_ID optionally selects a voice. FISH_MODEL defaults to s3-pro.
- OPENAI_API_KEY selects the existing OpenAI integration at startup. OPENAI_TEXT_MODEL defaults to gpt-4o-mini. Existing provider settings can override the selection at runtime.
- PAGEMIND_AUTO_INDEX defaults to 0. Local passage ranking works without embeddings. Setting it to 1 sends new book paragraphs and search queries to the embedding provider.

Provider calls may cost money. There is no automatic spending cap. Keep this single-user service local until access controls are in place.

## Reading workspace

- Reader shows reflowed chapters. PDF opens the selectable original with zoom, rotation, page bookmarks and page notes. The page number field accepts Enter. Switch back to Reader to resume the corresponding chapter. Chapter boundaries on shared pages are approximate.
- Find searches up to 50 matching parsed paragraphs, including unread text. Choose **Only chapter** to limit the scope. Click a chapter and paragraph number to jump to that occurrence, or a PDF page to view the original. This does not OCR scans. In PDF mode chat draws from earlier pages with known page numbers only.
- Continue Reading reopens the last PDF page or the saved reader paragraph in this browser. The bar estimates position using page number in PDF mode and equally weighted chapters with within-chapter scroll position in Reader. It does not measure comprehension.
- Select text to see Save Quote, Annotate, Define, Coach & audio, Practise, Illustrate and Speed Read. Saved PDF quotes appear below the page. Supporting browsers mark the first exact text match on that page. Complex layouts and line breaks can prevent inline matching.
- Lab uses the first 4,500 characters of a chapter or selection as an editable starting point. Review the preview before sending, especially when the chapter is unfinished. Role-play supports text and browser-dependent dictation. Recording for shadowing is local. Dictation may use your browser provider. Review the transcript before sending.
- My phrases is self-assessed. Phrases, plans, appearance guides, reading history and saved character relationships are browser-local. Clear site data to remove them. Relationships are AI suggestions, separate from the portrait Wiki.
- RSVP groups up to three words with punctuation boundaries. AI recall is manually triggered. A Correct verdict raises pace by 20 WPM and Retry lowers it by 30. Activity lists recent adjustments. These are practice estimates, not validated measures. Device speech follows word boundaries only on supporting voices.
- Set PAGEMIND_TEXT_PROVIDER=sarvam and SARVAM_API_KEY in the server environment to use Token Factory. SARVAM_TEXT_MODEL defaults to sarvam-105b-conversations. This integration skips automatic vector indexing and uses local keyword ranking.
- Illustrations are disabled by default. Enable with PAGEMIND_IMAGE_PROVIDER=fal and FAL_KEY. FLUX Schnell uses a separate fal account. When selected, a portrait also requests a text bio. Appearance guides encourage consistency but do not lock a character's identity. Previously cached images may come from older providers.
