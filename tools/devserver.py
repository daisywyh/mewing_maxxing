"""Development only: run inside TouchDesigner (Textport), or launch TD with
MOGOFF_DEV=1, to accept Python
over HTTP on localhost:9980, e.g.
  curl -s --data-binary @snippet.py localhost:9980
Delete /local/dev_server* before saving MogOff.toe."""
import td

CALLBACK = r'''
import io, contextlib, traceback
def onHTTPRequest(webServerDAT, request, response):
	out = io.StringIO()
	code = request.get('data', b'')
	if isinstance(code, bytes):
		code = code.decode('utf-8')
	g = {'__name__': '__dev__'}
	try:
		with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
			exec(compile(code, '<dev>', 'exec'), g)
	except Exception:
		out.write(traceback.format_exc())
	response['statusCode'] = 200
	response['statusReason'] = 'OK'
	response['data'] = out.getvalue()
	return response
def onWebSocketOpen(webServerDAT, client, uri): return
def onWebSocketClose(webServerDAT, client): return
def onWebSocketReceiveText(webServerDAT, client, data): return
def onWebSocketReceiveBinary(webServerDAT, client, data): return
def onWebSocketReceivePing(webServerDAT, client, data): return
def onWebSocketReceivePong(webServerDAT, client, data): return
def onServerStart(webServerDAT): return
def onServerStop(webServerDAT): return
'''

local = td.op('/local')
for n in ('dev_server', 'dev_server_cb'):
    if local.op(n):
        local.op(n).destroy()
cb = local.create(td.textDAT, 'dev_server_cb')
cb.text = CALLBACK
ws = local.create(td.webserverDAT, 'dev_server')
ws.par.port = 9980
ws.par.callbacks = cb.path
ws.par.active = True
print('dev server on 9980')
