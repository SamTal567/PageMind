"""
PageMind — Pydantic Request & Response Data Contracts.

This module defines all Pydantic V2 models used across FastAPI route signatures.
These schemas provide:
  1. Strict runtime data validation for incoming HTTP payloads.
  2. Clear serialization contracts for outgoing JSON responses.
  3. Automatic interactive documentation in Swagger UI (/docs) and ReDoc (/redoc).
"""
from __future__ import annotations
from typing import Annotated, Optional, List, Any, Literal, Union
from pydantic import BaseModel, Field, computed_field


# ─────────────────────────────────────────────────────────────────────────────
# 1. Books & Library Models
# ─────────────────────────────────────────────────────────────────────────────

class BookRecord(BaseModel):
    """
    Represents a stored book in the user's library.
    Maps directly to rows in the SQLite 'books' table.
    """
    id: int = Field(..., description="Unique integer primary key of the book.")
    title: str = Field(..., description="Title of the book (extracted from the book or edited).")
    author: Optional[str] = Field(None, description="Author name (extracted or fetched).")
    cover_url: Optional[str] = Field(None, description="URL or thumbnail link to the book cover image.")
    file_path: str = Field(..., description="Absolute/relative filesystem path to the stored book file.")
    added_at: str = Field(..., description="ISO 8601 timestamp when the book was uploaded.")
    chapters_count: int = 0
    quiz_attempts: int = 0
    quiz_points: int = 0
    quiz_possible: int = 0
    last_read_at: Optional[str] = Field(None, description="ISO timestamp of the user's latest reading session.")
    progress_chapter: int = Field(0, description="Last recorded active chapter number (1-indexed).")
    progress_para: int = Field(0, description="Last recorded active paragraph index.")

    @computed_field
    @property
    def format(self) -> Literal["pdf", "epub"]:
        return "epub" if self.file_path.lower().endswith(".epub") else "pdf"


class BookUpdate(BaseModel):
    """
    Request payload for updating editable metadata of a book.
    Used in PATCH /books/{book_id}.
    """
    title: Optional[str] = Field(None, description="New title for the book.")
    author: Optional[str] = Field(None, description="New author name for the book.")


class BookUploadResponse(BaseModel):
    """
    Response returned immediately after a book is uploaded and parsed into chapters.
    """
    format: Literal["pdf", "epub"] = "pdf"
    id: int = Field(..., description="Assigned book ID in the database.")
    title: str = Field(..., description="Detected title from book metadata or filename.")
    author: Optional[str] = Field(None, description="Detected author name.")
    cover_url: Optional[str] = Field(None, description="Cover image URL if discovered during parsing.")
    chapters_count: int = Field(..., description="Total number of distinct chapters detected by the parser.")


# ─────────────────────────────────────────────────────────────────────────────
# 2. Chapters & Paragraph Structure Models
# ─────────────────────────────────────────────────────────────────────────────

class ChapterRecord(BaseModel):
    """
    Summary representation of a chapter in a book's table of contents.
    """
    id: int = Field(..., description="Unique chapter primary key.")
    book_id: int = Field(..., description="ID of the parent book.")
    number: int = Field(..., description="Sequential chapter index (1, 2, 3...).")
    title: Optional[str] = Field(None, description="Chapter title/heading (e.g. 'Chapter 1: The Gathering').")
    start_page: int = Field(..., description="Starting PDF page number (0-indexed).")
    word_count: int = Field(0, description="Estimated total word count in this chapter.")


class ParagraphRecord(BaseModel):
    """
    A single paragraph within a chapter, keyed by its deterministic SHA-256 hash.
    The hash ensures annotations and visuals remain stably anchored even if layout changes.
    """
    index: int = Field(..., description="Zero-indexed paragraph position within the chapter.")
    para_hash: str = Field(..., description="First 16 chars of SHA-256 hash of paragraph text.")
    text: str = Field(..., description="Sanitized plain text content of the paragraph.")
    type: Literal[
        "heading", "paragraph", "list_item", "definition", "quote", "code", "scene_break"
    ] = Field("paragraph", description="Semantic layout classification for structured reader display.")
    level: Optional[int] = Field(default=None, ge=0, description="Hierarchical heading or list depth.")
    kind: Optional[Literal["ordered", "unordered"]] = Field(None, description="Ordered vs. unordered list kind.")
    marker: Optional[str] = Field(None, description="Original visual list marker (e.g. bullet or numeral).")
    label: Optional[str] = Field(None, description="Extracted definition term label.")
    source_page: Optional[int] = Field(default=None, ge=1, description="One-based source page number in original PDF.")


