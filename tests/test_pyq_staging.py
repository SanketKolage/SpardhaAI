"""Synthetic fixtures only: exercise private staging safeguards offline."""
from io import BytesIO
import json
import zipfile
import unittest
from scripts.prepare_pyq_staging import prepare

def fixture(tamper=None):
    inventory=[];viewers=[]
    for y in (2018,2019,2021,2022,2023,2024,2025):
        for n in range(1,101):
            inventory.append({'year':str(y),'number':n,'booklet':'A','status':'cancelled','source':f'{y} paper.pdf','key':f'{y} key.pdf','page':3,'key_answer_zero_based':None})
            viewers.append({'year':y,'question_number':n,'source_paper':f'{y} paper.pdf','supplied_key':f'{y} key.pdf','booklet':'A','publisher_viewer_agrees':None,'supplied_answer_index':None,'mirror_answer_index':None})
    p=inventory[0];p.update(status='source_matched',key_answer_zero_based=1)
    v=viewers[0];v.update(supplied_answer_index=1,mirror_answer_index=1)
    record={'year':'2018','question_number':1,'booklet':'A','source_file':p['source'],'key_source':p['key'],'page_number':3,'key_page':1,
            'paper_sha':'a'*64,'key_sha':'b'*64,'fingerprint':'c'*64,'publishable':False,'owner_review_required':True,'owner_certified':False,
            'correct':1,'key_entry':'1 2 1 3 4','en':'Synthetic question only','mr':'केवळ चाचणी प्रश्न',
            'options_en':['alpha','beta','gamma','delta'],'options_mr':['एक','दोन','तीन','चार'],'options':['alpha / एक','beta / दोन','gamma / तीन','delta / चार'],
            'answer_key_evidence':{'status':'supplied_and_public_mirror_agree_publisher_viewer_not_located','binary_hash_authenticated':False}}
    if tamper:tamper(record,p,v)
    data=BytesIO()
    with zipfile.ZipFile(data,'w') as z:
        for name,obj in [('paired-paper-inventory.json',inventory),('mpsc-publisher-viewer-reconciliation.json',{'records':viewers}),('SpardhaAI-PYQ-private-batch-28.json',{'records':[record]}),('SpardhaAI-PYQ-private-diagrams-batch-28.json',{'records':[]})]:
            z.writestr(name,json.dumps(obj))
    return zipfile.ZipFile(data)

class StagingTests(unittest.TestCase):
    def test_private_staging_output(self):
        with fixture() as z:c,m=prepare(z,'28')
        self.assertEqual(len(c),1)
        self.assertEqual(m['summary']['cancelled'],699)
        self.assertEqual(m['summary']['publication_records'],0)
        self.assertTrue(all(not r['publishable'] and r['owner_review_required'] for r in m['records']))
        self.assertEqual(c[0]['suggested_answer_index'],1)
        self.assertIn('PRIVATE candidate only',c[0]['note'])

    def test_reject_unapproved_or_inconsistent_inputs(self):
        cases=[
            lambda r,p,v:r.update(publishable=True),
            lambda r,p,v:r.update(owner_review_required=False),
            lambda r,p,v:r.update(correct=0),
            lambda r,p,v:r.update(booklet='B'),
            lambda r,p,v:r.update(options=['x','x','y','z']),
            lambda r,p,v:r['answer_key_evidence'].update(binary_hash_authenticated=True),
            lambda r,p,v:v.update(publisher_viewer_agrees=True,publisher_answer_index=0),
            lambda r,p,v:r.update(paper_sha='invalid'),
            lambda r,p,v:p.update(status='cancelled'),
        ]
        for i,tamper in enumerate(cases):
            with self.subTest(case=i),fixture(tamper) as z,self.assertRaises(ValueError):
                prepare(z,'28')

if __name__=='__main__':unittest.main()
