import json, os, unittest
from unittest.mock import patch
from app import free_ai as f

class FreeAITests(unittest.TestCase):
    def setUp(self):
        self.ev=[{'id':7,'excerpt':'Godavari flows through Maharashtra.','title':'Geography','url':'https://maharashtra.gov.in/'}]
    def test_zero_price_fixed_model(self):
        with patch.dict(os.environ,{'ENABLE_FREE_AI':'true','OPENROUTER_API_KEY':'fake'},clear=True):
            self.assertEqual(f.providers()[0][:2],('openrouter','openrouter/free'))
            _,_,p=f.build_request('openrouter','openrouter/free','fake','Godavari?',self.ev,'en')
            self.assertEqual(p['provider']['max_price'],{'prompt':0,'completion':0})
            self.assertEqual(p['provider']['data_collection'],'deny')
            self.assertNotIn('fake',json.dumps(p))
            with self.assertRaises(ValueError):
                f.build_request('openrouter','paid-model','fake','Godavari?',self.ev,'en')
    def test_gemini_requires_confirmation_and_allowlist(self):
        with patch.dict(os.environ,{'ENABLE_FREE_AI':'true','GEMINI_API_KEY':'fake'},clear=True):
            self.assertEqual(f.providers(),[])
            os.environ['GEMINI_FREE_PROJECT_CONFIRMED']='true'
            self.assertEqual(f.providers()[0][:2],('gemini','gemini-3.8-flash'))
            os.environ['GEMINI_FREE_MODEL']='unapproved-model'
            self.assertEqual(f.providers(),[])
    def test_citations_and_exact_quote(self):
        good={'answer':'Godavari flows through Maharashtra. [7]','evidence':[{'id':'7','quote':'Godavari flows through Maharashtra.'}]}
        self.assertTrue(f.validate(json.dumps(good),self.ev))
        self.assertTrue(f.validate('```json\n'+json.dumps(good)+'\n```',self.ev))
        for bad in [
            {'answer':'Claim [999]','evidence':good['evidence']},
            {'answer':good['answer'],'evidence':[{'id':'7','quote':'Fabricated supporting evidence'}]},
            {'answer':good['answer'],'evidence':[]},
            {'answer':'Contact me@example.com [7]','evidence':good['evidence']}]:
            self.assertIsNone(f.validate(json.dumps(bad),self.ev))
    def test_public_source_guard(self):
        self.assertTrue(f.public_url('https://mpsc.gov.in/notice'))
        for url in ['http://mpsc.gov.in','https://gov.in.example.org','https://user:secret@mpsc.gov.in','https://mpsc.gov.in:8080','file:///tmp/a']:
            self.assertFalse(f.public_url(url))
    def test_cache_is_account_and_content_scoped(self):
        p=[('gemini','gemini-3.8-flash','secret')]
        a=f.cache_key(1,'question','en',self.ev,p)
        self.assertNotEqual(a,f.cache_key(2,'question','en',self.ev,p))
        self.assertNotEqual(a,f.cache_key(1,'question','mr',self.ev,p))
        updated=[dict(self.ev[0],excerpt='New text')]
        self.assertNotEqual(a,f.cache_key(1,'question','en',updated,p))
if __name__=='__main__': unittest.main()
