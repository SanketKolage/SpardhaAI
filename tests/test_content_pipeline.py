from app.pyq import parse_key,ReviewBatch,publish,PAIRS,PREFIX
from app.official_feeds import parse_pib,parse_mpsc
from app.main import SessionLocal,Question
from app.features import ImportPage
import pytest,hashlib

def key(start=1):
    return '\n'.join(' '.join([str(start+i),'1','2','3','4',str(start+i+25),'#','2','3','4']) for i in range(25))

def test_key_table():
    a=parse_key(key(),1)
    assert len(a)==50 and a[1]==(0,1,2,3) and a[26][0] is None
    with pytest.raises(ValueError):parse_key(key().replace('1 1 2 3 4','9 1 2 3 4',1),1)
    with pytest.raises(ValueError):parse_key('1 2 3',1)

def test_publication_guard():
    paper,k,exam,_=PAIRS['2024']
    with SessionLocal() as db:
        for src,p,kind,raw in [(paper,3,'paper','test fixture'),(k,1,'key',key())]:
            full=PREFIX+src
            db.add(ImportPage(source=full,page=p,kind=kind,method='text',text=raw,exam=exam,year='2024',fingerprint=hashlib.sha256(f'{full}:{p}'.encode()).hexdigest()))
        db.flush()
        r=dict(year='2024',number=1,page=3,booklet='A',visual_review=True,subject='History',en='Synthetic test question',mr='चाचणी प्रश्न',options=['A','B','C','D'],correct=1)
        with pytest.raises(ValueError):publish(ReviewBatch(records=[r]),db)
        r['correct']=0;r['visual_review']=False
        with pytest.raises(ValueError):publish(ReviewBatch(records=[r]),db)
        r['visual_review']=True
        assert publish(ReviewBatch(records=[r]),db)['published']==1
        db.flush()
        assert publish(ReviewBatch(records=[r]),db)['already_published']==1
        r['number']=26
        with pytest.raises(ValueError):publish(ReviewBatch(records=[r]),db)
        db.rollback()

def test_feed_parsers():
    import datetime
    rss=b'<rss><channel><item><title>Fixture headline</title><link>https://pib.gov.in/x</link><pubDate>Tue, 01 Dec 2026 08:00:00 GMT</pubDate></item><item><title>Bad</title><link>https://example.com/x</link><pubDate>Tue, 01 Dec 2026 08:00:00 GMT</pubDate></item></channel></rss>'
    assert len(parse_pib(rss))==1
    with pytest.raises(ValueError):parse_pib(b'<!DOCTYPE x><rss/>')
    html=b'<div class="tgme_widget_message" data-post="official_mpsc/123"><time datetime="2026-12-01T08:00:00Z"></time><div class="tgme_widget_message_text">Fixture notice</div></div>'
    assert parse_mpsc(html)[0][1]=='https://t.me/official_mpsc/123'

def test_archive_fallback():
    from app.official_feeds import parse_pib_archive
    html=b'<ul><li><a href="/PressReleasePage.aspx?PRID=123">Fixture press release</a> Posted on: 11 Dec 2026</li></ul>'
    rows=parse_pib_archive(html)
    assert len(rows)==1 and rows[0][2].date().isoformat()=='2026-12-11'
