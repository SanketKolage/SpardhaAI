"""Original bilingual, deterministic practice questions. Never an official PYQ."""
import hashlib
import random
import re
from collections import Counter

PREFIX = 'Generated practice (not official PYQ)'
TOPICS = {
    'percentage': ('percentage', 'percent', 'टक्के', 'टक्केवारी', '%'),
    'average': ('average', 'mean', 'सरासरी'),
    'ratio': ('ratio', 'proportion', 'प्रमाण', 'गुणोत्तर'),
    'discount': ('discount', 'selling price', 'सवलत', 'सूट', 'विक्री किंमत'),
    'interest': ('interest', 'व्याज'),
    'speed': ('speed', 'distance', 'वेग', 'अंतर'),
    'work': ('days to complete', 'work together', 'काम पूर्ण', 'दिवसांत काम'),
    'series': ('number series', 'next number', 'sequence', 'संख्या मालिका', 'पुढील संख्या'),
    'profit': ('profit', 'loss', 'नफा', 'तोटा'),
    'fractions': ('fraction', 'अपूर्णांक'),
}
DEVA = str.maketrans('०१२३४५६७८९', '0123456789')

def generated(source):
    return (source or '').startswith(PREFIX)

def fingerprint(en, mr):
    normalized = '|'.join(re.sub(r'[^\w\u0900-\u097f]', '', s.casefold().translate(DEVA)) for s in (en, mr))
    return hashlib.sha256(normalized.encode()).hexdigest()

def detect_topics(en, mr):
    s = (en + ' ' + mr).casefold()
    # Longer, more specific signals take precedence (profit/discount questions
    # often include the word percentage but should count in their own topic).
    for k in ('discount','profit','interest','work','speed','ratio','average','series','fractions','percentage'):
        for term in TOPICS[k]:
            if (re.search(r'(?<![a-z])'+re.escape(term)+r'(?![a-z])',s) if term.isascii() and term.isalpha() else term in s):
                return k
    return None

