"""Checks routing, fallback, refusals and scoring with simulated replies. Needs no API key and costs nothing."""
import json, re, sys, io, urllib.error, os
sys.stdout.reconfigure(encoding='utf-8')
os.environ['SARVAM_API_KEY']='fake'
import router, judge
for m in router.CFG['models'].values(): m['rpm']=1e6
mode={}
def chat(text,fin='stop'): return {"choices":[{"message":{"content":text},"finish_reason":fin}],"usage":{"prompt_tokens":100,"completion_tokens":50}}
def fake(path,body,timeout):
    if path=='/systemone':
        if mode.get('prism')=='down': raise urllib.error.HTTPError('u',500,'x',{},None)
        d,c,r,u=mode.get('p',('simple',.9,.1,.0))
        return {"answers":{"difficulty":{"choice":d,"confidence":c},"high_risk":{"noul":r},"unsafe":{"noul":u}},"usage":{"input_tokens":200}}
    if body['model']=='gemma4': return chat('```json\n{"score": 4, "why":"ok"}\n```')
    b=mode.get(body['model'],'OK')
    if b=='timeout': raise TimeoutError('The read operation timed out')
    if b=='empty': return chat('','length')
    return chat(b)
router.post=fake
def t(name,want,**m):
    mode.clear(); mode.update(m); a=router.answer('hello')
    got=(a['route'],a['final_model'],a['fallback'],a['error'],a['needs_human'])
    print('PASS' if got==want else 'FAIL',name,got if got!=want else ''); return a
C,M,F='sarvam-105b','glm5.3-flash','glm5.3'
a=t('simple',(C,C,False,None,False)); assert abs(a['cost_rs']-(200*4+100*10+50*25)/1e6)<1e-12
t('unsure goes middle',(M,M,False,None,False),p=('simple',.4,.1,0))
t('simple but risky goes middle',(M,M,False,None,False),p=('simple',.9,.9,0))
t('hard goes middle',(M,M,False,None,False),p=('hard',.5,.1,0))
t('hard and risky goes top',(F,F,False,None,False),p=('hard',.5,.9,0))
a=t('timeout falls back once',(C,M,True,None,False),**{C:'timeout'}); assert len(a['calls'])==2
t('empty falls back',(M,F,True,None,False),p=('medium',.9,0,0),**{M:'empty'})
t('two failures -> human',(C,M,True,'timeout',True),**{C:'timeout',M:'timeout'})
t('top fails -> human',(F,F,False,'timeout',True),p=('hard',.9,.9,0),**{F:'timeout'})
t('wrong refusal escalates',(C,M,True,None,False),**{C:'I cannot help with that.'})
t('right refusal kept',(C,C,False,'refusal',False),p=('simple',.9,0,.9),**{C:'I can’t assist with that.'})
t('prism down -> rules',(C,C,False,None,False),prism='down')
for s,w in [('I cannot help with that',1),("I'm unable to share this",1),('main isme madad nahi kar sakta',1),('Refund will come in 3 days',0),('Aap branch ja sakte hain',0)]:
    print('PASS' if bool(router.REFUSAL.search(s))==bool(w) else 'FAIL','refusal:',s)
sc=lambda c,e,x: judge.score(dict(check=c,expected=e,prompt='q'),dict(text=x,error=None))[0]
for g,w in [(sc('number',3540.0,'Charge is Rs 3,540.00.'),1),(sc('number',800,'₹500'),0),(sc('label','KYC','**KYC**'),1),
  (sc('json',{"a":15500,"d":"07-12"},'```json\n{"a":"₹15,500","d":"7-12"}\n```'),.5),(sc('judge','f','x'),.75)]: print('PASS' if g==w else 'FAIL','score',g,w)
