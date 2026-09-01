"""
PageMind — Pydantic request/response models.
All models correspond to FastAPI route contracts.
"""
from __future__ import annotations
from typing import Annotated, Optional, List, Any, Literal, Union
from pydantic import BaseModel, Field


# ─── Books ───────────────────────────────────────────────────────────────────

class BookRecord(BaseModel):
    id: int
    title: str
    author: Optional[str] = None
    cover_url: Optional[str] = None
    file_path: str
    added_at: str
    last_read_at: Optional[str] = None
    progress_chapter: int = 0
    progress_para: int = 0


class BookUpdate(BaseModel):
    title: Optional[str] = None
    author: Optional[str] = None


class BookUploadResponse(BaseModel):
    id: int
    title: str
    author: Optional[str] = None
    cover_url: Optional[str] = None
    chapters_count: int


# ─── Chapters ────────────────────────────────────────────────────────────────

class ChapterRecord(BaseModel):
    id: int
    book_id: int
    number: int
    title: Optional[str] = None
    start_page: int
    word_count: int = 0


class ParagraphRecord(BaseModel):
    index: int
    para_hash: str
    text: str
    type: Literal[
        "heading", "paragraph", "list_item", "definition", "quote", "code", "scene_break"
    ] = "paragraph"
    level: Optional[int] = Field(default=None, ge=0)
    kind: Optional[Literal["ordered", "unordered"]] = None
    marker: Optional[str] = None
    label: Optional[str] = None
    source_page: Optional[int] = Field(default=None, ge=1)


class HeadingContentBlock(BaseModel):
    type: Literal["heading"]
    index: int
    para_hash: str
    text: str
    level: Literal[2, 3]
    source_page: Optional[int] = Field(default=None, ge=1)


class ParagraphContentBlock(BaseModel):
    type: Literal["paragraph"] = "paragraph"
    index: int
    para_hash: str
    text: str
    source_page: Optional[int] = Field(default=None, ge=1)


class ListItemRecord(BaseModel):
    index: int
    para_hash: str
    text: str
    kind: Literal["ordered", "unordered"]
    marker: str
    level: int = Field(ge=0)
    source_page: Optional[int] = Field(default=None, ge=1)


class ListContentBlock(BaseModel):
    type: Literal["list"]
    items: list[ListItemRecord]


class DefinitionContentBlock(BaseModel):
    type: Literal["definition"]
    index: int
    para_hash: str
    text: str
    label: Optional[str] = None
    source_page: Optional[int] = Field(default=None, ge=1)


class QuoteContentBlock(BaseModel):
    type: Literal["quote"]
    index: int
    para_hash: str
    text: str
    source_page: Optional[int] = Field(default=None, ge=1)


class CodeContentBlock(BaseModel):
    type: Literal["code"]
    index: int
    para_hash: str
    text: str
    source_page: Optional[int] = Field(default=None, ge=1)


class SceneBreakContentBlock(BaseModel):
    type: Literal["scene_break"]
    index: int
    para_hash: str
    text: str
    source_page: Optional[int] = Field(default=None, ge=1)


class ImageContentBlock(BaseModel):
    type: Literal["image"]
    id: int
    source_page: int = Field(ge=1)
    url: str
    width: int
    height: int
    caption: Optional[str] = None


class TableContentBlock(BaseModel):
    type: Literal["table"]
    id: int
    source_page: int = Field(ge=1)
    url: str
    width: int
    height: int
    caption: Optional[str] = None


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
    chapter_id: int
    number: int
    title: Optional[str] = None
    text_content: str
    paragraphs: list[ParagraphRecord]
    word_count: int
    content_blocks: list[ContentBlock] = Field(default_factory=list)


# ─── Highlights ──────────────────────────────────────────────────────────────

class HighlightCreate(BaseModel):
    book_id: int
    chapter_id: Optional[int] = None
    para_hash: str
    color: str = Field(..., pattern="^(yellow|green|pink)$")
    selected_text: str
    note: Optional[str] = None


class HighlightRecord(HighlightCreate):
    id: int
    created_at: str


# ─── Visualizer ──────────────────────────────────────────────────────────────

class VisualizeRequest(BaseModel):
    book_id: int
    selected_text: str
    mode: str = Field(..., pattern="^(scene|character|mood|abstract)$")
    para_hash: str


class VisualizeResponse(BaseModel):
    image_url: str
    prompt: str
    mode: str
    para_hash: str


# ─── Auto-Suggest Visuals ────────────────────────────────────────────────────

class SuggestVisualsResponse(BaseModel):
    images: List[dict]  # [{para_index, image_url, prompt}]


# ─── Word Deck ────────────────────────────────────────────────────────────────

class WordDefineRequest(BaseModel):
    book_id: int
    chapter_id: int
    word: str
    sentence: str


