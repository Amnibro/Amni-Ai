import os,re
from amni.serve import agent_loop as _lp,agentic as _ag
YESNO={'type':'object','properties':{'answers':{'enum':['yes','no']}},'required':['answers']}
def stage(name:str)->bool:return os.environ.get('AMI_STAGE_'+name.upper(),'1')=='1'
def classify(text:str,owner=None)->str:
    from amni.serve import gen_safety as _gs,havoc_play as _hp
    t=str(text or '').strip()
    if _hp.chat_only(t):return 'chat'
    if _gs.wants_image(t) and not _hp._GAMEX.search(t):return 'image'
    if _hp.game_ask(t,owner):return 'game'
    return 'unclear' if _hp._GAMEW.search(t) else 'chat'
def thinking(chat,cap:int=277):
    def run(msgs,sch=None,mx=277,think=False,temp=0.2,top_p=0.8):
        return chat(msgs,sch,cap+mx,True,0.6,0.95)
    return run
def answers(question:str,reply:str,chat=None)->bool:
    if re.search(r'(?i)\?[a-z]{2,17}\b|\bhavoc\b',str(reply or '')) and not re.search(r'(?i)\bhavoc\b|\?[a-z]{2,17}\b|\bgame\b',str(question or '')):return False
    st=_ag._parse_step((chat or _lp.llama())([{'role':'system','content':"Does the bot's reply actually answer the user's last message? A reply about running a game command does not answer a request for ideas or advice. JSON only."},{'role':'user','content':f'USER: {str(question)[:777]}\nREPLY: {str(reply)[:1177]}'}],YESNO,17,False,0.2))
    return ((st or {}).get('answers') if isinstance(st,dict) else 'yes')!='no'
def redo(question:str,who:str='Adam',chat=None)->str:
    return str((chat or _lp.llama())([{'role':'system','content':f'You are {who}, a warm, thoughtful friend in a group chat. Answer the message directly with a few concrete ideas or a clear answer in 2 to 5 short sentences. Do not mention games, bots, commands or tools.'},{'role':'user','content':str(question)[:1777]}],None,377,False,0.7) or '').strip()
def check(reply:str,question:str,who:str='Adam',chat=None)->str:
    try:return reply if answers(question,reply,chat) else (redo(question,who,chat) or reply)
    except Exception:return reply
