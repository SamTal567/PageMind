import asyncio
import os
import sys

sys.path.insert(0, os.path.abspath('backend'))

import aiosqlite
import db
import parser

async def main():
    db_path = 'backend/pagemind.db'
    async with aiosqlite.connect(db_path) as database:
        database.row_factory = aiosqlite.Row
        books = await db.list_books(database)
        for b in books:
            book_id = b['id']
            file_path = b['file_path']
            print(f"Reparsing Book {book_id}: {b['title']} -> {file_path}")
            if not os.path.exists(file_path):
                print(f"  File not found: {file_path}")
                continue
            
            chapters = parser.extract_chapters(file_path)
            await db.delete_chapters(database, book_id)
            await db.insert_chapters(database, book_id, chapters)
            
            chapter_rows = await db.list_chapters(database, book_id)
            for ch_row, ch_data in zip(chapter_rows, chapters):
                paras = parser.extract_paragraphs(ch_data['text_content'])
                if paras:
                    await db.insert_paragraphs(database, book_id, ch_row['id'], paras)
            
            print(f"  Done: {len(chapters)} chapters extracted.")

if __name__ == '__main__':
    asyncio.run(main())
