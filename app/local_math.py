"""Bounded, audited arithmetic tutor. No eval, model calls, or external APIs.

Only explicit complete calculation prompts are accepted. Results are
mathematical calculations, not official PYQ key attestations. Exact reviewed
question matches and conflicts retain precedence in the tutor endpoint.
"""
from fractions import Fraction
import ast
import re
import unicodedata
DIGITS=str.maketrans('०१२३४५६७८९','0123456789')
NUM=r'[+-]?\d{1,9}(?:\.\d{1,6})?'
PERCENT_EN=re.compile(rf'(?i)^(?:what is |calculate |find )?({NUM})\s*(?:%|percent|per cent)\s+of\s+({NUM})$')
PERCENT_MR=re.compile(rf'^({NUM})\s*(?:च्या|चे|चा|ची)\s*({NUM})\s*(?:%|टक्के)(?:\s+किती(?:\s+आहेत?|\s+होतील)?)?$')
AVG_EN=re.compile(r'(?i)^(?:what is the |calculate the |find the |what is |calculate |find )?(?:average|mean)\s+(?:of\s+)?(.+)$')
AVG_MR=re.compile(r'^(.+?)\s*(?:ची|यांची|चीच)?\s*सरासरी(?:\s+किती(?:\s+आहे)?)?(?:\s+काढा)?$')
def bounded(x):
    if abs(x.numerator)>10**24 or x.denominator>10**18:raise ValueError('calculation bounds')
    return x

def fmt(x):
    if x.denominator==1:return str(x.numerator)
    # Exact terminating decimals only; otherwise give an explicit fraction.
    n=x.denominator
    for d in (2,5):
        while n%d==0:n//=d
    if n==1:
        sign='-' if x<0 else '';x=abs(x);whole=x.numerator//x.denominator;r=x.numerator%x.denominator;digits=[]
        while r and len(digits)<18:
            r*=10;digits.append(str(r//x.denominator));r%=x.denominator
        if not r:return sign+str(whole)+('.'+''.join(digits) if digits else '')
    return f'{x.numerator}/{x.denominator}'

def calc_ast(expr):
    if len(expr)>120 or not re.fullmatch(r'[0-9.()+*/\- \t]+',expr) or not re.search(r'[+*/\-]',expr) or '**' in expr or '//' in expr:return None
    tree=ast.parse(expr,mode='eval')
    if sum(1 for _ in ast.walk(tree))>40:raise ValueError('too complex')
    steps=[]
    def visit(x,depth=0):
        if depth>12:raise ValueError('too complex')
        if isinstance(x,ast.Constant) and type(x.value) in (int,float):
            raw=ast.get_source_segment(expr,x)
            if not raw or not re.fullmatch(r'\d{1,9}(?:\.\d{1,6})?',raw):raise ValueError('input bounds')
            return bounded(Fraction(raw))
        if isinstance(x,ast.UnaryOp) and isinstance(x.op,(ast.UAdd,ast.USub)):
            v=visit(x.operand,depth+1);return bounded(-v if isinstance(x.op,ast.USub) else v)
        if not isinstance(x,ast.BinOp):raise ValueError('unsupported expression')
        a,b=visit(x.left,depth+1),visit(x.right,depth+1)
        if isinstance(x.op,ast.Add):v=a+b;op='+'
        elif isinstance(x.op,ast.Sub):v=a-b;op='−'
        elif isinstance(x.op,ast.Mult):v=a*b;op='×'
        elif isinstance(x.op,ast.Div):v=a/b;op='÷'
        else:raise ValueError('unsupported operation')
        bounded(v);steps.append(f'{fmt(a)} {op} {fmt(b)} = {fmt(v)}');return v
    ans=visit(tree.body)
    if not steps:return None
    return ans,steps

def local_calculation(question,language):
    mr=language=='mr'
    q=unicodedata.normalize('NFC',question).translate(DIGITS).strip().rstrip('?？').strip()
    if len(q)>160:return None
    result=None;steps=[]
    try:
        m=PERCENT_EN.fullmatch(q)
        if m:
            pct,value=map(Fraction,m.groups());result=bounded(value*pct/100)
            steps=[f'{fmt(value)} × {fmt(pct)}/100 = {fmt(result)}']
        elif (m:=PERCENT_MR.fullmatch(q)):
            value,pct=map(Fraction,m.groups());result=bounded(value*pct/100)
            steps=[f'{fmt(value)} × {fmt(pct)}/100 = {fmt(result)}']
        elif (m:=AVG_EN.fullmatch(q)) or (m:=AVG_MR.fullmatch(q)):
            raw=m.group(1).strip()
            # Reject ambiguous spaces/thousands separators and free-form text.
            seq=[x.strip() for x in raw.split(',')]
            if not 2<=len(seq)<=20 or not all(re.fullmatch(NUM,x) for x in seq):return None
            vals=list(map(Fraction,seq));total=bounded(sum(vals));result=bounded(total/len(vals))
            steps=[('बेरीज / ' if mr else 'Sum: ')+' + '.join(fmt(x) for x in vals)+f' = {fmt(total)}',
                   ('सरासरी: ' if mr else 'Mean: ')+f'{fmt(total)} ÷ {len(vals)} = {fmt(result)}']
        else:
            expr=re.sub(r'(?i)^(?:what is|calculate|evaluate|find)\s+','',q)
            expr=re.sub(r'^(?:गणना करा|सोडवा)\s*[:：]?\s*','',expr)
            expr=re.sub(r'\s+(?:किती(?:\s+आहे)?|सोडवा)$','',expr).strip()
            expr=expr.replace('×','*').replace('÷','/').replace('−','-')
            parsed=calc_ast(expr)
            if parsed is None:return None
            result,steps=parsed
    except (ValueError,ZeroDivisionError,SyntaxError,OverflowError,RecursionError):return None
    if result is None:return None
    note='ही स्वतंत्र गणना आहे; अधिकृत प्रश्नपत्रिकेच्या उत्तरतालिकेची पडताळणी नाही.' if mr else 'This is a direct calculation, not verification of an official exam answer key.'
    heading='गणना केलेले उत्तर: ' if mr else 'Calculated answer: '
    return {'mode':'local_calculated','retrieval':'deterministic_arithmetic','answer':heading+fmt(result)+'\n'+'\n'.join(steps)+'\n'+note,'citations':[]}
