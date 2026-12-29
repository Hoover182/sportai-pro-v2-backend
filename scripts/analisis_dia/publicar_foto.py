"""Uso: python publicar_foto.py foto.png texto.txt -> publica la foto con el texto como caption en el canal privado (CANAL_CHAT_ID). No imprime el token.
Es el post diario de los 3 mejores (Hoover 29/12): foto = captura del cupon Betano del mejor pick con 200.000 (sin sesion, sin apostar)."""
import json,urllib.request,re,sys,uuid
ENV='C:/Users/hoove/sportai-pro-v2/backend/.env'
L=[l for l in open(ENV,encoding='utf-8')]
tok=[l.split('=',1)[1].strip().strip('"\'') for l in L if l.startswith('TELEGRAM_BOT_TOKEN=')][0]
cid=[l.split('=',1)[1].strip() for l in L if l.startswith('CANAL_CHAT_ID=')][0]
txt=open(sys.argv[2],encoding='utf-8').read()
if len(txt) > 1024: sys.exit('error: el caption pasa de 1024 caracteres')
b=uuid.uuid4().hex
body=b''.join([f'--{b}\r\nContent-Disposition: form-data; name="chat_id"\r\n\r\n{cid}\r\n'.encode(),
 f'--{b}\r\nContent-Disposition: form-data; name="caption"\r\n\r\n'.encode()+txt.encode('utf-8')+b'\r\n',
 f'--{b}\r\nContent-Disposition: form-data; name="photo"; filename="cupon.png"\r\nContent-Type: image/png\r\n\r\n'.encode()+open(sys.argv[1],'rb').read()+b'\r\n',
 f'--{b}--\r\n'.encode()])
req=urllib.request.Request(f"https://api.telegram.org/bot{tok}/sendPhoto",data=body,headers={'Content-Type':f'multipart/form-data; boundary={b}'})
try:
    r=json.load(urllib.request.urlopen(req,timeout=60)); print('ok',r.get('ok'),'message_id',r.get('result',{}).get('message_id'))
except Exception as e:
    print('error',re.sub(r'bot[^/]+/','bot***/',str(e)))
