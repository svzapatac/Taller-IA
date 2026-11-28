import json,uuid,base64
u=lambda:str(uuid.uuid4())
B=lambda p:base64.b64encode(open(p,'rb').read()).decode()
FONT=B('assets/cert/fonts/montserrat-latin-700-normal.woff2'); LOGO=B('assets/ud-blanco.png'); LOGOC=B('assets/ud-circulo.png'); PLANT=B('assets/cert/plantilla_taller.jpg')
cert=open('cert_taller.html',encoding='utf-8').read()
cert=cert.replace('assets/cert/fonts/montserrat-latin-700-normal.woff2','data:font/woff2;base64,'+FONT).replace('assets/cert/plantilla_taller.png','data:image/jpeg;base64,'+PLANT)
ins=open('insignia_taller.html',encoding='utf-8').read()
ins=ins.replace('assets/cert/fonts/montserrat-latin-700-normal.woff2','data:font/woff2;base64,'+FONT).replace('assets/ud-blanco.png','data:image/png;base64,'+LOGO)
assert 'assets/' not in cert and 'assets/' not in ins
MAIL=open('mail_body.js',encoding='utf-8').read()
CFG="$('Configuración').first().json"
def setf(n,v):return {"id":u(),"name":n,"value":v,"type":"string"}
def node(name,typ,ver,pos,params):return {"id":u(),"name":name,"type":typ,"typeVersion":ver,"position":pos,"parameters":params}
def rpc(name,pos,fn,body):
    return node(name,"n8n-nodes-base.httpRequest",4.2,pos,{"method":"POST","url":"={{ %s.supabaseUrl }}/rest/v1/rpc/%s"%(CFG,fn),
      "sendHeaders":True,"headerParameters":{"parameters":[{"name":"apikey","value":"={{ %s.supabaseServiceKey }}"%CFG}]},
      "sendBody":True,"contentType":"json","specifyBody":"json","jsonBody":body,"options":{"timeout":30000}})

JS = r"""
const cfg = $('Configuración').first().json;
const LOGO = '%LOGO%';
const CERT_TPL = %CERT%;
const INS_TPL = %INS%;
%MAIL%
const esc = s => String(s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const h = this.helpers;

// Llama a Gotenberg con un HTML y devuelve el archivo generado
async function gotenberg(ruta, html, campos) {
  const b = '----taller' + Date.now().toString(16) + Math.random().toString(16).slice(2);
  const partes = [Buffer.from('--' + b + '\r\nContent-Disposition: form-data; name="files"; filename="index.html"\r\nContent-Type: text/html\r\n\r\n', 'utf8'), Buffer.from(html, 'utf8'), Buffer.from('\r\n', 'utf8')];
  for (const [k, v] of Object.entries(campos)) partes.push(Buffer.from('--' + b + '\r\nContent-Disposition: form-data; name="' + k + '"\r\n\r\n' + v + '\r\n', 'utf8'));
  partes.push(Buffer.from('--' + b + '--\r\n', 'utf8'));
  const r = await h.httpRequest({ method: 'POST', url: cfg.gotenbergUrl + ruta, headers: { 'Content-Type': 'multipart/form-data; boundary=' + b }, body: Buffer.concat(partes), encoding: 'arraybuffer', json: false, timeout: 120000 });
  return Buffer.from(r);
}

const salida = [];
for (const it of $input.all()) {
  const d = it.json;
  if (!d || !d.id) continue;
  let ok = false, error = '';
  try {
    const nombre = d.nombre;
    const limpio = nombre.replace(/[\\/:*?"<>|]/g, '');
    const pdf = await gotenberg('/forms/chromium/convert/html', CERT_TPL.replace('{{NOMBRE}}', () => esc(nombre)),
      { preferCssPageSize: 'true', printBackground: 'true', marginTop: '0', marginBottom: '0', marginLeft: '0', marginRight: '0', waitForExpression: 'window.__ready === true' });
    const png = await gotenberg('/forms/chromium/screenshot/html', INS_TPL.replace('{{NOMBRE}}', () => esc(nombre)),
      { format: 'png', width: '1080', height: '1080', omitBackground: 'true', waitForExpression: 'window.__ready === true' });

    const tk = await h.httpRequest({ method: 'POST', url: 'https://login.microsoftonline.com/' + cfg.msTenantId + '/oauth2/v2.0/token',
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      body: 'client_id=' + encodeURIComponent(cfg.msClientId) + '&client_secret=' + encodeURIComponent(cfg.msClientSecret) + '&scope=' + encodeURIComponent('https://graph.microsoft.com/.default') + '&grant_type=client_credentials', json: true });

    const primer = esc(nombre.split(' ')[0]);
    const adj = (n, tipo, buf, inline, cid) => Object.assign({ '@odata.type': '#microsoft.graph.fileAttachment', name: n, contentType: tipo, contentBytes: buf.toString('base64') }, inline ? { isInline: true, contentId: cid } : {});
    const msg = { message: { subject: 'Su certificado e insignia · Taller Lleva la Ingeniería a otro nivel con la IA',
        body: { contentType: 'HTML', content: cuerpoHtml(primer) },
        toRecipients: [{ emailAddress: { address: d.correo } }],
        attachments: [
          adj('Certificado - Taller IA - ' + limpio + '.pdf', 'application/pdf', pdf, false),
          adj('Insignia - Taller IA - ' + limpio + '.png', 'image/png', png, false),
          adj('insignia.png', 'image/png', png, true, 'insignia'),
          adj('udlogo.png', 'image/png', Buffer.from(LOGO, 'base64'), true, 'udlogo') ] },
      saveToSentItems: true };
    if (cfg.copiaOculta) msg.message.bccRecipients = [{ emailAddress: { address: cfg.copiaOculta } }];
    await h.httpRequest({ method: 'POST', url: 'https://graph.microsoft.com/v1.0/users/' + encodeURIComponent(cfg.correoRemitente) + '/sendMail',
      headers: { Authorization: 'Bearer ' + tk.access_token, 'Content-Type': 'application/json' }, body: JSON.stringify(msg) });
    ok = true;
  } catch (e) { error = String((e && (e.message || e.description)) || e).slice(0, 400); }
  salida.push({ json: { id: d.id, ok, error } });
}
return salida;
""".replace('%LOGO%',LOGOC).replace('%CERT%',json.dumps(cert)).replace('%INS%',json.dumps(ins)).replace('%MAIL%',MAIL)
# el logo es de 'ud-blanco' (blanco sobre transparente): para el correo se compone sobre círculo rojo en el HTML (background) -> ver mail_body

