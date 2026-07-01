$tests = @(
    @{query="你们有哪些产品"; session="r1"},
    @{query="基础版多少钱"; session="r2"},
    @{query="怎么退款"; session="r3"},
    @{query="怎么联系你们"; session="r4"},
    @{query="企业微信怎么对接"; session="r5"},
    @{query="售后服务怎么样"; session="r6"},
    @{query="你们支持私有化部署吗"; session="r7"}
)

foreach ($t in $tests) {
    $body = @{query=$t.query; session_id=$t.session} | ConvertTo-Json -Compress
    try {
        $r = Invoke-WebRequest -Uri "http://localhost:8000/api/v1/chat" -Method POST -Body $body -ContentType "application/json; charset=utf-8" -UseBasicParsing -TimeoutSec 60
        $json = $r.Content | ConvertFrom-Json
        $intent = $json.intent.intent
        $answer = $json.answer
        $docCount = $json.docs.Count
        Write-Output "---"
        Write-Output "Q: $($t.query)"
        Write-Output "Intent: $intent"
        Write-Output "Docs: $docCount"
        Write-Output "Answer: $answer"
    } catch {
        Write-Output "---"
        Write-Output "Q: $($t.query) ERROR"
    }
}
