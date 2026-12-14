"""Typed private-only evidence for OCR drafts; publisher data does not certify OCR."""
from typing import Literal
from pydantic import BaseModel,Field,model_validator
from urllib.parse import urlsplit

def official_publisher_document(url):
    if not url:return False
    try:
        p=urlsplit(url)
        return p.scheme=='https' and p.hostname in ('mpsc.gov.in','www.mpsc.gov.in') and p.port in (None,443) and not p.username and not p.password and bool(p.path.strip('/'))
    except ValueError:return False

class DraftEvidence(BaseModel):
    paper_sha256:str=Field(pattern='^[0-9a-f]{64}$')
    record_key:str=Field(min_length=1,max_length=64,pattern='^[A-Za-z0-9:_-]+$')
    exam:Literal['Talathi','Group B','Group C','Group B/C','Rajyaseva','Police Bharti','ZP','Forest Guard','All MPSC']='Talathi'
    year:str=Field(pattern='^20[0-9]{2}$')
    key_status:Literal['printed_compilation_only','no_final_key','official_change_notice_no_option','official_full_marks_no_score','mirror_key_suggestion','supplied_key_row_correspondence_ocr_pending','publisher_key_match_paper_unconfirmed','publisher_pair_byte_match_ocr_pending']
    flags:list[str]=Field(default_factory=list,max_length=20)
    question_id:str|None=Field(default=None,pattern='^[0-9]{6,18}$')
    option_ids:list[str]=Field(default_factory=list,max_length=4)
    official_notice_row:int|None=Field(default=None,ge=1,le=1000)
    official_notice_url:str|None=Field(default=None,max_length=600)
    # Optional MPSC source-document provenance. All values remain private
    # until the administrator separately checks both languages and key.
    booklet:Literal['A','B','C','D']|None=None
    number:int|None=Field(default=None,ge=1,le=1000)
    paper_url:str|None=Field(default=None,max_length=600)
    key_url:str|None=Field(default=None,max_length=600)
    key_sha256:str|None=Field(default=None,pattern='^[0-9a-f]{64}$')
    key_page:int|None=Field(default=None,ge=1,le=1000)
    key_option_one_based:int|None=Field(default=None,ge=1,le=4)

    @model_validator(mode='after')
    def validate_publisher_fields(self):
        if self.key_status=='publisher_pair_byte_match_ocr_pending':
            if not (official_publisher_document(self.paper_url) and official_publisher_document(self.key_url)
                and self.key_sha256 and self.booklet and self.number and self.key_page and self.key_option_one_based):
                raise ValueError('Publisher-pair drafts require both official URLs, hashes, booklet, question and answer-key row')
        if self.key_status=='publisher_key_match_paper_unconfirmed':
            if not (official_publisher_document(self.key_url) and self.key_sha256 and self.booklet and self.number and self.key_page and self.key_option_one_based):
                raise ValueError('Publisher-key drafts require the official final key and row provenance')
        return self