nodes=[
 node("Cada minuto","n8n-nodes-base.scheduleTrigger",1.2,[-1300,130],{"rule":{"interval":[{"field":"minutes","minutesInterval":1}]}}),
 node("Enviar ahora (manual)","n8n-nodes-base.manualTrigger",1,[-1300,320],{}),
 node("Configuración","n8n-nodes-base.set",3.4,[-1080,230],{"assignments":{"assignments":[
   setf("supabaseUrl","https://tiiacnespxxxpnydmmsk.supabase.co"),
   setf("supabaseServiceKey","PEGAR_AQUI_LA_LLAVE_SECRETA_DE_SUPABASE"),
   setf("gotenbergUrl","http://prueba_gotenberg:3000"),
   setf("msTenantId","PEGAR_AQUI_EL_ID_DE_DIRECTORIO_INQUILINO"),
   setf("msClientId","PEGAR_AQUI_EL_ID_DE_APLICACION_CLIENTE"),
   setf("msClientSecret","PEGAR_AQUI_EL_VALOR_DEL_SECRETO"),
   setf("correoRemitente","nidia.munevar@bedata.co"),
   setf("copiaOculta","")]},"includeOtherFields":True,"options":{}}),
 rpc("Liberar atascados",[-860,230],"taller_liberar_atascados","{}"),
 rpc("Tomar siguiente",[-640,230],"taller_tomar","={{ JSON.stringify({ p_limite: 1 }) }}"),
 node("Generar y enviar","n8n-nodes-base.code",2,[-420,230],{"mode":"runOnceForAllItems","jsCode":JS}),
 rpc("Registrar resultado",[-200,230],"taller_resultado","={{ JSON.stringify({ p_id: $json.id, p_ok: $json.ok, p_error: $json.error || null }) }}"),
]
conn={}
for a,b in [("Cada minuto","Configuración"),("Enviar ahora (manual)","Configuración"),("Configuración","Liberar atascados"),("Liberar atascados","Tomar siguiente"),
            ("Tomar siguiente","Generar y enviar"),("Generar y enviar","Registrar resultado"),("Registrar resultado","Tomar siguiente")]:
    conn.setdefault(a,{"main":[[]]})["main"][0].append({"node":b,"type":"main","index":0})
wf={"name":"Taller IA - Certificados automáticos","nodes":nodes,"connections":conn,"settings":{"executionOrder":"v1"}}
json.dump(wf,open('Taller_IA_flujo_certificados.json','w'),ensure_ascii=False)
print(len(json.dumps(wf))//1024,'KB')