class HeadingContentBlock(BaseModel):
    """Level 2 or 3 chapter heading extracted from visual or bookmark structure."""
    type: Literal["heading"] = "heading"
    index: int = Field(..., description="Paragraph index.")
    para_hash: str = Field(..., description="First 16 chars of SHA-256 hash of paragraph text.")
    text: str = Field(..., description="Heading plain text.")
    level: Literal[2, 3] = Field(..., description="Heading level: 2 for section, 3 for subsection.")
    source_page: Optional[int] = Field(default=None, ge=1, description="Source PDF page number.")


class ParagraphContentBlock(BaseModel):
    """Standard prose body paragraph."""
    type: Literal["paragraph"] = "paragraph"
    index: int = Field(..., description="Paragraph index.")
    para_hash: str = Field(..., description="First 16 chars of SHA-256 hash of paragraph text.")
    text: str = Field(..., description="Sanitized plain text content.")
    source_page: Optional[int] = Field(default=None, ge=1, description="Source PDF page number.")


class ListItemRecord(BaseModel):
    """Individual item within a grouped list."""
    index: int = Field(..., description="Item paragraph index.")
    para_hash: str = Field(..., description="First 16 chars of SHA-256 hash of item text.")
    text: str = Field(..., description="Item text content.")
    kind: Literal["ordered", "unordered"] = Field(..., description="Ordered or unordered list kind.")
    marker: str = Field(..., description="List marker string.")
    level: int = Field(ge=0, description="Nesting depth (0 = top-level).")
    source_page: Optional[int] = Field(default=None, ge=1, description="Source PDF page number.")


class ListContentBlock(BaseModel):
    """A consecutive list block grouping one or more list item records."""
    type: Literal["list"] = "list"
    items: list[ListItemRecord] = Field(..., description="Ordered list item records.")


class DefinitionContentBlock(BaseModel):
    """A definition block containing a defined term label and description."""
    type: Literal["definition"] = "definition"
    index: int = Field(..., description="Paragraph index.")
    para_hash: str = Field(..., description="First 16 chars of SHA-256 hash of text.")
    text: str = Field(..., description="Definition body text.")
    label: Optional[str] = Field(None, description="Defined term label.")
    source_page: Optional[int] = Field(default=None, ge=1, description="Source PDF page number.")


class QuoteContentBlock(BaseModel):
    """An excerpt, blockquote, or epigraph."""
    type: Literal["quote"] = "quote"
    index: int = Field(..., description="Paragraph index.")
    para_hash: str = Field(..., description="First 16 chars of SHA-256 hash of text.")
    text: str = Field(..., description="Quotation plain text.")
    source_page: Optional[int] = Field(default=None, ge=1, description="Source PDF page number.")


class CodeContentBlock(BaseModel):
    """Preformatted source code or monospace technical text."""
    type: Literal["code"] = "code"
    index: int = Field(..., description="Paragraph index.")
    para_hash: str = Field(..., description="First 16 chars of SHA-256 hash of text.")
    text: str = Field(..., description="Source code text.")
    source_page: Optional[int] = Field(default=None, ge=1, description="Source PDF page number.")


class SceneBreakContentBlock(BaseModel):
    """Visual divider or ornamental scene break between prose passages."""
    type: Literal["scene_break"] = "scene_break"
    index: int = Field(..., description="Paragraph index.")
    para_hash: str = Field(..., description="First 16 chars of SHA-256 hash of divider.")
    text: str = Field(..., description="Divider symbol text (e.g. * * *).")
    source_page: Optional[int] = Field(default=None, ge=1, description="Source PDF page number.")


class ImageContentBlock(BaseModel):
    """Embedded image extracted from the source PDF."""
    type: Literal["image"] = "image"
    id: int = Field(..., description="Unique media record ID.")
    source_page: int = Field(ge=1, description="Source PDF page number.")
    url: str = Field(..., description="Public URL to access the image asset.")
    width: int = Field(..., description="Image display width.")
    height: int = Field(..., description="Image display height.")
    caption: Optional[str] = Field(None, description="Extracted or generated image caption.")


