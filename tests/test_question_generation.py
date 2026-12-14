import random
import re
import unittest
from app.question_generation import TOPICS,build,detect_topics,geography_drafts,generated,choose_topic

class TestQuestionGeneration(unittest.TestCase):
    def test_templates_1000_cases(self):
        for topic in TOPICS:
            for seed in range(100):
                q=build(topic,seed)
                self.assertEqual(q,build(topic,seed))
                self.assertEqual(len(set(q['options'])),4)
                self.assertEqual(int(q['options'][q['correct']]),q['answer'])
                self.assertTrue(re.search('[\u0900-\u097f]',q['mr']))
                self.assertTrue(generated(q['source']))
                # Independently solve each generated stem rather than simply
                # verifying that the stored correct index exists.
                n=list(map(int,re.findall(r'\d+',q['en'])))
                if topic=='percentage':ans=n[0]*n[1]//100
                elif topic=='average':ans=sum(n)//len(n)
                elif topic=='ratio':ans=n[0]*n[1]//(n[1]+n[2])
                elif topic=='discount':ans=n[0]*(100-n[1])//100
                elif topic=='interest':ans=n[0]*n[1]*n[2]//100
                elif topic=='speed':ans=n[0]//n[1]
                elif topic=='work':ans=n[0]//2
                elif topic=='series':ans=n[-1]+n[-1]-n[-2]
                elif topic=='profit':ans=n[0]*(100+n[1])//100
                elif topic=='fractions':ans=n[0]*n[2]//n[1]
                self.assertEqual(ans,q['answer'],(topic,seed,q))
    def test_observed_topics(self):
        self.assertEqual(detect_topics('Find the discount percentage','सूट किती?'),'discount')
        self.assertEqual(detect_topics('Find average','सरासरी'),'average')
        self.assertIsNone(detect_topics('river in Maharashtra','नदी'))
        r=random.Random(12)
        self.assertGreater(sum(choose_topic({'average':100},r)=='average' for _ in range(100)),85)
    def test_bilingual_source_agreement(self):
        en='Maharashtra has a 720-kilometer-long coastline and 36 districts.'
        mr='महाराष्ट्राला 720 किमी लांबीचा समुद्रकिनारा लाभला आहे. राज्याची 36 जिल्ह्यांमध्ये विभागणी केली आहे.'
        self.assertEqual(len(list(geography_drafts(en,mr))),2)
        self.assertEqual(len(list(geography_drafts(en,mr.replace('36','35').replace('720','721')))),0)

if __name__=='__main__':unittest.main()

class TestLiveFactExtraction(unittest.TestCase):
    def test_marathi_district_total_not_heatwave_subset(self):
        from types import SimpleNamespace
        from app.live_knowledge import state_fact
        body='महाराष्ट्र भारताच्या पश्चिम व मध्य द्वीपकल्पीय प्रदेशात वसलेला आहे. प्रशासकीयदृष्ट्या राज्याची सहा महसूल विभाग आणि 36 जिल्ह्यांमध्ये विभागणी करण्यात आली आहे. महाराष्ट्रातील 15 जिल्हे उष्णतेच्या लाटेच्या दृष्टीने अतिसंवेदनशील असतात.'
        d=SimpleNamespace(id='live-mh_mr',language='mr',title='SDMA',url='https://sdma.maharashtra.gov.in/महाराष्ट्र/',body=body,source_reference='test fixture')
        result=state_fact('महाराष्ट्रात किती जिल्हे आहेत?','mr',[d])
        self.assertIn('36',result['answer'])
        self.assertNotIn('15',result['answer'])
        self.assertIsNone(state_fact('महाराष्ट्रात उष्णतेच्या लाटेचे किती जिल्हे आहेत?','mr',[d]))
        self.assertIsNone(state_fact('महाराष्ट्रात किती जिल्हे आहेत?','mr',[SimpleNamespace(**{**vars(d),'body':'महाराष्ट्रातील 15 जिल्हे उष्णतेच्या लाटेच्या दृष्टीने अतिसंवेदनशील असतात.'})]))
