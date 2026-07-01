#!/bin/bash

echo "========================================"
echo "  企业级智能客服RAG问答系统"
echo "========================================"
echo ""

echo "[1/3] 检查Python环境..."
if ! command -v python3 &> /dev/null; then
    echo "错误: 未找到Python3，请先安装Python 3.8+"
    exit 1
fi

python3 --version

echo ""
echo "[2/3] 安装依赖包..."
pip3 install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple

echo ""
echo "[3/3] 启动服务..."
echo ""
echo "服务启动后，请在浏览器中访问: http://localhost:8000"
echo ""
echo "按 Ctrl+C 可以停止服务"
echo ""
echo "========================================"
echo ""

python3 main.py