def build(topic, seed, exam='All MPSC', difficulty='mixed'):
    r = random.Random(seed)
    hard = difficulty == 'advanced' or (difficulty == 'mixed' and r.choice([False,True]))
    n = r.randint(12,95 if hard else 40)
    a = r.randint(2,20 if hard else 10)
    b = r.randint(3,15 if hard else 8)
    p = r.choice([5,10,15,20,25,30,40,50,60,75])
    if topic == 'percentage':
        base = n*20; answer=base*p//100
        en=f'What is {p}% of {base}?'; mr=f'{base} चे {p}% किती?'
        ee=f'{base} × {p}/100 = {answer}.'; em=f'{base} × {p}/100 = {answer}.'
    elif topic == 'average':
        start=n; step=a; size=5 if hard else 3; nums=[start+i*step for i in range(size)]
        answer=sum(nums)//size; values=', '.join(map(str,nums))
        en=f'Find the average of {values}.'; mr=f'{values} या संख्यांची सरासरी किती?'
        ee=f'Sum = {sum(nums)}. Average = {sum(nums)} ÷ {size} = {answer}.'
        em=f'बेरीज = {sum(nums)}. सरासरी = {sum(nums)} ÷ {size} = {answer}.'
    elif topic == 'ratio':
        total=(a+b)*n; answer=a*n
        en=f'Divide {total} in the ratio {a}:{b}. What is the first share?'
        mr=f'{total} चे {a}:{b} या गुणोत्तरात विभाजन केल्यास पहिला हिस्सा किती?'
        ee=f'{total} × {a}/({a}+{b}) = {answer}.'; em=f'{total} × {a}/({a}+{b}) = {answer}.'
    elif topic == 'discount':
        price=n*100; answer=price*(100-p)//100
        en=f'An item priced at ₹{price} is offered at a {p}% discount. Find the selling price.'
        mr=f'₹{price} किंमतीच्या वस्तूवर {p}% सूट दिल्यास विक्री किंमत किती?'
        ee=f'Selling price = {price} × (100−{p})/100 = ₹{answer}.'
        em=f'विक्री किंमत = {price} × (100−{p})/100 = ₹{answer}.'
    elif topic == 'interest':
        principal=n*100; years=r.randint(2,6 if hard else 3); answer=principal*p*years//100
        en=f'Find the simple interest on ₹{principal} at {p}% per annum for {years} years.'
        mr=f'₹{principal} मुद्दलावर वार्षिक {p}% दराने {years} वर्षांचे सरळ व्याज किती?'
        ee=f'Simple interest = {principal} × {p} × {years}/100 = ₹{answer}.'
        em=f'सरळ व्याज = {principal} × {p} × {years}/100 = ₹{answer}.'
    elif topic == 'speed':
        hrs=b; distance=n*hrs; answer=n
        en=f'A vehicle travels {distance} km in {hrs} hours at a constant speed. Find its speed in km/h.'
        mr=f'एक वाहन {hrs} तासांत {distance} किमी अंतर समान वेगाने पार करते. त्याचा वेग किमी/तासात किती?'
        ee=f'Speed = distance/time = {distance}/{hrs} = {answer} km/h.'
        em=f'वेग = अंतर/वेळ = {distance}/{hrs} = {answer} किमी/तास.'
    elif topic == 'work':
        # Equal rates, integral duration.
        days=n*2; answer=n
        en=f'Two workers each take {days} days to finish the same job alone. How many days do they take together at unchanged rates?'
        mr=f'दोन कामगार प्रत्येकी स्वतंत्रपणे एकच काम {days} दिवसांत पूर्ण करतात. ते समान दराने एकत्र काम केल्यास किती दिवस लागतील?'
        ee=f'Combined rate = 2/{days} jobs/day. Time = {days}/2 = {answer} days.'
        em=f'एकत्रित दर = 2/{days} काम प्रतिदिन. वेळ = {days}/2 = {answer} दिवस.'
    elif topic == 'series':
        nums=[n+i*a for i in range(5)]; answer=n+5*a; values=', '.join(map(str,nums))
        en=f'What is the next term in the arithmetic sequence {values}, ...?'
        mr=f'{values}, ... या समांतर श्रेणीतील पुढील पद कोणते?'
        ee=f'Common difference = {a}; next term = {nums[-1]} + {a} = {answer}.'
        em=f'समान फरक = {a}; पुढील पद = {nums[-1]} + {a} = {answer}.'
    elif topic == 'profit':
        price=n*100; answer=price*(100+p)//100
        en=f'An item costs ₹{price}. Find the selling price for a {p}% profit on cost.'
        mr=f'एका वस्तूची खरेदी किंमत ₹{price} आहे. खरेदी किमतीवर {p}% नफा मिळवण्यासाठी विक्री किंमत किती?'
        ee=f'Selling price = {price} × (100+{p})/100 = ₹{answer}.'
        em=f'विक्री किंमत = {price} × (100+{p})/100 = ₹{answer}.'
    elif topic == 'fractions':
        denom=a+1; whole=denom*n; answer=a*n
        en=f'Find {a}/{denom} of {whole}.'; mr=f'{whole} चा {a}/{denom} भाग किती?'
        ee=f'{whole} × {a}/{denom} = {answer}.'; em=f'{whole} × {a}/{denom} = {answer}.'
    else:
        raise ValueError('Unsupported topic')
    delta=max(1,answer//12)
    options=[answer,answer+delta,answer+2*delta,max(0,answer-delta)]
    assert len(set(options))==4 and answer in options
    r.shuffle(options)
    return dict(subject='Reasoning' if topic=='series' else 'Mathematics',exam=exam,en=en,mr=mr,
                options=list(map(str,options)),correct=options.index(answer),explanation_en=ee,explanation_mr=em,
                source=f'{PREFIX} | template={topic}; seed={seed}; difficulty={difficulty}; v=1',
                fingerprint=fingerprint(en,mr),topic=topic,answer=answer)

def weighted_topics(counts):
    # Use only observed topic frequencies. A one-item prior keeps every
    # supported pattern available. The caller reports whether it used data.
    return [max(1, counts.get(t,0)) for t in TOPICS]

def choose_topic(counts,r):
    return r.choices(list(TOPICS),weights=weighted_topics(counts),k=1)[0]

def geography_drafts(en_text,mr_text,exam='All MPSC'):
    """Generate original numeric Maharashtra questions only when the two
    official language editions independently contain the same number."""
    en_text=en_text.casefold().translate(DEVA)
    mr_text=mr_text.translate(DEVA)
    specs=[
        ('districts',r'\b(\d{1,3}) districts\b',r'(\d{1,3})\s*जिल्ह्यां',
         'How many districts does Maharashtra have according to the state overview?',
         'राज्याच्या दृष्टिक्षेपानुसार महाराष्ट्रात किती जिल्हे आहेत?'),
        ('coastline',r'\b(\d{2,4})\s*[-– ]\s*kilometer[- ]long coastline',r'(\d{2,4})\s*किमी लांबीचा समुद्रकिनारा',
         'According to the state overview, how long is Maharashtra’s coastline (in km)?',
         'राज्याच्या दृष्टिक्षेपानुसार महाराष्ट्राचा समुद्रकिनारा किती किमी लांब आहे?'),
    ]
    for topic,ep,mp,en,mr in specs:
        en_matches=set(re.findall(ep,en_text));mr_matches=set(re.findall(mp,mr_text))
        if len(en_matches)!=1 or en_matches!=mr_matches:continue
        answer=int(next(iter(en_matches)))
        if answer<1:continue
        delta=max(1,answer//10)
        options=[answer-delta,answer,answer+delta,answer+2*delta]
        random.Random(answer).shuffle(options)
        yield dict(subject='Geography',exam=exam,en=en,mr=mr,options=list(map(str,options)),correct=options.index(answer),
                   explanation_en=f'The Maharashtra SDMA state overview in both languages gives the same figure: {answer}. See the official source.',
                   explanation_mr=f'महाराष्ट्र राज्य आपत्ती व्यवस्थापन प्राधिकरणाच्या दोन्ही भाषांतील राज्याच्या दृष्टिक्षेपात {answer} हा समान आकडा दिला आहे. अधिकृत स्रोत पहा.',
                   source=f'{PREFIX} | {topic}; https://sdma.maharashtra.gov.in/en/maharashtra/ ; bilingual cross-check; v=1',
                   fingerprint=fingerprint(en,mr),topic=topic,answer=answer)
