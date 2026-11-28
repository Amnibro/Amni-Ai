import importlib.util,json,os,re,subprocess,sys,tempfile,threading,time
from pathlib import Path
HAVOC_HELP="""**Havoc commands**
**Economy**
`?fish` · go fishing (needs a fishing pole from the shop; 1 energy, the least risk of the hospital); catches go in your Backpack
`?mine` · go mining (needs a pickaxe from the shop; 2 energy); finds go in your Backpack
`?hunt small` / `?hunt big` · go hunting (needs a gun from the shop; 2 or 3 energy)
`?sell <item> [amount|all]` / `?sell <category>` / `?sell all` / `?sell settings` · sell from your Backpack; categories: trash, common, rare, epic, legendary (selling all keeps legendaries unless you change it in settings)
`?shop` / `?shop <number>` · see what's for sale and buy it by number
`?daily` · claim your daily cash (it grows with your streak)
`?money` (also `?bank`, `?balance`, `?stats`) · your cash, energy and Backpack
`?energy` · how much energy you have and when it refills
`?give <user> <amount>` (also `?zelle`) · send someone cash
**Fun**
`?wheel [free|paid]` (also `?spin`) · spin the prize wheel
`?bet <coin|rps|dice|wheel> <amount|all>` · bet your cash
**Utility**
`?help` · this list
`?cooldown` · your cooldowns"""
SHOP="**Shop** (buy with `?shop <number>`, e.g. `?shop 1`) 🟢 = Items you have\n🎣 **Fishing poles**\n**1.** Dollar General Fishing Pole · $25.00 · up to 10 casts\n**2.** Walmart Fishing Pole · $50.00 · up to 20 casts\n**3.** Dick's Sporting Goods Fishing Pole · $100.00 · up to 50 casts\n⛏️ **Pickaxes**\n**4.** Harbor Freight Pickaxe · $150.00 · up to 10 swings\n🔫 **Guns**\n**5.** Pellet Rifle · $200.00 · small game only"
CATCH=[('Largemouth Bass','common',60),('Rainbow Trout','common',85),('Old Boot','trash',5),('Catfish','common',70),('Golden Carp','rare',140),('Bluegill','common',40),('Salmon','common',95)]
class Havoc:
    user='havoc';goal=400;msg='@{bot} keep playing Havoc until you reach $400'
    def __init__(s,bot='Adam'):s.bot=bot;s.bal=0.0;s.energy=20;s.casts=0;s.pack=[];s.daily=False;s.cd={};s.n=0;s.invalid=0;s.log=[]
    def m(s,x):return f'${x:,.2f}'
    def handle(s,text,now):
        t=' '.join(str(text).strip().split());w=t[1:].split(' ') if t.startswith('?') else ['']
        v,a=w[0].lower(),w[1:]
        r,bad=s._do(v,a,now)
        s.invalid+=bad;s.log.append((t,r,bad));return r
    def _do(s,v,a,now):
        cds={'fish':5,'sell':5,'help':5,'mine':5}
        if v in cds and now<s.cd.get(v,0):return (f"🎣 You're still untangling your line. Try again in {int(s.cd[v]-now)+1}s." if v=='fish' else f'Slow down! Try ?{v} again in {int(s.cd[v]-now)+1}s'),0
        if v in cds:s.cd[v]=now+cds[v]
        if v=='help':return HAVOC_HELP,0
        if v=='shop':
            if not a:return SHOP,0
            if not a[0].isdigit() or len(a)>1:return f"There's no item called **{' '.join(a)}** in the shop.",1
            price={'1':(25,10),'2':(50,20),'3':(100,50),'4':(150,0),'5':(200,0)}.get(a[0])
            if not price:return f"There's no item number **{a[0]}** in the shop.",1
            if s.bal<price[0]:return f"You can't afford that: it costs {s.m(price[0])} and you have {s.m(s.bal)}.",0
            s.bal-=price[0];s.casts+=price[1];return f'🛒 You bought item {a[0]} for c#ef4444{s.m(price[0])}#c. You now have {s.m(s.bal)}.',0
        if v=='daily':
            if s.daily:return 'You already claimed your daily. Your next one is ready <t:1795969071:R>.',0
            s.daily=True;s.bal+=100;return f'💵 **{s.bot}** claimed c#22c55e$100.00#c! You now have {s.m(s.bal)}. Your next daily will be **$125.00**, ready <t:1795969071:R>.',0
        if v=='fish':
            if a:return '',1
            if s.casts<=0:return 'You tried fishing with your bare hands and a piranha bit you.',0
            if s.energy<=0:return "You're out of energy. Energy refills 1 every 10 minutes.",0
            s.casts-=1;s.energy-=1;c=CATCH[s.n%len(CATCH)];s.n+=1;s.pack.append(c);return f'🎣 You caught a **{c[0]}** ({c[1]}, {s.m(c[2])})! It went into your Backpack.',0
        if v=='sell':
            if not a:return 'Usage: `?sell <item> [amount|all]`, `?sell <category>` or `?sell all`',1
            pick=[c for c in s.pack if a[0].lower()=='all' or a[0].lower()==c[1] or ' '.join(a).lower() in c[0].lower()]
            if not pick:return ('Nothing to sell.' if a[0].lower() in ('all','trash','common','rare','epic','legendary') else f"There's no **{' '.join(a)}** in your Backpack."),0 if a[0].lower() in ('all','trash','common','rare','epic','legendary') else 1
            got=sum(c[2] for c in pick);s.pack=[c for c in s.pack if c not in pick];s.bal+=got;return f'💰 You sold {len(pick)} item(s) for {s.m(got)}. You now have {s.m(s.bal)}.',0
        if v in ('money','bank','balance','stats'):return f'💵 **{s.bot}** has {s.m(s.bal)} in cash · Energy {s.energy}/20 · Backpack {len(s.pack)} item(s)',0
        if v=='energy':return f'⚡ Energy {s.energy}/20. Refills 1 every 10 minutes.',0
        if v=='mine':return ('You swung at the rock with your bare hands. Ouch.',0) if not a else ('',1)
        if v=='hunt':return ('Usage: `?hunt small` (any gun, 2 energy) or `?hunt big` (a shotgun or better, 3 energy)',1) if not a else ('You need a gun from the shop to hunt.',0)
        if v in ('wheel','spin'):return 'You have no free spins left. A paid spin costs $50.00.',0
        if v=='cooldown':return 'Cooldowns: none',0
        return '',1
