"""
智能客服前端服务脚本
将 static 目录的静态文件和 API 代理统一到 8080 端口。
"""
import http.server
import urllib.request
import urllib.error
import json
import os
import sys
import traceback

API_TARGET = "http://localhost:8000"
STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
PORT = 3000


class ProxyHandler(http.server.SimpleHTTPRequestHandler):
    """自定义请求处理器：静态文件 + API 代理"""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=STATIC_DIR, **kwargs)

    def do_POST(self):
        if self.path == "/api/v1/chat":
            self._proxy_api()
        else:
            self.send_error(404, "Not Found")

    # 修改扩展名映射，添加 charset=utf-8
    extensions_map = {
        **http.server.SimpleHTTPRequestHandler.extensions_map,
        '.html': 'text/html; charset=utf-8',
        '.css': 'text/css; charset=utf-8',
        '.js': 'application/javascript; charset=utf-8',
    }

    def do_OPTIONS(self):
        """处理 CORS 预检请求"""
        self.send_response(200)
        self._set_cors_headers()
        self.end_headers()

    def _set_cors_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")

    def _proxy_api(self):
        """将 API 请求转发到 localhost:8000"""
        content_length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_length) if content_length > 0 else b""

        target_url = API_TARGET + self.path
        req = urllib.request.Request(
            target_url,
            data=body,
            headers={
                "Content-Type": self.headers.get("Content-Type", "application/json"),
            },
            method="POST",
        )

        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                response_body = resp.read()
                self.send_response(resp.status)
                self._set_cors_headers()
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.end_headers()
                self.wfile.write(response_body)
        except urllib.error.HTTPError as e:
            error_body = e.read()
            self.send_response(e.code)
            self._set_cors_headers()
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(error_body)
        except Exception as e:
            self.send_response(502)
            self._set_cors_headers()
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            error_msg = json.dumps({
                "error": f"API 代理失败: {str(e)}",
                "detail": "请确认 API 服务在 http://localhost:8000 正常运行",
            })
            self.wfile.write(error_msg.encode("utf-8"))

    def end_headers(self):
        """为所有响应添加 CORS 头与缓存控制"""
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
        self.send_header("Pragma", "no-cache")
        self.send_header("Expires", "0")
        super().end_headers()

    def log_message(self, format, *args):
        """自定义日志格式"""
        sys.stdout.write("[%s] %s\n" % (self.log_date_time_string(), format % args))
        sys.stdout.flush()


def main():
    if not os.path.isdir(STATIC_DIR):
        print(f"错误: 静态文件目录不存在: {STATIC_DIR}")
        sys.exit(1)

    from functools import partial
    import socketserver
    class ThreadingServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
        daemon_threads = True
    server = ThreadingServer(("0.0.0.0", PORT), ProxyHandler)
    print(f"智能客服前端服务已启动")
    print(f"  静态文件目录: {STATIC_DIR}")
    print(f"  API 代理目标: {API_TARGET}")
    print(f"  访问地址: http://localhost:{PORT}")
    print(f"  按 Ctrl+C 停止服务")
    print()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n服务已停止")
        server.server_close()


if __name__ == "__main__":
    main()
