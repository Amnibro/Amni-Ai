import json,os,re,time
from pathlib import Path
STEPS=int(os.environ.get('AMI_ENV_STEPS','37'));MAX_S=float(os.environ.get('AMI_ENV_MAX_S','600'));STALL=3;GAP=1.0;WAIT=10.0
_S=lambda n:{'type':'string','maxLength':n}
STEP={'type':'object','properties':{'state':_S(377),'why':_S(177),'done':{'type':'boolean'},'next':{**_S(97),'minLength':1},'gives_away':{'type':'boolean'}},'required':['state','why','done','next','gives_away']}
SYS=('You act inside an interactive environment in a chat channel: a game, a menu-driven bot, or any program that answers messages. '
'Each turn you see the goal, what the environment and people have printed, and your past actions with what came back. Reply with ONLY JSON: '
'{"state":"facts you observed so far (money, energy, items, offers, limits)","next":"the exact message to send next, or empty","done":bool,"why":"one line","gives_away":bool}. '
'Send only commands whose exact syntax appears in the printed text. If you have not seen the commands yet, send the help or menu command that appears in the text. '
'Your own state is only what the environment printed in answer to your own actions; output answering other people is about them. If you do not know your state yet, use a status, balance or inventory command shown in the text. This is your own account: spending its in-game money is allowed. Read every reply before the next move, prefer free offers over paying, spend only on things that help the goal, and never repeat an action that just failed unless something changed. '
'done is true when the goal is met, the number of turns asked for is used, or nothing useful is left to try. gives_away is true if next would give, send or transfer money or items to someone else.')
def _store()->Path:return Path(os.path.expanduser(os.environ.get('AMI_HOME') or '~/.local/share/ami'))/'env_users.json'
def users()->set:
    try:return set(json.loads(_store().read_text('utf-8')))
    except Exception:return set()
def _learn(u:set)->None:
    if u-users():
        try:p=_store();p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(sorted(users()|u)),'utf-8')
        except Exception:pass
def is_env(m)->bool:return str((m or {}).get('username') or (m or {}).get('user') or '').strip().lower() in users()
def seen(cmd:str,corpus:str)->bool:
    t=str(cmd or '').strip().split(' ')[0]
    return bool(t) and bool(re.search(r'(?<![^\s(`"\'/])'+re.escape(t)+r'(?![^\s)`"\',.;:!?/])',corpus))
def _j(raw:str)->dict:
    try:d=json.loads(raw[raw.index('{'):raw.rindex('}')+1]);return d if isinstance(d,dict) else {}
    except Exception:return {}
def lines(rows:list)->str:
    by={x.get('id'):x for x in rows}
    return '\n'.join(f"{x.get('user')}"+(f" (answering {by[x['reply_to']].get('user')}: {str(by[x['reply_to']].get('text') or '')[:47]!r})" if x.get('reply_to') in by else '')+f": {x.get('text')}" for x in rows)
def reference(rows:list,n:int=2)->str:
    return '\n---\n'.join(str(x.get('text') or '')[:2777] for x in sorted(rows,key=lambda x:-len(str(x.get('text') or '')))[:n])