class TableContentBlock(BaseModel):
    """Embedded table crop or graphic extracted from the source PDF."""
    type: Literal["table"] = "table"
    id: int = Field(..., description="Unique media record ID.")
    source_page: int = Field(ge=1, description="Source PDF page number.")
    url: str = Field(..., description="Public URL to access the table crop.")
    width: int = Field(..., description="Table display width.")
    height: int = Field(..., description="Table display height.")
    caption: Optional[str] = Field(None, description="Extracted table caption.")


ContentBlock = Annotated[
    Union[
        HeadingContentBlock,
        ParagraphContentBlock,
        ListContentBlock,
        DefinitionContentBlock,
        QuoteContentBlock,
        CodeContentBlock,
        SceneBreakContentBlock,
        ImageContentBlock,
        TableContentBlock,
    ],
    Field(discriminator="type"),
]


class ChapterTextResponse(BaseModel):
    """
    Full text payload for reading a chapter in the frontend reader,
    including individual paragraph structures with hashes for inline actions,
    and ordered content blocks for semantic mixed-media rendering.
    """
    chapter_id: int = Field(..., description="Unique chapter primary key.")
    number: int = Field(..., description="Chapter sequential number.")
    title: Optional[str] = Field(None, description="Chapter title.")
    text_content: str = Field(..., description="Full concatenated text of the chapter.")
    paragraphs: list[ParagraphRecord] = Field(..., description="List of individual paragraph records.")
    word_count: int = Field(..., description="Total word count.")
    content_blocks: list[ContentBlock] = Field(default_factory=list, description="Ordered semantic content blocks and embedded media for the chapter.")



# ─────────────────────────────────────────────────────────────────────────────
# 3. Highlights & Reader Interactions
# ─────────────────────────────────────────────────────────────────────────────

class HighlightCreate(BaseModel):
    """
    Payload to create a colored text highlight anchored to a paragraph.
    """
    book_id: int = Field(..., description="Target book ID.")
    chapter_id: Optional[int] = Field(None, description="Target chapter ID or number.")
    para_hash: str = Field(..., description="Deterministic hash of the paragraph containing the highlight.")
    color: str = Field(..., pattern="^(yellow|green|pink)$", description="Highlight color semantic: yellow (quote), green (word), pink (scene).")
    selected_text: str = Field(..., description="The exact text highlighted by the user.")
    note: Optional[str] = Field(None, description="Optional personal note attached to the highlight.")


class HighlightRecord(HighlightCreate):
    """
    Persisted highlight record returned from database queries.
    """
    id: int = Field(..., description="Unique highlight primary key.")
    created_at: str = Field(..., description="ISO creation timestamp.")


# ─────────────────────────────────────────────────────────────────────────────
# 4. Scene Visualizer & Image Generation Models
# ─────────────────────────────────────────────────────────────────────────────

class VisualizeRequest(BaseModel):
    """
    Request to generate or retrieve an AI image visualization for a passage.
    """
    book_id: int = Field(..., description="ID of the book being read.")
    selected_text: str = Field(..., description="Passage text or scene to illustrate.")
    mode: str = Field(..., pattern="^(scene|character|mood|abstract)$", description="Visualization style: scene (cinematic setting), character (portrait), mood (abstract color/light), abstract (surreal).")
    para_hash: str = Field(..., description="Paragraph hash used as a cache key.")


class VisualizeResponse(BaseModel):
    """
    Response containing the generated or cached artwork URL and prompt metadata.
    """
    image_url: str = Field(..., description="Web-accessible URL/path to the image file.")
    prompt: str = Field(..., description="The synthesized artistic prompt used for generation.")
    mode: str = Field(..., description="Artistic visualization mode.")
    para_hash: str = Field(..., description="Anchor paragraph hash.")


class SuggestVisualsResponse(BaseModel):
    """
    Response returned by auto-visualize background scanner for a chapter.
    """
    images: List[dict] = Field(..., description="List of generated visual records: [{para_index, image_url, prompt}].")


