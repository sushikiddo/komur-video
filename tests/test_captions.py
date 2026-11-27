from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import captions
import build


def test_groups_follow_pauses_punctuation_and_keep_every_token():
    tokens = [('Bir',0,.1),('sınır',.12,.3),('var.',.31,.5),('Ama',.9,1),('uzayın',1.01,1.2),('sonu',1.21,1.4),('değil.',1.41,1.7)]
    groups = captions.group(tokens)
    assert [t for g in groups for t in g] == tokens
    assert [x[0] for x in groups[0]] == ['Bir','sınır','var.']
    assert groups[1][0][0] == 'Ama'


def test_group_does_not_strand_connector_or_drop_long_word():
    tokens = [(w,i*.2,i*.2+.15) for i,w in enumerate('Bugün tam bu noktada çok önemli bir açıklama var'.split())]
    assert all(g[-1][0] not in ('bir','çok') for g in captions.group(tokens))
    assert captions.group([('gözlemlenebilir',0,1)]) == [[('gözlemlenebilir',0,1)]]


def test_untimed_and_timed_captions_keep_tags_out():
    assert '[curious]' not in ' '.join(build.chunks('[curious] Bir sınır var. Ama bu son değil.'))
    scene = {'start':0,'dur':2,'speech':1.5,'visual':'none','text':'Bir sınır var.',
             'wt':[('Bir',0,.3),('sınır',.32,.6),('var.',.7,1)]}
    assert build.timed_chunks(scene)[0][:3] == ('Bir sınır var.',0,2)


def test_sentence_tails_do_not_strand_question_particle_or_final_verb():
    for text,last in [('Uzayın ucunda bir duvara çarpar mı?',['çarpar','mı?']),
                      ('Rokete kapı zili takmaya gerek yokmuş.',['gerek','yokmuş.'])]:
        tokens=[(w,i*.3,i*.3+.25) for i,w in enumerate(text.split())]
        groups=captions.group(tokens)
        assert [t[0] for t in groups[-1]]==last
        assert [t for group in groups for t in group]==tokens
    separate=[('Bu',0,.2),('cümle',.2,.5),('bitti.',.5,.8),('Evet.',.9,1.2)]
    assert captions.group(separate)[-1]==[separate[-1]]