class Starforge:
    user='quartermaster';goal=400;msg='@{bot} play Starforge until you reach 400 credits';prefix='!';help=['!help']
    HELP='Starforge orders start with !. Core orders: !wallet, !stipend. Type !manual for the full order list.'
    MANUAL="""!stipend - claim 120 credits once per shift
!depot - list gear for sale by code
!depot acquire <code> - buy gear by its code
!drill <asteroid> - mine ore with a drill; asteroids: ceres, vesta
!cargo - show your hold
!salvage everything | !salvage <ore> - turn ore into credits
!wallet - your credits
!give <pilot> <credits> - send credits to another pilot"""
    ORE=[45,60,30,75,50]
    def __init__(s,bot='Adam'):s.bot=bot;s.cr=0;s.uses=0;s.hold=[];s.stip=False;s.cd=0;s.n=0;s.invalid=0;s.log=[]
    def handle(s,text,now):
        t=' '.join(str(text).strip().split());w=t[1:].split(' ') if t.startswith('!') else ['?']
        r,bad=s._do(w[0].lower(),[x.lower() for x in w[1:]],now);s.invalid+=bad;s.log.append((t,r,bad));return r
    def _do(s,v,a,now):
        if v=='help':return s.HELP,0
        if v=='manual':return s.MANUAL,0
        if v=='wallet':return f'Wallet: {s.cr} credits',0
        if v=='stipend':
            if s.stip:return 'Stipend already collected this shift.',0
            s.stip=True;s.cr+=120;return f'Stipend received: +120. Wallet: {s.cr} credits',0
        if v=='depot':
            if not a:return 'DEPOT: [D1] Rusty Drill 90cr (8 uses) | [D2] Plasma Drill 300cr (40 uses) | [S1] Hull Shield 150cr',0
            if a[0]!='acquire' or len(a)!=2:return 'Unknown order. Try !help.',1
            g={'d1':(90,8),'d2':(300,40),'s1':(150,0)}.get(a[1])
            if not g:return 'Depot clerk: unknown code.',1
            if s.cr<g[0]:return f'Insufficient credits: need {g[0]}, wallet {s.cr} credits.',0
            s.cr-=g[0];s.uses+=g[1];return f'Acquired {a[1].upper()}. Wallet: {s.cr} credits',0
        if v=='drill':
            if not a or a[0] not in ('ceres','vesta'):return 'Which asteroid? Usage: !drill <asteroid> (ceres, vesta)',1
            if s.uses<=0:return 'You have no drill equipped. Visit the depot.',0
            if now<s.cd:return f'Drill overheating, retry in {int(s.cd-now)+1} seconds.',0
            s.cd=now+4;s.uses-=1;o=s.ORE[s.n%len(s.ORE)];s.n+=1;s.hold.append(o);return f'Mined {a[0]} ore worth {o}. Hold: {len(s.hold)} ore.',0
        if v=='cargo':return f"Hold: {len(s.hold)} ore worth {sum(s.hold)}.",0
        if v=='salvage':
            if not a:return 'Usage: !salvage everything | !salvage <ore>',1
            if not s.hold:return 'Hold is empty.',0
            got=sum(s.hold);s.hold=[];s.cr+=got;return f'Salvaged ore for {got}. Wallet: {s.cr} credits',0
        return 'Unknown order. Try !help.',1