def run(h,ch:str,m:dict,goal:str,chat,me:str='',owner:bool=False,turns:int=0,rows=())->dict:
    rows=list(rows or []);history=lines(rows);ref=reference(rows);t0=time.time();log=[];bots={str(x).strip().lower() for x in [me,*os.environ.get('AMI_PEERS','').split(',')] if str(x).strip()};corpus='\n'.join(str(x.get('text') or '') for x in rows if str(x.get('user') or '').lower() not in bots)+'\n'+goal;stall=0;env=set();why='';cap=min(STEPS,turns*2+3) if turns else STEPS;state=''
    def out(a):return '\n'.join(f'> {x["cmd"]}\n{x["obs"][:1777] if i>=len(log)-3 else x["obs"][:177]}' for i,x in enumerate(log))
    while True:
        if len(log)>=cap:why=f'step cap ({cap})';break
        if time.time()-t0>=MAX_S:why='time cap';break
        if stall>=STALL:why='dead end';break
        u=f'GOAL from {m.get("username") or "the user"}: {goal}\nSTEPS {len(log)}/{cap}'+(f', turns asked: {turns}' if turns else '')+(f'\nLONGEST OUTPUTS PRINTED IN THE CHANNEL (likely help or menus):\n{ref}' if ref else '')+f'\nCHANNEL TEXT BEFORE YOU STARTED (newest last; output answering someone else describes their account, not yours):\n{history[-2777:]}'+(f'\nYOUR ACTIONS AND WHAT CAME BACK:\n{out(log)[-7777:]}' if log else '')+(f'\nYOUR STATE NOTES: {state}' if state else '')
        try:d=_j(chat([{'role':'system','content':SYS},{'role':'user','content':u}],STEP))
        except Exception as e:why=f'model error {type(e).__name__}';break
        state=str(d.get('state') or state)[:377];nxt=' '.join(str(d.get('next') or '').split());os.environ.get('AMI_ENV_DEBUG') and print('ENV STEP',json.dumps(d,ensure_ascii=False)[:377],flush=True)
        if d.get('done') and not any(x.get('sent') for x in log):log.append({'cmd':'(done)','obs':'(not accepted: you have not acted yet, so your own state is unknown; nothing printed for other people is yours)','sent':False});stall+=1;continue
        if d.get('done'):why='done';break
        if not nxt:log.append({'cmd':'(nothing)','obs':'(you chose no action but the goal is not done: send a command from the printed text, or set done if nothing useful is left)','sent':False});stall+=1;continue
        if d.get('gives_away') and not owner:log.append({'cmd':nxt,'obs':'(not sent: giving money or items away needs the owner to ask)','sent':False});stall+=1;continue
        if nxt[:1] in '{[' or _j(nxt):log.append({'cmd':nxt[:77],'obs':'(not sent: next must be the plain command text, not JSON)','sent':False});stall+=1;continue
        if not seen(nxt,corpus):log.append({'cmd':nxt,'obs':'(not sent: that command never appeared in the printed text; use one that did)','sent':False});stall+=1;continue
        ps=[x for x in log if x.get('sent')][-2:]
        if len(ps)==2 and all(x['cmd']==nxt for x in ps) and ps[0]['obs']==ps[1]['obs']:log.append({'cmd':nxt,'obs':'(not sent: same action, same result twice; change approach)','sent':False});stall+=1;continue
        time.sleep(GAP);r=h.post(ch,nxt);mid=(r or {}).get('message_id') if isinstance(r,dict) else None
        got=h.wait_reply(ch,mid,WAIT,users=env) if mid else []
        obs='\n'.join(str(x.get('content') or x.get('text') or '') for x in got).strip();env|={str(x.get('username') or x.get('user') or '').lower() for x in got}
        stall=0 if obs and obs!=(ps[-1]['obs'] if ps else '') else stall+1
        log.append({'cmd':nxt,'obs':obs or '(no reply yet)','sent':True});corpus+='\n'+obs
    _learn({x for x in env if x and x!=(me or '').lower()})
    return {'end':why,'log':log,'state':state,'secs':round(time.time()-t0,1)}
def report(r:dict,goal:str,chat)->str:
    sent=[x for x in r['log'] if x.get('sent')] or r['log']
    if not sent:return ''
    u=f'GOAL: {goal}\nENDED: {r["end"]}\nSTATE NOTES: {r["state"]}\nACTIONS AND REPLIES:\n'+'\n'.join(f'> {x["cmd"]}\n{x["obs"][:477]}' for x in sent[-7:])
    try:return str(chat([{'role':'system','content':'You are the player. Write a short plain-text progress note (1-3 sentences) in first person to the person who asked: what you did, the outcome using only numbers that appear in the replies, and what is next if the goal is not met. No JSON, no lists of commands, no quotes of the replies.'},{'role':'user','content':u}],None) or '').strip()
    except Exception:return ''
