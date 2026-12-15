"""Reproducible original bilingual practice catalog.

This is not a PYQ, not a claim of syllabus coverage and not automatically published.
A solver parses the actual visible prompt separately from the generator's answer.
"""
import hashlib,json,re
from fractions import Fraction
from functools import lru_cache
from .question_generation import TOPICS,build,fingerprint

CATALOG='spardha-original-aptitude-v1'
SIZE_PER_TOPIC=20
MARKER='; catalog='+CATALOG

def independent_answer(topic,en,mr):
    e=list(map(int,re.findall(r'\d+',en)))
    m=list(map(int,re.findall(r'\d+',mr)))
    permutations={'percentage':lambda x:[x[1],x[0]],'speed':lambda x:[x[1],x[0]],'fractions':lambda x:[x[2],x[0],x[1]]}
    if m!=permutations.get(topic,lambda x:x)(e):
        raise ValueError('Marathi and English quantities do not agree')
    if topic=='percentage':p,n=e;out=Fraction(p*n,100)
    elif topic=='average':out=Fraction(sum(e),len(e))
    elif topic=='ratio':total,a,b=e;out=Fraction(total*a,a+b)
    elif topic=='discount':price,p=e;out=price-Fraction(price*p,100)
    elif topic=='interest':principal,p,years=e;out=Fraction(principal*p*years,100)
    elif topic=='speed':distance,hrs=e;out=Fraction(distance,hrs)
    elif topic=='work':days,=e;out=1/(Fraction(1,days)+Fraction(1,days))
    elif topic=='series':
        differences=[b-a for a,b in zip(e,e[1:])]
        if len(e)!=5 or len(set(differences))!=1:raise ValueError('Not arithmetic progression')
        out=e[-1]+differences[0]
    elif topic=='profit':price,p=e;out=price+Fraction(price*p,100)
    elif topic=='fractions':a,denominator,whole=e;out=Fraction(a*whole,denominator)
    else:raise ValueError('Unsupported template')
    out=Fraction(out)
    if out.denominator!=1:raise ValueError('Non-integer result')
    return int(out)

def validate(row):
    actual=independent_answer(row['topic'],row['en'],row['mr'])
    options=row['options']
    if len(options)!=4 or len(set(options))!=4 or not (0<=row['correct']<4):
        raise ValueError('Invalid answer choices')
    if options[row['correct']]!=str(actual) or row['answer']!=actual:
        raise ValueError('Independent solution mismatch')
    if not all(str(actual) in re.findall(r'\d+',row[k]) for k in ('explanation_en','explanation_mr')):
        raise ValueError('Answer absent in explanation')
    if row['fingerprint']!=fingerprint(row['en'],row['mr']):
        raise ValueError('Fingerprint mismatch')
    return actual

@lru_cache(maxsize=1)
def catalog():
    rows=[];seen=set()
    for i,topic in enumerate(TOPICS):
        topic_rows=0
        for j in range(500):
            row=build(topic,147000+i*1000+j,'All MPSC','mixed')
            if row['fingerprint'] in seen:continue
            validate(row);seen.add(row['fingerprint']);row['source']+=MARKER;rows.append(row);topic_rows+=1
            if topic_rows==SIZE_PER_TOPIC:break
        if topic_rows!=SIZE_PER_TOPIC:raise ValueError('Insufficient unique templates')
    return tuple(rows)

def canonical(q):
    return {k:q[k] for k in ('subject','exam','en','mr','options','correct','explanation_en','explanation_mr','source')}

def batch_digest(rows):
    return hashlib.sha256(json.dumps(rows,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
