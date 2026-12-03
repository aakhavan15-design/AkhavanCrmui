"""Combine reconciled editorial scenes and an optional approved corporate opening."""
import hashlib
import json
from pathlib import Path

import pikepdf

from catalog.edition import write_json
from preflight import inspect


def merge(parts,output,cmyk=False):
    with pikepdf.Pdf.new() as book:
        fingerprint=None
        for path,selection in parts:
            with pikepdf.open(path) as piece:
                if cmyk:
                    source=piece.Root.OutputIntents[0]
                    profile=source.DestOutputProfile.read_bytes()
                    digest=hashlib.sha256(profile).hexdigest()
                    if fingerprint is None:
                        icc=book.make_stream(profile)
                        icc.N=4
                        book.Root.OutputIntents=pikepdf.Array([pikepdf.Dictionary(
                            Type=pikepdf.Name.OutputIntent,S=pikepdf.Name.GTS_PDFX,
                            OutputConditionIdentifier=pikepdf.String("FOGRA39"),
                            DestOutputProfile=icc,Info=pikepdf.String("ISO Coated v2 300% (ECI)"),
                        )])
                        fingerprint=digest
                    elif digest!=fingerprint:
                        raise ValueError(f"{path.name}: inconsistent press ICC profile")
                book.pages.extend(piece.pages[n] for n in selection)
        book.save(output,compress_streams=True,object_stream_mode=pikepdf.ObjectStreamMode.generate)


def book_parts(bundles,opening,name):
    parts=[(folder/name,range(count)) for folder,count in bundles]
    if opening:
        with pikepdf.open(opening) as packet:
            if len(packet.pages)!=4:
                raise ValueError("Approved opening packet must contain front, right intro, left intro and back")
        return [(opening,[0,1,2]),*parts,(opening,[3])]
    return parts


def export_book(bundles,result,output,binding,opening_rgb=None,opening_cmyk=None,cmyk=False):
    output=Path(output)
    if cmyk and bool(opening_rgb)!=bool(opening_cmyk):
        raise ValueError("Supply both approved opening packets to include corporate pages in press export")
    merge(book_parts(bundles,opening_rgb,"page-review.pdf"),output/"EDITION_RGB_REVIEW.pdf")
    if cmyk:
        candidate=output/"EDITION_CMYK_CANDIDATE.pdf"
        merge(book_parts(bundles,opening_cmyk,"CMYK_CANDIDATE.pdf"),candidate,True)
        offset=3 if opening_cmyk else 0
        bleed_art_pages=[]
        for folder,count in bundles:
            report=json.loads((folder/"qa.json").read_text(encoding="utf-8"))
            if report.get("background") is not None:
                bleed_art_pages.extend(range(offset+1,offset+count+1))
            offset+=count
        lint=inspect(candidate,binding=binding,first_left=bool(opening_cmyk),bleed_art_pages=bleed_art_pages)
        lint["file"]=candidate.name
        if lint["errors"]:
            raise ValueError(f"Combined preflight: {lint['errors']}")
        write_json(output/"edition-print-preflight.json",lint)
    write_json(output/"edition-reconciliation.json",result)