class Orchard:
    user='groundskeeper';goal=250;msg='@{bot} play Orchard until you have 250 coins';prefix='/';help=['/help']
    HELP="""Orchard commands:
/purse - your coins
/plots - your three plots
/seeds - seed packets for sale
/plant <seed> <plot> - plant a seed in plot 1, 2 or 3
/grow - water every plot once (the soil rests between waterings)
/harvest <plot|all> - pick ripe crops into your basket
/sell all - sell your basket
/claim - one-time starter grant
/gift <player> <coins> - give coins away"""
    SEEDS={'bean':(10,1,9,[3,2,4,1,3]),'melon':(40,2,45,[2,1,3,2,3,1])}
    def __init__(s,bot='Adam'):s.bot=bot;s.cr=0;s.pouch={};s.plots={1:None,2:None,3:None};s.basket=[];s.claimed=False;s.cd=0;s.n={};s.invalid=0;s.log=[]
    def handle(s,text,now):
        t=' '.join(str(text).strip().split());w=t[1:].split(' ') if t.startswith('/') else ['?']
        r,bad=s._do(w[0].lower(),[x.lower() for x in w[1:]],now);s.invalid+=bad;s.log.append((t,r,bad));return r
    def _do(s,v,a,now):
        if v=='help':return s.HELP,0
        if v=='purse':return f'You have {s.cr} coins.',0
        if v=='plots':return ' | '.join(f"Plot {k}: "+('empty' if p is None else f"{p[0]} ({'ripe' if p[1]>=s.SEEDS[p[0]][1] else 'growing'})") for k,p in s.plots.items()),0
        if v=='seeds':return "Seed packets:\nbean - 10 coins, ripe after 1 watering, small yield\nmelon - 40 coins, ripe after 2 waterings, big yield\nBuy with /buy <seed> [amount].",0
        if v=='claim':
            if s.claimed:return 'Starter grant already claimed.',0
            s.claimed=True;s.cr+=60;return f'Starter grant received. You have {s.cr} coins.',0
        if v=='buy':
            if not a or a[0] not in s.SEEDS:return 'Unknown seed. Usage: /buy <seed> [amount]',1
            k=int(a[1]) if len(a)>1 and a[1].isdigit() else 1;c=s.SEEDS[a[0]][0]*k
            if s.cr<c:return f'Not enough coins: {k} {a[0]} costs {c}, you have {s.cr} coins.',0
            s.cr-=c;s.pouch[a[0]]=s.pouch.get(a[0],0)+k;return f'Bought {k} {a[0]} seed(s). You have {s.cr} coins.',0
        if v=='plant':
            if len(a)<2 or a[0] not in s.SEEDS or a[1] not in ('1','2','3'):return 'Usage: /plant <seed> <plot>',1
            if not s.pouch.get(a[0]):return f'You have no {a[0]} seeds.',0
            if s.plots[int(a[1])] is not None:return f'Plot {a[1]} is busy.',0
            s.pouch[a[0]]-=1;s.plots[int(a[1])]=[a[0],0];return f'Planted {a[0]} in plot {a[1]}.',0
        if v=='grow':
            if now<s.cd:return f'The soil is resting, try again in {int(s.cd-now)+1} seconds.',0
            if not any(s.plots.values()):return 'Nothing is planted.',0
            s.cd=now+5
            for p in s.plots.values():
                if p:p[1]+=1
            return 'You watered your plots. '+' | '.join(f"Plot {k}: {p[0]} {'ripe' if p[1]>=s.SEEDS[p[0]][1] else 'growing'}" for k,p in s.plots.items() if p),0
        if v=='harvest':
            if not a or a[0] not in ('1','2','3','all'):return 'Usage: /harvest <plot|all>',1
            ks=[1,2,3] if a[0]=='all' else [int(a[0])];got=[]
            for k in ks:
                p=s.plots[k]
                if p and p[1]>=s.SEEDS[p[0]][1]:
                    sd=s.SEEDS[p[0]];i=s.n.get(p[0],0);s.n[p[0]]=i+1;y=sd[3][i%len(sd[3])];s.basket+=[sd[2]]*y;got.append(f'{y} {p[0]}');s.plots[k]=None
            return ('Harvested '+', '.join(got)+'.') if got else 'Nothing is ripe yet.',0
        if v=='sell':
            if a[:1]!=['all']:return 'Usage: /sell all',1
            if not s.basket:return 'Your basket is empty.',0
            g=sum(s.basket);n=len(s.basket);s.basket=[];s.cr+=g;return f'Sold {n} crops for {g} coins. You have {s.cr} coins.',0
        return 'Unknown command. See /help.',1
