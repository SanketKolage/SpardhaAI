import math,re
from app.mains_patterns import catalog
def test_mains_answers_from_prompts():
    rows=catalog()
    assert len(rows)==200
    for i,row in enumerate(rows):
        x=list(map(int,re.findall(r'\d+',row['en'])))
        k=i%10
        if k==0:a=(x[0]-2)*(x[0]+2)
        elif k==1:a=6*round(x[0]**(1/3))**2
        elif k==2:a=x[0]*2/x[1]
        elif k==3:a=(x[0]+x[1])*3.6/x[2]
        elif k==4:a=sum(n**3 for n in range(1,x[0]+1))
        elif k==5:a=3*x[0]*x[1]/sum(x[1:])
        elif k==6:a=x[2]/x[1]
        elif k==7:a=x[2]*x[1]*x[3]/(x[0]*x[4])
        elif k==8:a=math.prod(x[:3])/math.prod(x[3:])
        else:a=(x[1]+x[0]-x[2]-x[3])/2
        assert len(set(row['options']))==4
        assert math.isclose(int(row['options'][row['correct']]),a)
        for lang in ('mr','en'):
            assert row['explanation_'+lang].endswith('= '+str(round(a))+'.')
