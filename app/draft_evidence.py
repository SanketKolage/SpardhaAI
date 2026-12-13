"""Typed private-only evidence for OCR drafts (no official verification asserted)."""
from typing import Literal
from pydantic import BaseModel,Field
class DraftEvidence(BaseModel):
    paper_sha256:str=Field(pattern='^[0-9a-f]{64}$')
    record_key:str=Field(min_length=1,max_length=64,pattern='^[A-Za-z0-9:_-]+$')
    exam:Literal['Talathi']='Talathi'
    year:str=Field(pattern='^20[0-9]{2}$')
    key_status:Literal['printed_compilation_only','no_final_key','official_change_notice_no_option','official_full_marks_no_score']
    flags:list[str]=Field(default_factory=list,max_length=20)
    # Only exam question/option IDs, not candidates' identities or response selections.
    question_id:str|None=Field(default=None,pattern='^[0-9]{6,18}$')
    option_ids:list[str]=Field(default_factory=list,max_length=4)
    official_notice_row:int|None=Field(default=None,ge=1,le=1000)
    official_notice_url:str|None=Field(default=None,max_length=600)