# ─────────────────────────────────────────────────────────────────────────────
# 5. Vocabulary Word Deck & Spaced Repetition (FSRS)
# ─────────────────────────────────────────────────────────────────────────────

class WordDefineRequest(BaseModel):
    """
    Request to look up a word definition in context and add it to the flashcard deck.
    """
    book_id: int = Field(..., description="ID of the book where word was encountered.")
    chapter_id: int = Field(..., description="Chapter number or ID.")
    word: str = Field(..., description="Vocabulary word to define.")
    sentence: str = Field(..., description="Original book sentence providing contextual usage.")


class WordCard(BaseModel):
    """
    Vocabulary flashcard equipped with Free Spaced Repetition Scheduler (FSRS) metadata.
    """
    id: int = Field(..., description="Unique card primary key.")
    book_id: int = Field(..., description="Parent book ID.")
    chapter_id: Optional[int] = Field(None, description="Chapter where word originated.")
    word: str = Field(..., description="Vocabulary term.")
    definition: str = Field(..., description="AI or dictionary definition.")
    part_of_speech: Optional[str] = Field(None, description="Part of speech (noun, verb, adjective, etc.).")
    book_sentence: str = Field(..., description="Contextual book sentence.")
    examples: List[str] = Field(default_factory=list, description="AI-generated practical usage examples.")
    correct_count: int = Field(0, description="Total review passes.")
    wrong_count: int = Field(0, description="Total review fails.")
    
    # FSRS Memory State Variables
    due: Optional[str] = Field(None, description="ISO timestamp when card is next due for review.")
    stability: float = Field(0.0, description="FSRS Stability factor (memory strength in days).")
    difficulty: float = Field(0.0, description="FSRS Difficulty rating (1.0 easiest to 10.0 hardest).")
    elapsed_days: int = Field(0, description="Days elapsed since previous review.")
    scheduled_days: int = Field(0, description="Days interval until next scheduled review.")
    reps: int = Field(0, description="Total repetition count.")
    lapses: int = Field(0, description="Number of times user forgot this card.")
    state: int = Field(0, description="FSRS card state (0=New, 1=Learning, 2=Review, 3=Relearning).")


class FsrsUpdateRequest(BaseModel):
    """
    Payload sent after completing a flashcard review to update its FSRS scheduling state.
    """
    due: Optional[str] = Field(None, description="New due date.")
    stability: float = Field(0.0, description="Updated stability.")
    difficulty: float = Field(0.0, description="Updated difficulty.")
    elapsed_days: int = Field(0, description="Elapsed days since last review.")
    scheduled_days: int = Field(0, description="Interval for next review.")
    reps: int = Field(0, description="Incremented reps count.")
    lapses: int = Field(0, description="Updated lapses count.")
    state: int = Field(0, description="New FSRS card state.")


# ─────────────────────────────────────────────────────────────────────────────
# 6. Linguistic Quiz Engine
# ─────────────────────────────────────────────────────────────────────────────

class QuizGenerateRequest(BaseModel):
    """
    Request to generate a high-level linguistic quiz for a specific chapter.
    """
    book_id: int = Field(..., description="ID of the book.")
    chapter_id: int = Field(..., description="Chapter number.")


class QuizQuestion(BaseModel):
    """
    A single pedagogically-curated quiz question designed to elevate vocabulary & communication.
    """
    question: str = Field(..., description="Question prompt.")
    category: Optional[str] = Field(
        "Word Nuance",
        description="Archetype: 'Word Nuance' | 'Real-World Communication' | 'Diction Upgrade' | 'Natural Collocation' | 'Subtext & Rhetoric'"
    )
    target_word: Optional[str] = Field(None, description="Target vocabulary word for 1-click addition to Word Deck.")
    type: Optional[str] = Field("mcq", description="Question format: 'mcq' (Multiple Choice) | 'fill' | 'context'.")
    options: Optional[List[str]] = Field(None, description="List of 4 candidate options (e.g. ['A) ...', 'B) ...']).")
    answer: str = Field(..., description="The correct answer string.")
    explanation: Optional[str] = Field(None, description="Pedagogical explanation of the linguistic concept.")


class QuizResponse(BaseModel):
    """
    Collection of 10-12 quiz questions generated by the AI provider.
    """
    questions: List[QuizQuestion] = Field(..., description="List of quiz questions.")