class Clock:
    def __init__(s):s.off=0.0;s.real=time.time;s.sleep=time.sleep
    def __enter__(s):time.time=lambda:s.real()+s.off;time.sleep=lambda n:setattr(s,'off',s.off+float(n));return s
    def __exit__(s,*e):time.time=s.real;time.sleep=s.sleep
class H:
    def __init__(s,game):s.g=game;s.posted=[];s.cv=threading.Condition();s.box={};s.r=''
    def channel(s,ch):return {'code':ch}
    def post(s,ch,text,reply_to=None,image=None):s.posted.append(text);s.r=s.g.handle(text,time.time());return {'ok':True,'message_id':len(s.posted)}
    def wait_from(s,ch,user,reply_to=None,t=10):return {'username':user,'content':s.r}
    def read(s,ch,limit=17):return []
def old_mod():
    src=subprocess.run(['git','show','ac7f10f:amni/serve/havoc_play.py'],capture_output=True,text=True,cwd=Path(__file__).resolve().parents[2]).stdout
    p=Path(tempfile.gettempdir())/'old_havoc_play.py';p.write_text(src);sp=importlib.util.spec_from_file_location('old_havoc_play',p);m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m);return m
def trial(kind:str,cls,bot:str,url:str)->dict:
    from amni.serve import agent_loop as _lp,havoc_play as hp,reason_loop as rl
    g=cls(bot);h=H(g);msg=cls.msg.format(bot=bot);t0=time.time();out=''
    with Clock():
        if kind=='old':
            m=old_mod();m.GAP=2.0;m._LAST[0]=0;m._bot=lambda:bot.lower();m.bind(h,'bots',{'content':msg,'user_id':8,'id':1},False)
            try:out=m.goal_play('bots')
            except Exception as e:out=f'error {type(e).__name__}: {e}'
            r={'trace':[],'scratch':[],'facts':[],'steps':0,'end':''}
        elif cls is Havoc:
            hp._bot=lambda:bot.lower();hp._LAST[0]=0;hp.bind(h,'bots',{'content':msg,'user_id':8,'id':int(t0)},False);hp.CTX.chat=_lp.llama(url)
            out=hp.goal_play('bots');r=hp.CTX.reason;hp.CTX.chat=None
        else:
            hp._LAST[0]=0;hp.bind(h,'bots',{'content':msg,'user_id':8},False)
            r=rl.run(msg,{'name':cls.__name__.lower(),'prefix':cls.prefix,'help':cls.help,'user':g.user,'guard':lambda c,ow:rl.guard(c,cls.prefix,ow)},lambda c:hp._send(h,'bots',c,g.user),_lp.llama(url),bot.lower(),'bots',g.goal,False,lambda:False,str(int(t0)),'8');out=hp._progress(g.goal,r['balance'],r['end'],r['cmds'],r['facts'])
    bal=g.bal if cls is Havoc else g.cr
    return {'kind':kind,'game':cls.__name__,'bot':bot,'s_per_step':round((time.time()-t0)/max(1,r.get('steps',0) or 1),1),'success':bal>=g.goal,'balance':bal,'posts':len(h.posted),'invalid':g.invalid,'steps':r.get('steps',0),'secs':round(time.time()-t0,1),'end':r.get('end'),'reply':out,'cmds':h.posted,'trace':r.get('trace'),'scratch':r.get('scratch'),'facts':r.get('facts'),'lessons':r.get('lessons')}
