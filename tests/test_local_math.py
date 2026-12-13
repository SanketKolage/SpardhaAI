from app.local_math import local_calculation
import pytest

@pytest.mark.parametrize('query,lang,expected',[
    ('What is 20% of 500?','en','100'),
    ('५०० च्या २० टक्के किती?','mr','100'),
    ('Calculate (2 + 3) × 4','en','20'),
    ('५ + ३ किती?','mr','8'),
    ('average of 12, 15, 21','en','16'),
    ('१२, १५, २१ यांची सरासरी किती?','mr','16'),
    ('Calculate 2/3','en','2/3'),
    ('calculate 0.1 + 0.2','en','0.3'),
    ('calculate -4 * 2','en','-8'),
])
def test_valid_calc(query,lang,expected):
    x=local_calculation(query,lang)
    assert x and x['mode']=='local_calculated' and x['answer'].splitlines()[0].endswith(expected)
    assert x['citations']==[]

@pytest.mark.parametrize('query',[
    'What is 20% of 500 and what is India capital?',
    'What is the GDP of Maharashtra in 2025?',
    'calculate 1/0','calculate 10**2000000000',
    'calculate __import__("os")','average of 1, nope',
    'calculate 99999999999999999999*2','calculate 2 // 3',
])
def test_unsupported_calc(query):
    assert local_calculation(query,'en') is None