class QuizSubmitRequest(BaseModel):
    """
    Payload recording user quiz score and attempted answers in SQLite.
    """
    book_id: int = Field(..., description="Book ID.")
    chapter_id: int = Field(..., description="Chapter number or ID.")
    score: int = Field(..., description="Number of correct answers.")
    total: int = Field(..., description="Total questions.")
    answers: List[dict] = Field(default_factory=list, description="User choice per question index.")


# ─────────────────────────────────────────────────────────────────────────────
# 7. Slang & Idiom Scanner Models
# ─────────────────────────────────────────────────────────────────────────────

class SlangScanRequest(BaseModel):
    """
    Request to scan a chapter for culturally-loaded idioms, slang, and figurative language.
    """
    book_id: int = Field(..., description="Book ID.")
    chapter_id: int = Field(..., description="Chapter number.")


class SlangChallenge(BaseModel):
    """
    Mini interactive practice challenge testing comprehension of an idiom in real life.
    """
    scenario: str = Field(..., description="Real-world social or workplace scenario.")
    options: List[str] = Field(..., description="Selectable response options.")
    correct_index: int = Field(..., description="Index of the most natural and accurate response.")
    explanation: str = Field(..., description="Explanation of social nuance.")


class SlangCard(BaseModel):
    """
    Comprehensive cultural and linguistic breakdown of an idiom or figure of speech.
    """
    phrase: str = Field(..., description="The idiom or figurative expression.")
    literal_meaning: str = Field(..., description="Mechanical word-for-word meaning.")
    actual_meaning: str = Field(..., description="Nuanced figurative meaning and emotional tone.")
    tone_tag: Optional[str] = Field("💬 Casual Everyday", description="Social tone category badge.")
    modern_equivalent: Optional[str] = Field(None, description="How modern speakers say this simply.")
    origin_story: Optional[str] = Field(None, description="Historical etymology and background story.")
    best_use_case: Optional[str] = Field(None, description="Etiquette guidelines on when to use or avoid.")
    examples: List[str] = Field(default_factory=list, description="Example sentences.")
    challenge: Optional[SlangChallenge] = Field(None, description="Interactive practice scenario.")


class SlangResponse(BaseModel):
    """
    Collection of discovered slang cards for a chapter.
    """
    phrases: List[SlangCard] = Field(..., description="Discovered idioms and slang expressions.")


# ─────────────────────────────────────────────────────────────────────────────
# 8. Chatbot & RAG Assistant Models
# ─────────────────────────────────────────────────────────────────────────────

class ChatRequest(BaseModel):
    """
    Incoming question for the RAG-powered Reading Companion Chatbot.
    """
    book_id: int = Field(..., description="Target book ID.")
    session_id: str = Field(..., description="Session identifier for thread conversation memory.")
    message: str = Field(..., description="User query or message.")
    chapter_num: Optional[int] = Field(None, description="Current chapter reader position.")
    context: dict = Field(default_factory=dict, description="Optional extra UI state context.")


class ChatResponse(BaseModel):
    """
    Assistant response containing synthesized answer and any optional tool invocations.
    """
    sources: list[dict] = Field(default_factory=list)
    role: str = Field("assistant", description="Message author role.")
    content: str = Field(..., description="Markdown-formatted assistant response.")
    tool_calls: Optional[List[Any]] = Field(None, description="Optional agent tool calls.")


# ─────────────────────────────────────────────────────────────────────────────
# 9. Annotations & Bookmarks
# ─────────────────────────────────────────────────────────────────────────────

class AnnotationCreate(BaseModel):
    """
    User note or emoji reaction attached to a specific paragraph.
    """
    book_id: int = Field(..., description="Target book ID.")
    para_hash: str = Field(..., description="Target paragraph hash anchor.")
    chapter_id: Optional[int] = Field(1, description="Chapter number or ID.")
    note_text: Optional[str] = Field(None, description="User note text.")
    emojis: List[str] = Field(default_factory=list, description="List of reaction emoji characters.")


class AnnotationRecord(AnnotationCreate):
    """
    Persisted annotation record.
    """
    id: int = Field(..., description="Unique annotation primary key.")
    created_at: str = Field(..., description="Creation ISO timestamp.")