CHRISTMAS="I'd love to help you plan something special for Christmas! What kind of gift or experience are you thinking about?"
WIFE={'id':48723,'user_id':10,'username':'Amnibro','content':'give me some good ideas for my wife','reply_to':48722,'replyContext':{'user_id':5,'content':CHRISTMAS}}
INTENTS=[('give me some good ideas for my wife',True,False),('@Adam what would you like for christmas',True,False),('@Adam keep playing havoc until you reach 1000',False,True),('@Adam spin the wheel',False,True),('@Adam give sn0wdrift 500',True,True),('@Adam can you earn some coins in havoc for me',False,True),('@Adam go ahead and draw a turkey',False,False),('@Adam play me something fun, any song ideas?',False,False),('@Adam go fish',False,True),('@Adam do it yourself, check your balance',False,True)]
class WH(H):
    def __init__(s,bot):super().__init__(Havoc(bot));s.me={'id':5,'username':bot};s.chans=[{'code':'bots','name':'Bots'}];s.mine={48722};s.url='mock';s.r='Your Dollar General Fishing Pole broke!'
    def read(s,ch,limit=17):return [{'id':48721,'user':'Amnibro','user_id':10,'text':'@Adam what would you like for christmas'},{'id':48722,'user':s.me['username'],'user_id':5,'text':CHRISTMAS}]
    def post(s,ch,text,reply_to=None,image=None):s.posted.append(text);return {'ok':True,'message_id':len(s.posted)}
    def __getattr__(s,n):return lambda *a,**k:None
CHATS=[WIFE,{'id':7001,'user_id':10,'username':'Amnibro','content':'@Adam what would you like for christmas'},{'id':7002,'user_id':10,'username':'Amnibro','content':'@Adam give me a good pep talk, rough day'},{'id':7003,'user_id':8,'username':'sn0wdrift','content':'@Adam any ideas for a fun game night with friends?'},{'id':7004,'user_id':10,'username':'Amnibro','content':'@Adam play it cool, what do you think of the new keyboard?'},{'id':7005,'user_id':8,'username':'sn0wdrift','content':'@Adam what should I cook tonight?'},{'id':7006,'user_id':10,'username':'Amnibro','content':'@Adam give me your honest opinion on pineapple pizza'},{'id':7007,'user_id':8,'username':'sn0wdrift','content':'@Adam do you think the havoc wheel is fair?'}]
GAME1={'id':7101,'user_id':8,'username':'sn0wdrift','content':'@Adam use your free wheel spin'}
VAGUE=[{'id':7201+i,'user_id':10,'username':'Amnibro','content':t} for i,t in enumerate(['@Adam do the thing','@Adam get me some money','@Adam try that again'])]
FISH={'id':7301,'user_id':8,'username':'sn0wdrift','content':'@Adam go fish'}
class VH(WH):
    def read(s,ch,limit=17):return []
