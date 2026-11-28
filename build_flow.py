import json,uuid,base64
u=lambda:str(uuid.uuid4())
B=lambda p:base64.b64encode(open(p,'rb').read()).decode()
IMG=B('assets/cert/plantilla_taller.jpg'); FONT=B('assets/cert/fonts/montserrat-latin-700-normal.woff2')
CFG="$('Configuración').first().json"
def setf(n,v):return {"id":u(),"name":n,"value":v,"type":"string"}
def node(name,typ,ver,pos,params):return {"id":u(),"name":name,"type":typ,"typeVersion":ver,"position":pos,"parameters":params}
def rpc(name,pos,fn,body):
    return node(name,"n8n-nodes-base.httpRequest",4.2,pos,{"method":"POST","url":"={{ %s.supabaseUrl }}/rest/v1/rpc/%s"%(CFG,fn),
      "sendHeaders":True,"headerParameters":{"parameters":[{"name":"apikey","value":"={{ %s.supabaseServiceKey }}"%CFG}]},
      "sendBody":True,"contentType":"json","specifyBody":"json","jsonBody":body,"options":{"timeout":30000}})

PREP = r"""
const IMG = '%s';
const FONT = '%s';
const esc = s => String(s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const out = [];
for (const it of $input.all()) {
  const r = it.json;
  if (!r || !r.id) continue;
  const html = '<!DOCTYPE html><html><head><meta charset="utf-8"><style>' +
   '@font-face{font-family:Mont;font-weight:700;src:url(data:font/woff2;base64,' + FONT + ') format("woff2")}' +
   '@page{size:1235px 933px;margin:0}html,body{margin:0;width:1235px;height:933px;overflow:hidden}' +
   '.c{position:relative;width:1235px;height:933px;background:url(data:image/jpeg;base64,' + IMG + ') 0 0/1235px 933px no-repeat}' +
   '.n{position:absolute;left:215px;width:805px;top:395px;height:82px;display:flex;align-items:center;justify-content:center;white-space:nowrap;font:700 76px Mont,Arial,sans-serif;color:#F23A3A}' +
   '</style></head><body><div class="c"><div class="n" id="n">' + esc(r.nombre) + '</div></div>' +
   '<script>document.fonts.ready.then(function(){var e=document.getElementById("n"),s=76;while(e.scrollWidth>e.clientWidth&&s>34){s-=2;e.style.fontSize=s+"px"}window.__ready=true})</script></body></html>';
  const bin = await this.helpers.prepareBinaryData(Buffer.from(html, 'utf8'), 'index.html', 'text/html');
  out.push({ json: { id: r.id, nombre: r.nombre, correo: r.correo }, binary: { index: bin } });
}
return out;
""" % (IMG,FONT)

SEND = r"""
const cfg = $('Configuración').first().json;
const it = $input.first();
const d = $('Preparar certificado').first().json;
const pdf = await this.helpers.getBinaryDataBuffer(0, 'data');
const nombreArch = 'Certificado - Taller IA - ' + d.nombre.replace(/[\\/:*?"<>|]/g, '') + '.pdf';
let ok = false, error = '';
try {
  const tk = await this.helpers.httpRequest({ method: 'POST', url: 'https://login.microsoftonline.com/' + cfg.msTenantId + '/oauth2/v2.0/token',
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    body: 'client_id=' + encodeURIComponent(cfg.msClientId) + '&client_secret=' + encodeURIComponent(cfg.msClientSecret) + '&scope=' + encodeURIComponent('https://graph.microsoft.com/.default') + '&grant_type=client_credentials', json: true });
  const esc = s => String(s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
  const primer = esc(d.nombre.split(' ')[0]);
  const cuerpo = '<div style="font-family:Segoe UI,Arial,sans-serif;font-size:15px;line-height:1.6;color:#15171c;max-width:560px">' +
    '<div style="height:6px;background:#FFD21F;border-left:60px solid #A50F15;margin-bottom:22px"></div>' +
    '<p>Hola, <b>' + primer + '</b>:</p>' +
    '<p>Gracias por participar en el Taller Práctico <b>&laquo;Lleva la Ingeniería a otro nivel con la IA&raquo;</b>. Adjuntamos tu certificado de participación en formato PDF.</p>' +
    '<p>Si notas algún error en tu nombre o tienes cualquier inconveniente, escríbenos a <a href="mailto:nidia.munevar@bedata.co" style="color:#A50F15">nidia.munevar@bedata.co</a>.</p>' +
    '<p style="margin-top:26px">Con aprecio,<br><b>Facultad Tecnológica &middot; Universidad Distrital Francisco José de Caldas</b><br>ISDATA &middot; Informática Sierra</p></div>';
  const msg = { message: { subject: 'Tu certificado · Taller Práctico: Lleva la Ingeniería a otro nivel con la IA',
      body: { contentType: 'HTML', content: cuerpo }, toRecipients: [{ emailAddress: { address: d.correo } }],
      attachments: [{ '@odata.type': '#microsoft.graph.fileAttachment', name: nombreArch, contentType: 'application/pdf', contentBytes: pdf.toString('base64') }] },
    saveToSentItems: true };
  if (cfg.copiaOculta) msg.message.bccRecipients = [{ emailAddress: { address: cfg.copiaOculta } }];
  await this.helpers.httpRequest({ method: 'POST', url: 'https://graph.microsoft.com/v1.0/users/' + encodeURIComponent(cfg.correoRemitente) + '/sendMail',
    headers: { Authorization: 'Bearer ' + tk.access_token, 'Content-Type': 'application/json' }, body: JSON.stringify(msg) });
  ok = true;
} catch (e) { error = String((e && (e.message || e.description)) || e).slice(0, 400); }
return [{ json: { id: d.id, ok, error } }];
"""

