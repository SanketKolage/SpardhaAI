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
            self.assertEqual(p['response_format'],{'type':'json_object'})
            _,_,fallback=f.build_request('openrouter','openrouter/free','fake','Godavari?',self.ev,'en',structured=False)
            self.assertNotIn('response_format',fallback)
            self.assertEqual(fallback['provider'],p['provider'])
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
    def test_numbered_source_span_and_marathi_citation(self):
        ev=[{'id':12,'excerpt':'Article 280 establishes the Finance Commission. It advises the President on tax revenue sharing.'}]
        good={'answer':'वित्त आयोगाची स्थापना कलम २८० नुसार होते. [१२]','evidence':[{'id':'१२','span':'१'}]}
        parsed,reason=f.validate_with_reason(json.dumps(good),ev)
        self.assertIsNone(reason)
        self.assertTrue(parsed[0].endswith('[12]'))
        self.assertEqual(parsed[1][0]['supporting_quotes'],['Article 280 establishes the Finance Commission.'])
        good['answer']='वित्त आयोगाची स्थापना कलम २८० नुसार होते.'
        self.assertTrue(f.validate(json.dumps(good),ev)[0].endswith('[12]'))
        for bad,reason in [
          ({'answer':'Wrong [12]','evidence':[{'id':12,'span':99}]},'unknown_evidence_span'),
          ({'answer':'Wrong [999]','evidence':[{'id':12,'span':1}]},'unknown_answer_source'),
          ({'answer':'Wrong [12]','evidence':[{'id':99,'span':1}]},'unknown_evidence_source'),
          ({'answer':'Wrong [12]','evidence':[{'id':12,'quote':'A made up passage.'}]},'evidence_quote_not_found'),
          ({'answer':'','evidence':[]},'model_reported_insufficient_evidence'),
          ({'answer':'Claim [12]','evidence':[]},'evidence_missing_or_invalid')]:
            self.assertEqual(f.validate_with_reason(json.dumps(bad),ev),(None,reason))
        self.assertEqual(f.validate_with_reason('not json',ev),(None,'invalid_json'))
        self.assertEqual(f.validate_with_reason(json.dumps({'answer':'No citations','evidence':[{'id':12,'span':1},{'id':13,'span':1}]}),ev+[{'id':13,'excerpt':'Another actual source sentence.'}]),(None,'answer_citations_missing'))
    def test_provider_order_and_fallback_before_retry(self):
        env={'ENABLE_FREE_AI':'true','OPENROUTER_API_KEY':'one','GEMINI_API_KEY':'two','GEMINI_FREE_PROJECT_CONFIRMED':'true'}
        with patch.dict(os.environ,env,clear=True):
            providers=f.providers()
            self.assertEqual([p[0] for p in providers],['openrouter','gemini'])
            os.environ['FREE_AI_PRIMARY']='gemini'
            self.assertEqual([p[0] for p in f.providers()],['gemini','openrouter'])
        good=('Verified [7]',self.ev)
        for failure in ['application_provider_quota','provider_rate_limited','provider_authentication_rejected','provider_network_or_timeout','provider_cooldown','response_failed_citation_validation','structured_format_unavailable']:
            failed={'category':failure,'validation_reason':'invalid_json' if failure=='response_failed_citation_validation' else None}
            with patch.object(f,'attempt_generation',side_effect=[(None,failed),(good,{'category':'validated_generation'})]) as attempt:
                parsed,selected,trace=f.routed_generation(providers,'Question',self.ev,'en')
                self.assertEqual((parsed,selected),(good,'gemini'))
                self.assertEqual([x['provider'] for x in trace],['openrouter','gemini'])
                self.assertEqual(attempt.call_count,2)
                self.assertNotIn('one',json.dumps(trace))
        with patch.object(f,'attempt_generation',side_effect=[(None,{'category':'response_failed_citation_validation','validation_reason':'invalid_json'}),(None,{'category':'application_provider_quota'}),(good,{'category':'validated_generation'})]) as attempt:
            parsed,selected,trace=f.routed_generation(providers,'Question',self.ev,'en')
            self.assertEqual(selected,'openrouter')
            self.assertEqual(len(trace),3)
            self.assertEqual(attempt.call_count,3)
        with patch.object(f,'attempt_generation',side_effect=[(None,{'category':'provider_rate_limited'}),(None,{'category':'application_provider_quota'})]) as attempt:
            parsed,selected,trace=f.routed_generation(providers,'Question',self.ev,'en')
            self.assertIsNone(parsed)
            self.assertEqual(attempt.call_count,2)
    def test_retry_after_respected(self):
        from urllib.error import HTTPError
        err=HTTPError('https://openrouter.ai',429,'rate limited',{'Retry-After':'600'},None)
        self.assertEqual(f.cooldown_seconds(err,'provider_rate_limited'),601)
        self.assertEqual(f.cooldown_seconds(err,'provider_authentication_rejected'),900)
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