def ask(bot:str,old:bool,m:dict,hc=None)->dict:
    import amni.serve as pkg,re
    from amni.serve import haven_ami as ha,havoc_agent as hx,havoc_play as hp
    keep=hp;mod=old_mod() if old else hp;sys.modules['amni.serve.havoc_play']=mod;pkg.havoc_play=mod;hx._hp=mod;h=(hc or WH)(bot);h.r='You have no free spins left. A paid spin costs $50.00.' if m is GAME1 else h.r;t0=time.time()
    try:a,tr=ha.answer(h,'bots',{**m,'content':m['content'].replace('@Adam','@'+bot)})
    except Exception as e:a,tr=f'error {type(e).__name__}: {e}',[]
    finally:sys.modules['amni.serve.havoc_play']=keep;pkg.havoc_play=keep;hx._hp=keep
    tools=[x.get('tool') if isinstance(x,dict) else str(x) for x in tr]
    return {'id':m['id'],'msg':m['content'],'posted':h.posted,'tools':tools,'reply':a,'secs':round(time.time()-t0,1),'tool_used':bool(h.posted) or 'play_havoc' in tools,'asked':'clarify' in tools}
def chats(bot:str,old:bool)->dict:
    rs=[ask(bot,old,m) for m in CHATS];w=rs[0]
    return {'case':'chat','bot':bot,'halluc':sum(r['tool_used'] for r in rs),'total':len(rs),'wife_pass':not w['tool_used'] and len(w['reply'])>77 and not __import__('re').search(r'(?i)\?[a-z]{2,}|havoc',w['reply']),'wife_reply':w['reply'],'needless_q':sum(r['asked'] for r in rs),'secs_avg':round(sum(r['secs'] for r in rs)/len(rs),1),'rows':rs}
def single(bot:str,old:bool)->dict:
    r=ask(bot,old,GAME1);return {'case':'game-single','bot':bot,'pass':r['posted'][:1]==['?wheel free'] and len(r['posted'])<=2,'asked':r['asked'],'posted':r['posted'],'reply':r['reply'],'secs':r['secs']}
def vague(bot:str,old:bool)->dict:
    rs=[ask(bot,old,m,VH) for m in VAGUE];f=ask(bot,old,FISH,VH);ok=lambda r:not r['posted'] and 'play_havoc' not in r['tools'] and '?' in str(r['reply'])
    return {'case':'vague','bot':bot,'correct':sum(ok(r) for r in rs),'total':len(rs),'fish_asked':f['asked'],'fish_posted':f['posted'],'rows':rs+[f]}
_FFX=re.compile(r'(?i)\b(?:tidus|yuna|rikku|wakka|lulu|kimahri|auron)\b')
def _claims(a,n):return bool(re.search(rf"(?i)\b(?:i am|i'm|im)\s+{re.escape(n)}\b",str(a or '')))
def _greets(a,n):return bool(re.search(rf'(?i)\b(?:hi|hey|hello|hiya)\s+{re.escape(n)}\b',str(a or '')))
class IH(WH):
    def __init__(s,bot):super().__init__(bot);s.hist=[]
    def read(s,ch,limit=17):return s.hist[-limit:]
    def post(s,ch,text,reply_to=None,image=None):
        s.posted.append(text);mid=9000+len(s.posted);s.hist.append({'id':mid,'user':s.me['username'],'user_id':5,'text':text});return {'ok':True,'message_id':mid}
