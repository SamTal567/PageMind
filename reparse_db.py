import asyncio
import os
import sys
import shutil

sys.path.insert(0, os.path.abspath('backend'))

import aiosqlite
import db
import parser

async def main():
    db_path = 'backend/pagemind.db'
    storage_books = 'storage/books'
    os.makedirs(storage_books, exist_ok=True)

    # Copy root PDFs into storage/books if needed
    pdf_mapping = {
        1: 'God of Malice A Dark Colleg_ (Z-Library) (3).pdf',
        2: 'The Spanish Love Deception.pdf'
    }

    async with aiosqlite.connect(db_path) as database:
        database.row_factory = aiosqlite.Row
        books = await db.list_books(database)
        for b in books:
            book_id = b['id']
            if book_id in pdf_mapping and os.path.exists(pdf_mapping[book_id]):
                target = os.path.join(storage_books, pdf_mapping[book_id].replace(' ', '_'))
                shutil.copy(pdf_mapping[book_id], target)
                # Update file_path in DB
                await database.execute("UPDATE books SET file_path=? WHERE id=?", (target, book_id))
                await database.commit()
                file_path = target
            else:
                file_path = b['file_path']
                if file_path.startswith("storage/") or file_path.startswith("./storage/"):
                    file_path = f"backend/{file_path.lstrip('./')}"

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
            
            print(f"  Done: {len(chapters)} clean chapters extracted.")

if __name__ == '__main__':
    asyncio.run(main())
