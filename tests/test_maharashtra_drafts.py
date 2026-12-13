from scripts.prepare_maharashtra_drafts import safe_text,make

def test_private_draft_export_rejects_identity_tokens_and_bad_options():
    assert safe_text('Synthetic question for test',['1','2','3','4'])[1] is None
    assert safe_text('Candidate Name: TEST ONLY',['1','2','3','4'])[1]=='privacy_pattern_hold'
    assert safe_text('Synthetic question for test',['1','1','3','4'])[1]=='incomplete_text_or_options'
def test_private_draft_export_does_not_certify_answers():
    r={'paper_sha256':'a'*64,'page':2,'question_candidate':'Synthetic test question','options_candidate':['one','two','three','four'],'option_id_candidates':['1234561','1234562','1234563','1234564']}
    q,err=make(r,'2023','2023:123456','official_change_notice_no_option',question_id='123456')
    assert err is None and q['suggested_answer_index'] is None
    assert q['evidence']['key_status']=='official_change_notice_no_option'
    assert 'source_file' not in q and 'raw_question' not in q
    assert make({**r,'page':1},'2023','2023:123456','no_final_key')[1]=='first_page_privacy_hold'
