"""Original Group C aptitude variants inspired by recurring paper patterns.

No source question wording is reproduced. These are not official PYQs.
Numeric validation is independent of the generated answer. Human language
and pedagogical review is still required before publication.
"""
import random
import re
from fractions import Fraction
from functools import lru_cache
from .question_generation import PREFIX, fingerprint, DEVA

CATALOG = 'spardha-original-pyq-patterns-v2'
# Observed patterns in the existing private Group C prelim transcription.
PATTERNS = {
    'weighted_percent': '2024 Q86',
    'savings_ratio': '2024 Q85',
    'weighted_average': '2024 Q87',
    'equal_sale': '2024 Q89',
    'consumption': '2024 Q95; 2021 Q92',
    'compound_difference': '2022 Q99; 2019 Q100',
    'worker_hours': '2022 Q91',
    'unequal_work': '2024 Q88',
    'journey_speed': '2024 Q82',
    'ages': '2022 Q94; 2023 Q94',
    'second_difference': '2022 Q93',
    'discount_profit': '2025 Q90',
}

def build(topic, j):
    r=random.Random(20400+100*list(PATTERNS).index(topic)+j)
    n=j+4
    if topic=='weighted_percent':
        a,b,p,q=100*n,100*(n+2),r.choice([20,30,40,60]),r.choice([50,70,80,90])
        ans=a*p//100+b*q//100
        en=f'A library has {a} Marathi books, of which {p}% are fiction, and {b} English books, of which {q}% are fiction. How many fiction books are there in total?'
        mr=f'ग्रंथालयात {a} मराठी पुस्तके आहेत, त्यांपैकी {p}% काल्पनिक साहित्याची आहेत. तसेच {b} इंग्रजी पुस्तके असून त्यांपैकी {q}% काल्पनिक साहित्याची आहेत. अशा पुस्तकांची एकूण संख्या किती?'
        calc=f'{a}×{p}/100 + {b}×{q}/100 = {ans}.'
        ee,em='Add the two fiction counts: '+calc,'दोन्ही गटांतील संख्या मिळवा: '+calc
    elif topic=='savings_ratio':
        a,b,c,d,k=3,5,2,3,n*100
        # Incomes share a common multiplier; expenses a separate multiplier;
        # one person's savings is given via the stated income and expense.
        inc=a*k; exp=c*k//2; ans=b*k-d*k//2
        en=f'A and B have incomes in the ratio {a}:{b} and expenses in the ratio {c}:{d}. A earns ₹{inc} and spends ₹{exp}. Find B’s savings in rupees.'
        mr=f'A व B यांच्या उत्पन्नाचे गुणोत्तर {a}:{b} आणि खर्चाचे गुणोत्तर {c}:{d} आहे. A चे उत्पन्न ₹{inc} व खर्च ₹{exp} आहे. B ची बचत रुपयांत किती?'
        calc=f'{inc}×{b}/{a} − {exp}×{d}/{c} = {ans}.'
        ee,em='B’s income minus B’s expense: '+calc,'B चे उत्पन्न वजा B चा खर्च: '+calc
    elif topic=='weighted_average':
        a,b,x,y=2*n,n,30+j,60+j
        ans=(a*x+b*y)//(a+b)
        en=f'A class has {a} students averaging {x} marks and another group has {b} students averaging {y} marks. Find the combined average marks.'
        mr=f'एका वर्गातील {a} विद्यार्थ्यांचे सरासरी गुण {x} आहेत आणि दुसऱ्या गटातील {b} विद्यार्थ्यांचे सरासरी गुण {y} आहेत. एकत्रित सरासरी गुण किती?'
        calc=f'({a}×{x}+{b}×{y})/({a}+{b}) = {ans}.'
        ee,em='Divide total marks by total students: '+calc,'एकूण गुणांना एकूण विद्यार्थ्यांच्या संख्येने भागा: '+calc
    elif topic=='equal_sale':
        p,q=r.choice([20,25,50]),r.choice([20,25,50])
        sp=(100+p)*(100-q)*n
        a=sp*100//(100+p);b=sp*100//(100-q);ans=a+b
        en=f'Two items are each sold for ₹{sp}. The first yields {p}% profit on cost and the second incurs {q}% loss on cost. Find their total cost in rupees.'
        mr=f'प्रत्येक वस्तू ₹{sp} ला विकली. पहिल्या वस्तूवर खरेदी किमतीच्या {p}% नफा व दुसऱ्या वस्तूवर खरेदी किमतीच्या {q}% तोटा झाला. दोन्हींची एकूण खरेदी किंमत रुपयांत किती?'
        calc=f'{sp}×100/(100+{p}) + {sp}×100/(100−{q}) = {ans}.'
        ee,em='Recover each cost separately: '+calc,'प्रत्येक वस्तूची खरेदी किंमत स्वतंत्रपणे काढा: '+calc
    elif topic=='consumption':
        p=r.choice([20,25,50]); budget=(100+p)*n*10;price=100
        ans=budget//(100+p)
        en=f'A fixed budget of ₹{budget} buys grain priced at ₹{price} per kg. The price rises by {p}%. How many kg can now be bought with the same budget?'
        mr=f'₹{budget} च्या निश्चित बजेटमध्ये ₹{price} प्रति किलो दराने धान्य घेतले जाते. दरात {p}% वाढ झाल्यास त्याच बजेटमध्ये किती किलो धान्य घेता येईल?'
        calc=f'{budget}/({price}×(100+{p})/100) = {ans}.'
        ee,em='Divide the unchanged budget by the new price: '+calc,'नवीन दराने निश्चित बजेटला भागा: '+calc
    elif topic=='compound_difference':
        p=r.choice([5,10,15,20]);base=n*10000;ans=base*p*p//10000
        en=f'On ₹{base}, the annual interest rate is {p}%. What is the difference between compound interest compounded annually and simple interest after 2 years, in rupees?'
        mr=f'₹{base} मुद्दलावर वार्षिक व्याजदर {p}% आहे. 2 वर्षांनंतर वार्षिक चक्रवाढ व्याज आणि सरळ व्याज यांतील फरक रुपयांत किती?'
        calc=f'{base}×({p}/100)² = {ans}.'
        ee,em='For two years, the difference is interest on the first year’s interest: '+calc,'दोन वर्षांचा फरक म्हणजे पहिल्या वर्षाच्या व्याजावरील व्याज: '+calc
    elif topic=='worker_hours':
        a,b,d,e=6*n,8,3*n,5
        # Use a multiple of five to guarantee exact solutions.
        c=5*(j+2);ans=a*b*c//(d*e)
        en=f'{a} workers working {b} hours daily complete a task in {c} days. How many days will {d} workers working {e} hours daily take at the same hourly rate?'
        mr=f'{a} कामगार दररोज {b} तास काम करून एक काम {c} दिवसांत पूर्ण करतात. समान ताशी कार्यक्षमतेने {d} कामगार दररोज {e} तास काम केल्यास किती दिवस लागतील?'
        calc=f'({a}×{b}×{c})/({d}×{e}) = {ans}.'
        ee,em='Total worker-hours are constant: '+calc,'एकूण कामगार-तास स्थिर आहेत: '+calc
    elif topic=='unequal_work':
        a,b=3*n,6*n;ans=2*n
        en=f'A completes a job in {a} days and B completes it in {b} days. How many days will they take together at their constant rates?'
        mr=f'A एक काम {a} दिवसांत व B तेच काम {b} दिवसांत पूर्ण करतो. त्यांच्या स्थिर कार्यक्षमतेने दोघांना एकत्र किती दिवस लागतील?'
        calc=f'1/(1/{a}+1/{b}) = {ans}.'
        ee,em='Add daily work rates before taking the reciprocal: '+calc,'प्रथम दैनिक कार्यदर मिळवा व त्याचा व्यस्त घ्या: '+calc
    elif topic=='journey_speed':
        a,b=3*n,6*n;distance=a*b;ans=2*distance//(distance//a+distance//b)
        en=f'A cyclist travels the same distance on the outward and return trips, at {a} km/h outward and {b} km/h returning. Find the average speed for the entire journey in km/h.'
        mr=f'सायकलस्वार जाण्याच्या व परतीच्या प्रवासात समान अंतर पार करतो. जाताना वेग {a} किमी/तास व परतताना {b} किमी/तास आहे. संपूर्ण प्रवासाचा सरासरी वेग किमी/तासात किती?'
        calc=f'2×{a}×{b}/({a}+{b}) = {ans}.'
        ee,em='For equal distances, use the harmonic mean: '+calc,'समान अंतरांसाठी एकूण अंतराला एकूण वेळेने भागा: '+calc
    elif topic=='ages':
        a,b,gap=3,5,2*n;ans=a*n
        en=f'The current ages of A and B are in the ratio {a}:{b}. B is {gap} years older than A. Find A’s current age in years.'
        mr=f'A व B यांच्या सध्याच्या वयांचे गुणोत्तर {a}:{b} आहे. B हा A पेक्षा {gap} वर्षांनी मोठा आहे. A चे सध्याचे वय किती वर्षे आहे?'
        calc=f'{gap}×{a}/({b}−{a}) = {ans}.'
        ee,em='Find the value of one ratio part using the age gap: '+calc,'वयाच्या फरकावरून गुणोत्तराच्या एका भागाचे मूल्य काढा: '+calc
    elif topic=='second_difference':
        d=r.randint(2,9); step=r.randint(2,5); nums=[n]
        for i in range(4):nums.append(nums[-1]+d+i*step)
        ans=nums[-1]+d+4*step; vals=', '.join(map(str,nums))
        en=f'The successive differences in this sequence form an arithmetic progression: {vals}, ... . What is the next term?'
        mr=f'या मालिकेतील सलग पदांमधील फरक समांतर श्रेणीत आहेत: {vals}, ... . पुढील पद कोणते?'
        calc=f'{nums[-1]} + {d+4*step} = {ans}.'
        ee,em=f'The differences increase by {step}; '+calc,f'सलग फरक प्रत्येक वेळी {step} ने वाढतात; '+calc
    elif topic=='discount_profit':
        cost=100*n;p,q=r.choice([20,40,60]),r.choice([10,15,25])
        marked=cost*(100+p)//100; ans=marked*(100-q)//100
        en=f'An article costs ₹{cost}. Its marked price is {p}% above cost, and the shop gives a {q}% discount on the marked price. Find the selling price in rupees.'
        mr=f'एका वस्तूची खरेदी किंमत ₹{cost} आहे. छापील किंमत खरेदी किमतीपेक्षा {p}% जास्त आहे व छापील किमतीवर {q}% सूट दिली जाते. विक्री किंमत रुपयांत किती?'
        calc=f'{cost}×(100+{p})/100×(100−{q})/100 = {ans}.'
        ee,em='Apply the markup, then discount the marked price: '+calc,'प्रथम छापील किंमत काढून त्यावर सूट लावा: '+calc
    else:raise ValueError('Unknown pattern')
    delta=max(1,ans//9)
    opts=[ans,ans-delta,ans+delta,ans+2*delta];r.shuffle(opts)
    return dict(topic=topic,answer=ans,subject='Reasoning' if topic=='second_difference' else 'Mathematics',
        exam='Group C',en=en,mr=mr,options=list(map(str,opts)),correct=opts.index(ans),
        explanation_en=ee,explanation_mr=em,fingerprint=fingerprint(en,mr),
        source=f'{PREFIX} | Group C pattern: {topic}; observed concept {PATTERNS[topic]}; variant={j}; catalog={CATALOG}')

def solve(topic, en, mr):
    e=list(map(int,re.findall(r'\d+',en.translate(DEVA))))
    m=list(map(int,re.findall(r'\d+',mr.translate(DEVA))))
    if e!=m:raise ValueError('Bilingual quantities differ')
    if topic=='weighted_percent':a,p,b,q=e; out=Fraction(a*p+b*q,100)
    elif topic=='savings_ratio':a,b,c,d,i,x=e;out=Fraction(i*b,a)-Fraction(x*d,c)
    elif topic=='weighted_average':a,x,b,y=e;out=Fraction(a*x+b*y,a+b)
    elif topic=='equal_sale':s,p,q=e;out=Fraction(s*100,100+p)+Fraction(s*100,100-q)
    elif topic=='consumption':b,c,p=e;out=Fraction(b*100,c*(100+p))
    elif topic=='compound_difference':
        b,p,y=e;out=b*((1+Fraction(p,100))**y-1-y*Fraction(p,100))
    elif topic=='worker_hours':a,b,c,d,f=e;out=Fraction(a*b*c,d*f)
    elif topic=='unequal_work':a,b=e;out=Fraction(a*b,a+b)
    elif topic=='journey_speed':a,b=e;out=2/(Fraction(1,a)+Fraction(1,b))
    elif topic=='ages':a,b,g=e;out=Fraction(g*a,b-a)
    elif topic=='second_difference':
        dif=[y-x for x,y in zip(e,e[1:])]; steps=[y-x for x,y in zip(dif,dif[1:])]
        if len(e)!=5 or len(set(steps))!=1:raise ValueError('Ambiguous progression')
        out=e[-1]+dif[-1]+steps[0]
    elif topic=='discount_profit':c,p,q=e;out=Fraction(c*(100+p)*(100-q),10000)
    else:raise ValueError('Unknown pattern')
    if Fraction(out).denominator!=1:raise ValueError('Nonintegral solution')
    return int(out)

def validate(row):
    a=solve(row['topic'],row['en'],row['mr'])
    if len(row['options'])!=4 or len(set(row['options']))!=4 or not 0<=row['correct']<4:raise ValueError('Invalid options')
    if row['answer']!=a or row['options'][row['correct']]!=str(a):raise ValueError('Wrong answer')
    for k in ('explanation_en','explanation_mr'):
        if not re.search(r'(?<!\d)'+str(a)+r'(?!\d)',row[k]):raise ValueError('Missing solved answer')
    if row['fingerprint']!=fingerprint(row['en'],row['mr']):raise ValueError('Fingerprint changed')
    return a

@lru_cache(maxsize=1)
def catalog():
    rows=[build(t,j) for t in PATTERNS for j in range(20)]
    for row in rows:validate(row)
    if len({row['fingerprint'] for row in rows})!=240:raise ValueError('Duplicate original questions')
    return tuple(rows)