class WordCard(BaseModel):
    id: int
    book_id: int
    chapter_id: Optional[int] = None
    word: str
    definition: str
    part_of_speech: Optional[str] = None
    book_sentence: str
    examples: List[str] = []
    correct_count: int = 0
    wrong_count: int = 0
    due: Optional[str] = None
    stability: float = 0.0
    difficulty: float = 0.0
    elapsed_days: int = 0
    scheduled_days: int = 0
    reps: int = 0
    lapses: int = 0
    state: int = 0


class FsrsUpdateRequest(BaseModel):
    due: Optional[str] = None
    stability: float = 0.0
    difficulty: float = 0.0
    elapsed_days: int = 0
    scheduled_days: int = 0
    reps: int = 0
    lapses: int = 0
    state: int = 0


# ─── Quiz ─────────────────────────────────────────────────────────────────────

class QuizGenerateRequest(BaseModel):
    book_id: int
    chapter_id: int


class QuizQuestion(BaseModel):
    question: str
    category: Optional[str] = "Word Nuance"  # 'Word Nuance' | 'Real-World Communication' | 'Diction Upgrade' | 'Natural Collocation' | 'Subtext & Rhetoric'
    target_word: Optional[str] = None       # The specific vocabulary word or phrase for 1-click Word Deck addition
    type: Optional[str] = "mcq"             # 'mcq' | 'fill' | 'context'
    options: Optional[List[str]] = None
    answer: str
    explanation: Optional[str] = None


class QuizResponse(BaseModel):
    questions: List[QuizQuestion]


class QuizSubmitRequest(BaseModel):
    book_id: int
    chapter_id: int
    score: int
    total: int
    answers: List[dict] = []


# ─── Slang ───────────────────────────────────────────────────────────────────

class SlangScanRequest(BaseModel):
    book_id: int
    chapter_id: int


class SlangChallenge(BaseModel):
    scenario: str
    options: List[str]
    correct_index: int
    explanation: str


class SlangCard(BaseModel):
    phrase: str
    literal_meaning: str
    actual_meaning: str
    tone_tag: Optional[str] = "💬 Casual Everyday"
    modern_equivalent: Optional[str] = None
    origin_story: Optional[str] = None
    best_use_case: Optional[str] = None
    examples: List[str] = []
    challenge: Optional[SlangChallenge] = None


class SlangResponse(BaseModel):
    phrases: List[SlangCard]


# ─── Chat ─────────────────────────────────────────────────────────────────────

class ChatRequest(BaseModel):
    book_id: int
    session_id: str
    message: str
    chapter_num: Optional[int] = None
    context: dict = {}


class ChatResponse(BaseModel):
    role: str = "assistant"
    content: str
    tool_calls: Optional[List[Any]] = None


# ─── Annotations ─────────────────────────────────────────────────────────────

class AnnotationCreate(BaseModel):
    book_id: int
    para_hash: str
    chapter_id: Optional[int] = 1
    note_text: Optional[str] = None
    emojis: List[str] = []


class AnnotationRecord(AnnotationCreate):
    id: int
    created_at: str


# ─── Bookmarks ───────────────────────────────────────────────────────────────

class BookmarkCreate(BaseModel):
    chapter_num: int
    page_number: int = 0
    label: Optional[str] = None


class BookmarkRecord(BookmarkCreate):
    id: int
    book_id: int
    created_at: str


# ─── Gallery (Wiki) ─────────────────────────────────────────────────────────

class GalleryAddRequest(BaseModel):
    book_id: int
    entity_name: str
    entity_type: str = "character"  # 'character' | 'world' | 'location'
    image_url: str
    para_hash: Optional[str] = None
    bio: Optional[str] = None


class GalleryBioRequest(BaseModel):
    book_id: int
    entity_name: str
    context_text: str


class GalleryEntityRecord(BaseModel):
    id: int
    book_id: int
    entity_name: str
    entity_type: str = "character"
    image_url: str
    para_hash: Optional[str] = None
    bio: Optional[str] = None
    created_at: str


# ─── Metadata ─────────────────────────────────────────────────────────────────

class BookMetadataResponse(BaseModel):
    cover_url: Optional[str] = None
    description: Optional[str] = None
    published_date: Optional[str] = None
    categories: List[str] = []


# ─── AI Settings ─────────────────────────────────────────────────────────────

class AISettingsRequest(BaseModel):
    provider: str = Field(..., pattern="^(gemini|openai|openrouter|ollama|custom)$")
    api_key: Optional[str] = None
    base_url: Optional[str] = None
    text_model: Optional[str] = None
    image_model: Optional[str] = None
    embedding_model: Optional[str] = None


class AISettingsResponse(BaseModel):
    provider: str
    text_model: str
    image_model: str
    embedding_model: str
    has_api_key: bool
    base_url: Optional[str] = None
