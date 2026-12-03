"""Write the individual PDFs that accompany every group or edition."""
from pathlib import Path

import fitz


def split_pages(source, folder, numbers=None):
    folder=Path(folder)
    folder.mkdir(parents=True,exist_ok=True)
    with fitz.open(source) as source_pdf:
        labels=list(numbers) if numbers is not None else list(range(1,len(source_pdf)+1))
        if len(labels)!=len(source_pdf) or len(labels)!=len(set(labels)):
            raise ValueError("Provide one unique number per printed page")
        for i,number in enumerate(labels):
            with fitz.open() as part:
                part.insert_pdf(source_pdf,from_page=i,to_page=i)
                part.save(folder/f"page-{number:03d}.pdf",deflate=True,garbage=4)
