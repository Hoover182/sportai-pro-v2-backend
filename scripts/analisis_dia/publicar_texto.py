"""Uso: python publicar_texto.py archivo.txt [reply_to_msg_id] -> publica en el canal privado (CANAL_CHAT_ID). No imprime el token."""
import json,urllib.request,re,sys
ENV='C:/Users/hoove/sportai-pro-v2/backend/.env'
L=[l for l in open(ENV,encoding='utf-8')]
tok=[l.split('=',1)[1].strip().strip('"\'') for l in L if l.startswith('TELEGRAM_BOT_TOKEN=')][0]
cid=int([l.split('=',1)[1].strip() for l in L if l.startswith('CANAL_CHAT_ID=')][0])
d={'chat_id':cid,'text':open(sys.argv[1],encoding='utf-8').read()}
if len(sys.argv)>2: d['reply_parameters']={'message_id':int(sys.argv[2]),'allow_sending_without_reply':True}
req=urllib.request.Request(f"https://api.telegram.org/bot{tok}/sendMessage",data=json.dumps(d).encode(),headers={'Content-Type':'application/json'})
try:
    r=json.load(urllib.request.urlopen(req,timeout=30)); print('ok',r.get('ok'),'message_id',r.get('result',{}).get('message_id'))
except Exception as e:
    print('error',re.sub(r'bot[^/]+/','bot***/',str(e)))
