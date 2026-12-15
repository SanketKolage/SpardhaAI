import unittest
from types import SimpleNamespace
from app.local_rag import rank,query_groups,requested_language

class TutorRelevanceTests(unittest.TestCase):
    def setUp(self):
        self.source=SimpleNamespace(id=1,title='Finance Commission of India',body='Article 280 establishes the Finance Commission. It advises the President on tax revenue sharing between the Union and States.')
    def test_owner_prompt_and_bilingual_topic(self):
        q='Explain the Finance Commission under Article 280 with an example in Marathi.'
        self.assertEqual(rank(q,[self.source])[0].doc.id,1)
        self.assertEqual(requested_language(q,'en'),'mr')
        self.assertEqual(rank('कलम २८० अंतर्गत वित्त आयोग स्पष्ट करा',[self.source])[0].doc.id,1)
    def test_unrelated_topic_or_wrong_article_rejected(self):
        self.assertEqual(rank('Finance Commission Article 281',[self.source]),[])
        self.assertEqual(rank('Quantum Mars capital with an example in Marathi',[self.source]),[])
        self.assertIn((('marathi',),),query_groups('Marathi grammar in English'))
        self.assertEqual(requested_language('Marathi grammar in English','mr'),'en')
