import json,os
from pathlib import Path
from fastapi import FastAPI,HTTPException,Request
from fastapi.responses import FileResponse,HTMLResponse,StreamingResponse
from amni.serve import ami_memory as am,connections as cn,haven_ami as ha,server_tools as st
PORT=int(os.environ.get('AMI_CHAT_PORT','7877'))
DESK=['now','date_diff','calc','web_search','web_fetch','github_repo','recall_fetched','stock_quote','self_info','image_read','generate_image','helium_docs','helium_run','remember_fact','forget_fact','haven_list_channels','haven_read_messages']
app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
app.include_router(cn.router)
def sse(d:dict)->str:return 'data: '+json.dumps(d,ensure_ascii=False)+'\n\n'
def local(r:Request)->None:
    o=r.headers.get('origin')
    if r.headers.get('host') not in (f'127.0.0.1:{PORT}',f'localhost:{PORT}') or (o and o not in (f'http://127.0.0.1:{PORT}',f'http://localhost:{PORT}')):raise HTTPException(403,'local only')
@app.get('/')
def index(r:Request):local(r);return HTMLResponse(Path(__file__).with_name('ami_chat.html').read_text('utf-8').replace('__NAME__',ha.name()),headers={'Cache-Control':'no-store'})
@app.get('/icon.png')
def icon():return FileResponse(Path(__file__).parents[2]/'assets'/'ami-icon.png',headers={'Cache-Control':'max-age=86400'})
@app.get('/health')
def health():return {'ok':True,'name':ha.name(),'tools':DESK}
@app.post('/chat')
async def chat(r:Request):
    local(r);msgs=[{'role':m['role'],'content':m['content']} for m in (await r.json()).get('messages',[]) if m.get('role') in ('user','assistant') and isinstance(m.get('content'),str) and m['content'].strip()][-40:]
    def gen():
        am.OWNER.set(True);am.MSG.set(msgs[-1]['content'] if msgs else '')
        try:
            for k,v in st.events({'messages':[{'role':'system','content':ha.system_for(next((m['content'] for m in reversed(msgs) if m['role']=='user'),''),True)},*msgs],'amni_tools':DESK,'temperature':0.7,'max_tokens':1777},True):
                if k!='done':yield sse({'type':k,**({'text':v} if k=='delta' else v)})
        except Exception as e:yield sse({'type':'error','text':f'{type(e).__name__}: {str(e)[:300]}'})
        yield sse({'type':'done'})
    return StreamingResponse(gen(),media_type='text/event-stream',headers={'Cache-Control':'no-cache','X-Accel-Buffering':'no'})
if __name__=='__main__':
    import uvicorn
    uvicorn.run(app,host='127.0.0.1',port=PORT,log_level='warning')
