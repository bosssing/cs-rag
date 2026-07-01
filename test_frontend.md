# 智能客服前端使用指南

## 1. 启动步骤

### 1.1 启动 API 后端
```powershell
cd D:\trae_project\kefu2
$env:HF_HUB_OFFLINE='1'
$env:TRANSFORMERS_OFFLINE='1'
D:\develop\anaconda3\envs\py11\python.exe main.py
```

### 1.2 启动前端服务
```powershell
cd D:\trae_project\kefu2
python serve_frontend.py
```

## 2. 访问方式

浏览器打开：**http://localhost:8080**

## 3. 界面说明

### 左侧面板
- **会话列表**：自动生成的会话（如 "会话-173018...")
- **新建会话**：创建新的对话会话

### 右侧主界面
- **消息区域**：用户（蓝色气泡）和机器人（灰色气泡）的对话
- **输入框**：底部输入消息
- **发送按钮**：发送消息

### 功能特性
- **Enter 发送**：直接按回车发送消息
- **Shift+Enter 换行**：在输入框中换行
- **参考文档显示**：每条机器人回答下方显示参考的知识库文档标题
- **自动会话管理**：每个会话独立保存对话历史

## 4. 测试用例

### 用例 1：产品咨询
```
用户：你们有哪些产品？
预期：列出 AI对话机器人、知识库管理系统、数据分析平台
参考文档：公司简介、AI对话机器人介绍
```

### 用例 2：价格查询
```
用户：基础版多少钱？
预期：回答"基础版套餐每月999元"
参考文档：基础版价格详情
```

### 用例 3：售后服务
```
用户：怎么退款？
预期：说明退款政策和流程
参考文档：退款政策详细说明
```

### 用例 4：联系方式
```
用户：怎么联系你们？
预期：提供客服热线、邮箱等联系方式
参考文档：客服联系方式、商务合作联系、紧急联系方式
```

### 用例 5：技术对接
```
用户：企业微信怎么对接？
预期：列出配置步骤
参考文档：企业微信对接指南
```

### 用例 6：部署咨询
```
用户：你们支持私有化部署吗？
预期：说明支持并提供环境要求
参考文档：部署环境要求
```

### 用例 7：多轮对话
```
用户：基础版多少钱？
机器人：基础版套餐每月999元
用户：能试用吗？
机器人：可以免费试用30天（参考：如何开通免费试用）
```

## 5. 验证方法

### 5.1 前端验证
1. 打开 http://localhost:8080
2. 依次输入测试用例中的问题
3. 检查：
   - 回答是否准确
   - 参考文档是否正确显示
   - 会话切换是否正常

### 5.2 后端验证
```powershell
# 直接 API 测试
curl -X POST http://localhost:8000/api/v1/chat \
  -H "Content-Type: application/json" \
  -d '{"query":"基础版多少钱","session_id":"test-001"}'
```

### 5.3 知识库验证
```powershell
# 查看知识库文档
Get-Content D:\trae_project\kefu2\data\knowledge_base\sample.json | ConvertFrom-Json | Select-Object -First 5
```

## 6. 故障排查

### 6.1 前端无法访问
- 检查 `serve_frontend.py` 是否运行
- 检查端口 8080 是否被占用
- 查看控制台错误信息

### 6.2 机器人无响应
- 检查 API 后端是否在 8000 端口运行
- 查看 `main.py` 控制台输出
- 检查向量索引是否加载成功

### 6.3 回答不准确
- 确认知识库文档是否正确
- 检查阈值设置：`RETRIEVAL_SCORE_THRESHOLD = -3.0`
- 查看返回的参考文档是否相关

## 7. 扩展功能建议

### 7.1 已实现
- [x] 基础聊天界面
- [x] 会话管理
- [x] 参考文档显示
- [x] 跨域代理

### 7.2 待实现
- [ ] 流式打字机效果
- [ ] 文件上传（知识库管理）
- [ ] 意图分类显示
- [ ] 对话历史导出
- [ ] 多语言支持

## 8. 文件结构

```
D:\trae_project\kefu2\
├── static\
│   └── index.html          # 前端页面
├── serve_frontend.py       # 前端服务脚本
├── main.py                 # API 后端主程序
├── data\
│   ├── knowledge_base\     # 知识库文档
│   └── vector_store\       # 向量索引
└── test_frontend.md        # 本测试文档
```

## 9. 快速测试脚本

```powershell
# 快速测试所有用例
$testCases = @(
    "你们有哪些产品",
    "基础版多少钱", 
    "怎么退款",
    "怎么联系你们",
    "企业微信怎么对接",
    "售后服务怎么样",
    "你们支持私有化部署吗"
)

foreach ($q in $testCases) {
    $body = @{query=$q; session_id="test-$(Get-Date -Format 'HHmmss')"} | ConvertTo-Json
    try {
        $r = Invoke-WebRequest -Uri "http://localhost:8000/api/v1/chat" -Method POST -Body $body -ContentType "application/json" -TimeoutSec 30
        $json = $r.Content | ConvertFrom-Json
        Write-Host "✅ [$q]" -ForegroundColor Green
        Write-Host "   回答: $($json.answer.Substring(0, [Math]::Min(50, $json.answer.Length)))..."
        Write-Host "   文档: $($json.docs.Count) 篇"
    } catch {
        Write-Host "❌ [$q] 失败: $_" -ForegroundColor Red
    }
}
```

## 10. 注意事项

1. **API 必须先启动**：前端依赖 `localhost:8000` 的 API 服务
2. **模型加载时间**：首次启动需要加载 BGE 模型（约 5-10 秒）
3. **离线模式**：已设置环境变量避免网络请求
4. **会话隔离**：不同 session_id 的对话历史独立
5. **知识库更新**：修改 `sample.json` 后需运行 `rebuild_kb.py` 并重启服务
