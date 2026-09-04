import http.server
import json
import os
import socketserver
import sys

root_dir = os.path.dirname(os.path.abspath(__file__))
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

from app.services.llm import _find_codex_executable, check_codex_auth, _generate_codex_response

PORT = 8765

class CodexBridgeHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == '/status':
            auth = check_codex_auth()
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps(auth).encode('utf-8'))
        else:
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({'status': 'running'}).encode('utf-8'))

    def do_POST(self):
        if self.path == '/exec':
            content_length = int(self.headers.get('Content-Length', 0))
            body = self.rfile.read(content_length).decode('utf-8')
            data = json.loads(body)
            prompt = data.get('prompt', '')
            model_name = data.get('model_name', '')
            try:
                result = _generate_codex_response(prompt, model_name=model_name)
                self.send_response(200)
                self.send_header('Content-type', 'application/json')
                self.end_headers()
                self.wfile.write(
                    json.dumps({'success': True, 'text': result}).encode('utf-8')
                )
            except Exception as e:
                self.send_response(500)
                self.send_header('Content-type', 'application/json')
                self.end_headers()
                self.wfile.write(
                    json.dumps({'success': False, 'error': str(e)}).encode('utf-8')
                )
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, format, *args):
        pass

if __name__ == '__main__':
    print('=' * 60)
    print(f'OpenAI Codex Bridge calisiyor: http://127.0.0.1:{PORT}')
    print('Docker uzerindeki MoneyPrinterTurbo bu kopruyu otomatik kullanir.')
    print('Kapatmak icin bu pencereyi kapatabilir veya Ctrl+C yapabilirsiniz.')
    print('=' * 60)
    server = socketserver.TCPServer(('0.0.0.0', PORT), CodexBridgeHandler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()
