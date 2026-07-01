# Gunicorn 配置文件（生产环境）
import multiprocessing

# 绑定地址
bind = "0.0.0.0:8000"

# Worker 配置
workers = multiprocessing.cpu_count() * 2 + 1
worker_class = "uvicorn.workers.UvicornWorker"
threads = 2

# 超时配置
timeout = 60
graceful_timeout = 30
keepalive = 5

# 日志
accesslog = "logs/gunicorn_access.log"
errorlog = "logs/gunicorn_error.log"
loglevel = "info"
access_log_format = '%(t)s [%(p)s] %(h)s "%(r)s" %(s)s %(b)s %(L)s'

# 进程管理
max_requests = 10000
max_requests_jitter = 1000
preload_app = True