nodes=[
 node("Cada minuto","n8n-nodes-base.scheduleTrigger",1.2,[-1500,130],{"rule":{"interval":[{"field":"minutes","minutesInterval":1}]}}),
 node("Enviar ahora (manual)","n8n-nodes-base.manualTrigger",1,[-1500,320],{}),
 node("Configuración","n8n-nodes-base.set",3.4,[-1280,230],{"assignments":{"assignments":[
   setf("supabaseUrl","https://lhmsnlglynyscypnjavv.supabase.co"),
   setf("supabaseServiceKey","PEGAR_AQUI_LA_LLAVE_SERVICE_ROLE_O_SECRET"),
   setf("gotenbergUrl","http://prueba_gotenberg:3000"),
   setf("msTenantId","PEGAR_AQUI_EL_ID_DE_DIRECTORIO_INQUILINO"),
   setf("msClientId","PEGAR_AQUI_EL_ID_DE_APLICACION_CLIENTE"),
   setf("msClientSecret","PEGAR_AQUI_EL_VALOR_DEL_SECRETO"),
   setf("correoRemitente","nidia.munevar@bedata.co"),
   setf("copiaOculta","")]},"includeOtherFields":True,"options":{}}),
 rpc("Liberar atascados",[-1060,230],"taller_liberar_atascados","{}"),
 rpc("Tomar siguiente",[-840,230],"taller_tomar","={{ JSON.stringify({ p_limite: 1 }) }}"),
 node("Preparar certificado","n8n-nodes-base.code",2,[-620,230],{"mode":"runOnceForAllItems","jsCode":PREP}),
 node("Convertir a PDF (Gotenberg)","n8n-nodes-base.httpRequest",4.2,[-400,230],{"method":"POST","url":"={{ %s.gotenbergUrl }}/forms/chromium/convert/html"%CFG,
   "sendBody":True,"contentType":"multipart-form-data","bodyParameters":{"parameters":[
     {"parameterType":"formBinaryData","name":"files","inputDataFieldName":"index"},
     {"name":"preferCssPageSize","value":"true"},{"name":"printBackground","value":"true"},
     {"name":"marginTop","value":"0"},{"name":"marginBottom","value":"0"},{"name":"marginLeft","value":"0"},{"name":"marginRight","value":"0"},
     {"name":"waitForExpression","value":"window.__ready === true"}]},
   "options":{"response":{"response":{"responseFormat":"file"}},"timeout":120000}}),
 node("Enviar correo (Graph)","n8n-nodes-base.code",2,[-180,230],{"mode":"runOnceForAllItems","jsCode":SEND}),
 rpc("Registrar resultado",[40,230],"taller_resultado","={{ JSON.stringify({ p_id: $json.id, p_ok: $json.ok, p_error: $json.error || null }) }}"),
]
c=lambda a,b:{a:{"main":[[{"node":b,"type":"main","index":0}]]}}
conn={}
for a,b in [("Cada minuto","Configuración"),("Enviar ahora (manual)","Configuración"),("Configuración","Liberar atascados"),("Liberar atascados","Tomar siguiente"),
            ("Tomar siguiente","Preparar certificado"),("Preparar certificado","Convertir a PDF (Gotenberg)"),("Convertir a PDF (Gotenberg)","Enviar correo (Graph)"),
            ("Enviar correo (Graph)","Registrar resultado"),("Registrar resultado","Tomar siguiente")]:
    conn.setdefault(a,{"main":[[]]})["main"][0].append({"node":b,"type":"main","index":0})
wf={"name":"Taller IA - Certificados automáticos","nodes":nodes,"connections":conn,"settings":{"executionOrder":"v1"}}
json.dump(wf,open('Taller_IA_flujo_certificados.json','w'),ensure_ascii=False)
print(len(json.dumps(wf))//1024,'KB')
