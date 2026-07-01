@echo off
echo ========================================
echo   企业级智能客服RAG问答系统
echo ========================================
echo.

echo [1/3] 检查Python环境...
python --version
if errorlevel 1 (
    echo 错误: 未找到Python，请先安装Python 3.8+
    pause
    exit /b 1
)

echo.
echo [2/3] 安装依赖包...
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
if errorlevel 1 (
    echo 警告: 部分依赖安装失败，请手动运行 pip install -r requirements.txt
)

echo.
echo [3/3] 启动服务...
echo.
echo 服务启动后，请在浏览器中访问: http://localhost:8000
echo.
echo 按 Ctrl+C 可以停止服务
echo.
echo ========================================
echo.

python main.py

pause
