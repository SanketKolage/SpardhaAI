"""Original Group C practice. Paper identifiers describe patterns only."""
import random, re
from functools import lru_cache
from .question_generation import PREFIX, fingerprint

CATALOG='mentrix-group-c-mains-v3'

def problems(j):
    n=30+3*j
    yield '2019 Clerk Q48', f'Five consecutive integers average {n}. Find the product of the smallest and largest.', f'सलग पाच पूर्णांकांची सरासरी {n} आहे. सर्वात लहान व सर्वात मोठ्या संख्यांचा गुणाकार किती?', n*n-4, 'The middle number is the mean.', 'मधली संख्या हीच सरासरी आहे.', f'({n} − 2) × ({n} + 2)'
    n=j+4
    yield '2019 Tax Q53', f'A cube has volume {n**3} cubic cm. Find its total surface area in square cm.', f'घनाचे घनफळ {n**3} घन सेमी आहे. त्याचे एकूण पृष्ठफळ किती चौ. सेमी आहे?', 6*n*n, f'The edge is {n} cm. Add six equal faces.', f'बाजू {n} सेमी आहे. सहा समान पृष्ठांचे क्षेत्रफळ मिळवा.', f'6 × {n} × {n}'
    d=12+2*j; h=17+j
    yield '2022 Clerk Q86', f'A rhombus has area {d*h//2} square cm and one diagonal of {d} cm. Find the other diagonal in cm.', f'समभुज चौकोनाचे क्षेत्रफळ {d*h//2} चौ. सेमी असून एक कर्ण {d} सेमी आहे. दुसरा कर्ण किती सेमी आहे?', h, 'Twice the area equals the product of the diagonals.', 'क्षेत्रफळाची दुप्पट म्हणजे कर्णांचा गुणाकार.', f'2 × {d*h//2} ÷ {d}'
    a=200+25*j;b=350+50*j
    yield '2019 Tax Q57', f'A train {a} m long passes a {b} m platform at 90 km/h. How many seconds does it take to clear the platform?', f'{a} मीटर लांब गाडी {b} मीटर लांब फलाट ताशी 90 किमी वेगाने ओलांडते. फलाट पूर्ण ओलांडण्यास किती सेकंद लागतील?', (a+b)//25, 'Add both lengths. The train travels 25 metres per second.', 'दोन्ही लांबींची बेरीज करा. वेग दर सेकंदाला 25 मीटर आहे.', f'({a} + {b}) ÷ 25'
    a=j+9
    yield '2019 Clerk Q40', f'Find the sum of the cubes of the first {a} positive integers.', f'पहिल्या {a} धन पूर्णांकांच्या घनांची बेरीज किती?', (a*(a+1)//2)**2, 'Square the sum of these integers.', 'या संख्यांच्या बेरजेचा वर्ग करा.', f'({a} × {a+1} ÷ 2)²'
    t=6+j
    yield '2018 Clerk Q22', f'Three prices average ₹{5*t*100} and are in the ratio 2:5:8. What is the lowest price in rupees?', f'तीन किमतींची सरासरी ₹{5*t*100} असून गुणोत्तर 2:5:8 आहे. सर्वात कमी किंमत किती रुपये आहे?', 200*t, 'The smallest share is two of fifteen parts of the total.', 'एकूण किमतीच्या पंधरा भागांपैकी दोन भाग ही सर्वात कमी किंमत आहे.', f'{500*t} × 3 × 2 ÷ 15'
    a=2*j+7
    yield '2022 Clerk Q88', f'Two positive integers in the ratio 3:5 have LCM {15*a}. Find the smaller integer.', f'दोन धन पूर्णांकांचे गुणोत्तर 3:5 आणि लसावी {15*a} आहे. लहान संख्या कोणती?', 3*a, 'The ratio terms are coprime. Divide the LCM by the larger term.', 'गुणोत्तरातील संख्या परस्पर मूळ आहेत. लसावीला मोठ्या पदाने भागा.', f'{15*a} ÷ 5'
    a=j+11
    yield '2021 Tax Q33', f'A number multiplied by 3/5 gives {3*a}. What would multiplying the original number by 7/5 give?', f'एका संख्येला 3/5 ने गुणल्यास {3*a} येते. मूळ संख्येला 7/5 ने गुणल्यास किती येईल?', 7*a, 'Undo the first multiplication before applying the second.', 'प्रथम मूळ संख्या काढा आणि नंतर दुसरा गुणाकार करा.', f'{3*a} × 5/3 × 7/5'
    a=7+j
    yield '2019 Tax Q52', f'At equal work rates, 8 people working 6 hours daily finish a task in {a} days. How many days would 6 people working 4 hours daily take?', f'समान कार्यक्षमतेच्या 8 व्यक्ती रोज 6 तास काम करून एक काम {a} दिवसांत पूर्ण करतात. 6 व्यक्तींना रोज 4 तास काम केल्यास किती दिवस लागतील?', a*2, 'Total person-hours stay constant.', 'एकूण मनुष्यतास समान राहतात.', f'8 × 6 × {a} ÷ (6 × 4)'
    a=12+j
    yield '2018 Tax Q54', f'How much higher is the mean of all integers from {a} to {3*a} than that from {a} to {a*2+ a%2}?', f'{a} ते {3*a} या सर्व पूर्णांकांची सरासरी {a} ते {2*a+a%2} या सर्व पूर्णांकांच्या सरासरीपेक्षा किती अधिक आहे?', a//2, 'Compare the midpoints of the two ranges.', 'दोन्ही गटांच्या मध्यबिंदूंतील फरक काढा.', f'({3*a} − {2*a+a%2}) ÷ 2'

@lru_cache(maxsize=1)
def catalog():
    rows=[]
    for j in range(20):
        for ref,en,mr,answer,ex,mx,eq in problems(j):
            if re.findall(r'\d+',en)!=re.findall(r'\d+',mr): raise ValueError('Quantity mismatch')
            delta=max(1,answer//10)
            opts=[answer,answer-delta,answer+delta,answer+2*delta]
            random.Random(f'{CATALOG}:{ref}:{j}').shuffle(opts)
            result=f' {eq} = {answer}.'
            rows.append(dict(en=en,mr=mr,subject='Mathematics',exam='Group C',
                options=list(map(str,opts)),correct=opts.index(answer),fingerprint=fingerprint(en,mr),
                explanation_en=ex+result,explanation_mr=mx+result,
                source=f'{PREFIX} | Group C mains pattern {ref}; variant={j}; catalog={CATALOG}'))
    if len({r['fingerprint'] for r in rows})!=200:raise ValueError('Duplicate questions')
    return tuple(rows)
