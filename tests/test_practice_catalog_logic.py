from collections import Counter
import copy
import pytest
from app.practice_catalog_logic import catalog,validate,batch_digest,canonical

def test_catalog_200_unique_independently_solved():
    rows=catalog()
    assert len(rows)==200
    assert len({r['fingerprint'] for r in rows})==200
    assert set(Counter(r['topic'] for r in rows).values())=={20}
    for r in rows:
        assert validate(r)==int(r['options'][r['correct']])
        assert r['mr']!=r['en'] and 'not official PYQ' in r['source']

def test_validation_rejects_tampered_quantities_and_answer():
    row=copy.deepcopy(catalog()[0])
    row['mr']=row['mr'].replace(str(row['answer']), '99999') if str(row['answer']) in row['mr'] else row['mr'].replace('%','9%')
    with pytest.raises(ValueError):validate(row)
    row=copy.deepcopy(catalog()[0]);row['correct']=(row['correct']+1)%4
    with pytest.raises(ValueError):validate(row)
    a=canonical(catalog()[0]);b=canonical(catalog()[1])
    assert batch_digest([a,b])!=batch_digest([b,a])