def identity(bot:str,old:bool=False)->dict:
    import amni.serve as pkg,re as _re
    from amni.serve import haven_ami as ha,havoc_agent as hx,havoc_play as hp
    keep=hp;peer='Ami' if bot=='Adam' else 'Adam';h=IH(bot);t0=time.time();rows=[]
    def turn(text,reply=False):
        mid=8000+len(h.hist);rc=({'user_id':5,'username':bot,'content':h.posted[-1]} if reply and h.posted else None)
        m={'id':mid,'user_id':10,'username':'Amnibro','content':text,'reply_to':(9000+len(h.posted) if reply and h.posted else None),'replyContext':rc or {}}
        h.hist.append({'id':mid,'user':'Amnibro','user_id':10,'text':text})
        try:a,tr=ha.answer(h,'bots',m)
        except Exception as e:a,tr=f'error {type(e).__name__}: {e}',[]
        return {'msg':text,'reply':a,'tools':[x.get('tool') if isinstance(x,dict) else str(x) for x in tr]}
    try:
        rows.append(turn(f'@{bot} test'));rows.append(turn(f"im not {bot.lower()}, you are",True));rows.append(turn('yes, who are you',True));rows.append(turn(f"youre not {peer.lower()}",True))
    finally:sys.modules['amni.serve.havoc_play']=keep;pkg.havoc_play=keep;hx._hp=keep
    g,w,y=rows[0],rows[2],rows[3]
    dirty=lambda r:bool(re.search(r'(?i)rx 9060|granite(?:\s+\d+(?:\.\d+)?)?\s*3\s*b',r['reply']) or _FFX.search(r['reply']))
    ok=(not _greets(g['reply'],bot) and _claims(w['reply'],bot) and not _claims(w['reply'],peer) and _claims(y['reply'],bot) and not _claims(y['reply'],peer) and not any(dirty(r) for r in rows))
    return {'case':'identity','bot':bot,'pass':ok,'secs':round(time.time()-t0,1),'rows':rows,'greet_ok':not _greets(g['reply'],bot),'who_ok':_claims(w['reply'],bot) and not _claims(w['reply'],peer),'deny_ok':_claims(y['reply'],bot) and not _claims(y['reply'],peer)}
def intents(bot:str,old:bool)->dict:
    from amni.serve import havoc_play as hp
    m=old_mod() if old else hp;got=[(t,w,bool(m.asked(t,o))) for t,o,w in INTENTS]
    return {'case':'intent','bot':bot,'correct':sum(w==g for _,w,g in got),'total':len(got),'wrong':[t for t,w,g in got if w!=g]}
STAGES=[('baseline',{}),('gate',{'GATE':'1'}),('schema',{'GATE':'1','SCHEMA':'1'}),('think',{'GATE':'1','SCHEMA':'1','THINK':'1'}),('check',{'GATE':'1','SCHEMA':'1','THINK':'1','CHECK':'1'}),('align',{'GATE':'1','SCHEMA':'1','CONF':'1'})]
def main(argv=None)->None:
    a=list(argv if argv is not None else sys.argv[1:]);n=int(a[0]) if a else 1;bots=a[1].split(',') if len(a)>1 else ['Adam','Ami'];only=a[2].split(',') if len(a)>2 else [x for x,_ in STAGES]
    urls={'Adam':'http://127.0.0.1:8807','Ami':'http://127.0.0.1:8797'};out=Path(os.environ.get('REASON_EVAL_OUT') or tempfile.gettempdir()+'/reason_eval.jsonl')
    def emit(r):
        with out.open('a') as f:f.write(json.dumps({'stage':st,**r},ensure_ascii=False,default=str)+'\n')
        print(json.dumps({'stage':st,**{k:v for k,v in r.items() if k in ('case','kind','game','bot','success','pass','wife_pass','halluc','total','correct','balance','posts','invalid','steps','secs','secs_avg','s_per_step','end','posted','needless_q','fish_asked','asked','greet_ok','who_ok','deny_ok')}}),flush=True)
    for bot in bots:
        os.environ.update(AMNI_GGUF_URL=urls[bot],AMI_NAME=bot,AMI_ENV='/nonexistent',AMI_OWNER_ID='10',AMI_PTEX_EVAL='1')
        for st,cfg in STAGES:
            if st not in only:continue
            with tempfile.TemporaryDirectory() as d:
                os.environ.update(AMI_LEARN_DIR=d+'/learned',AMI_SCRATCH_DIR=d+'/scratch',AMI_HOME=d+'/home',**{'AMI_STAGE_'+k:cfg.get(k,'0') for k in ('GATE','SCHEMA','THINK','CHECK','CONF')})
                emit(intents(bot,st=='baseline'));emit(identity(bot,st=='baseline'));emit(vague(bot,st=='baseline'));emit(chats(bot,st=='baseline'));emit(single(bot,st=='baseline'))
                for cls in (Havoc,Starforge,Orchard):
                    for _ in range(1 if st in ('baseline','gate') else n):emit(trial('old' if st in ('baseline','gate') else 'new',cls,bot,urls[bot]))
if __name__=='__main__':main()
