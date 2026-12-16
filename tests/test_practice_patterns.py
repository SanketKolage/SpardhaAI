from collections import Counter
from copy import deepcopy
import pytest
from app.practice_patterns import catalog,validate,PATTERNS
from app.practice_catalog_logic import catalog as fundamentals

def test_group_c_patterns_distinct_and_independently_solved():
    rows=catalog()
    assert len(rows)==240
    assert Counter(r['topic'] for r in rows)=={p:20 for p in PATTERNS}
    assert not {r['fingerprint'] for r in rows}&{r['fingerprint'] for r in fundamentals()}
    for r in rows:
        assert validate(r)==int(r['options'][r['correct']])
        assert r['exam']=='Group C' and 'not official PYQ' in r['source']
        assert r['mr']!=r['en'] and r['explanation_mr']!=r['explanation_en']

def test_group_c_rejects_bad_answer_and_translation():
    r=deepcopy(catalog()[0]); r['correct']=(r['correct']+1)%4
    with pytest.raises(ValueError):validate(r)
    r=deepcopy(catalog()[0]); r['mr']=r['mr'].replace('400','401',1)
    with pytest.raises(ValueError):validate(r)