class BookmarkCreate(BaseModel):
    """
    Bookmark marker to resume reading at a specific chapter and page.
    """
    chapter_num: int = Field(..., description="Chapter number.")
    page_number: int = Field(0, description="PDF page number (0-indexed).")
    label: Optional[str] = Field(None, description="Custom label (e.g. 'Stopped before battle').")


class BookmarkRecord(BookmarkCreate):
    """
    Persisted bookmark record.
    """
    id: int = Field(..., description="Bookmark primary key.")
    book_id: int = Field(..., description="Parent book ID.")
    created_at: str = Field(..., description="Creation ISO timestamp.")


# ─────────────────────────────────────────────────────────────────────────────
# 10. Character & World Wiki Gallery Models
# ─────────────────────────────────────────────────────────────────────────────

class GalleryAddRequest(BaseModel):
    """
    Request to save a character portrait or world location card into the book's Gallery.
    """
    book_id: int = Field(..., description="Target book ID.")
    entity_name: str = Field(..., description="Name of character, location, or artifact.")
    entity_type: str = Field("character", description="Entity category: 'character' | 'world' | 'location'.")
    image_url: str = Field(..., description="Path/URL to entity visual.")
    para_hash: Optional[str] = Field(None, description="Paragraph hash where entity was introduced.")
    bio: Optional[str] = Field(None, description="Biographical summary or lore description.")


class GalleryBioRequest(BaseModel):
    """
    Request to generate an AI bio for a character based on passage excerpts.
    """
    book_id: int = Field(..., description="Book ID.")
    entity_name: str = Field(..., description="Name of entity.")
    context_text: str = Field(..., description="Book passage context describing the entity.")


class GalleryEntityRecord(BaseModel):
    """
    Persisted Gallery character or world lore entity.
    """
    id: int = Field(..., description="Unique entity ID.")
    book_id: int = Field(..., description="Book ID.")
    entity_name: str = Field(..., description="Entity name.")
    entity_type: str = Field("character", description="Entity type.")
    image_url: str = Field(..., description="Image URL.")
    para_hash: Optional[str] = Field(None, description="Anchor paragraph hash.")
    bio: Optional[str] = Field(None, description="Bio or lore text.")
    created_at: str = Field(..., description="Creation timestamp.")


# ─────────────────────────────────────────────────────────────────────────────
# 11. External Metadata & Provider Settings
# ─────────────────────────────────────────────────────────────────────────────

class BookMetadataResponse(BaseModel):
    """
    Metadata retrieved from Google Books API for an uploaded book title.
    """
    cover_url: Optional[str] = Field(None, description="High-res or thumbnail book cover URL.")
    description: Optional[str] = Field(None, description="Official synopsis / blurb.")
    published_date: Optional[str] = Field(None, description="Year or date of publication.")
    categories: List[str] = Field(default_factory=list, description="Genre tags and categories.")


class AISettingsRequest(BaseModel):
    """
    Request payload to dynamically configure or switch the active AI provider.
    """
    provider: str = Field(..., pattern="^(gemini|openai|openrouter|ollama|custom)$", description="AI provider backend identifier.")
    api_key: Optional[str] = Field(None, description="API Key for the provider (omitted for local Ollama).")
    base_url: Optional[str] = Field(None, description="Custom API endpoint base URL (for Ollama, OpenRouter, LocalAI).")
    text_model: Optional[str] = Field(None, description="Target LLM model name (e.g. 'gpt-4o-mini', 'gemini-2.0-flash').")
    image_model: Optional[str] = Field(None, description="Image generation model name (e.g. 'dall-e-3').")
    embedding_model: Optional[str] = Field(None, description="Embedding model name (e.g. 'text-embedding-3-small').")


class AISettingsResponse(BaseModel):
    """
    Sanitized AI provider status returned to the frontend (API keys masked).
    """
    provider: str = Field(..., description="Active provider name.")
    text_model: str = Field(..., description="Active LLM text model.")
    image_model: str = Field(..., description="Active image generation model.")
    embedding_model: str = Field(..., description="Active text embedding model.")
    has_api_key: bool = Field(..., description="True if a valid API key is configured.")
    base_url: Optional[str] = Field(None, description="Configured base URL.")
