param(
    [Parameter(Mandatory = $true)]
    [string]$PromptFile,

    [Parameter(Mandatory = $true)]
    [string]$CandidateDir,

    [Parameter(Mandatory = $true)]
    [string]$Commissions,

    [ValidateSet("gemini-3.7-flash-high")]
    [string]$Model = "gemini-3.7-flash-high",

    [ValidateRange(1, 120)]
    [int]$TimeoutMinutes = 30,

    [ValidateRange(0, 8)]
    [int]$MaxRepairRounds = 3
)

$ErrorActionPreference = "Stop"

$SparkPenSftRoot = (Resolve-Path -LiteralPath $PSScriptRoot).Path
$SparkPenRoot = (Resolve-Path -LiteralPath (Join-Path $SparkPenSftRoot "..")).Path
$SparkPenAgyExe = "C:\Users\AIDEA\AppData\Local\agy\bin\agy.exe"
$SparkPenPython = "D:\APP\conda\envs\unsloth\python.exe"
$SparkPenAudit = Join-Path $SparkPenSftRoot "raw_candidate_audit.py"
$SparkPenPromptPath = (Resolve-Path -LiteralPath $PromptFile).Path
$SparkPenCandidatePath = [IO.Path]::GetFullPath((Join-Path $SparkPenSftRoot $CandidateDir))
$SparkPenCommissionsPath = (Resolve-Path -LiteralPath $Commissions).Path
$SparkPenWorkspaceRoot = [IO.Path]::GetFullPath((Join-Path $SparkPenSftRoot "workspace"))
$SparkPenLogRoot = Join-Path $SparkPenRoot ".tmp\antigravity"

if (-not (Test-Path -LiteralPath $SparkPenAgyExe -PathType Leaf)) {
    throw "找不到 Antigravity CLI：$SparkPenAgyExe"
}
if (-not (Test-Path -LiteralPath $SparkPenPython -PathType Leaf)) {
    throw "找不到指定 Python：$SparkPenPython"
}
if (-not $SparkPenCandidatePath.StartsWith($SparkPenWorkspaceRoot, [StringComparison]::OrdinalIgnoreCase)) {
    throw "候选目录必须位于 sft-data-gen/workspace：$SparkPenCandidatePath"
}

New-Item -ItemType Directory -Force -Path $SparkPenLogRoot | Out-Null
New-Item -ItemType Directory -Force -Path $SparkPenCandidatePath | Out-Null
$SparkPenCommissionRows = Get-Content -Encoding UTF8 -LiteralPath $SparkPenCommissionsPath |
    Where-Object { $_.Trim() } |
    ForEach-Object { $_ | ConvertFrom-Json }
foreach ($SparkPenCommission in $SparkPenCommissionRows) {
    $SparkPenSuffix = if ($SparkPenCommission.mode -eq "novel") { ".md" } else { ".arc" }
    $SparkPenCandidateFile = Join-Path $SparkPenCandidatePath "$($SparkPenCommission.id)$SparkPenSuffix"
    if (-not (Test-Path -LiteralPath $SparkPenCandidateFile)) {
        New-Item -ItemType File -Path $SparkPenCandidateFile | Out-Null
    }
}
$SparkPenRunId = Get-Date -Format "yyyyMMdd-HHmmss"
$SparkPenOriginalPath = $env:PATH
$SparkPenPathParts = $SparkPenOriginalPath -split ";" | Where-Object {
    $_ -and $_ -notmatch "(?i)(^|[\\/])git([\\/]|$)"
}

function Invoke-SparkPenAgyTurn {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Prompt,
        [string]$ConversationId,
        [Parameter(Mandatory = $true)]
        [string]$LogPath
    )

    $SparkPenArgs = @(
        "-p", $Prompt,
        "--model", $Model,
        "--effort", "high",
        "--mode", "accept-edits",
        "--add-dir", $SparkPenSftRoot,
        "--output-format", "stream-json",
        "--print-timeout", "${TimeoutMinutes}m"
    )
    if ($ConversationId) {
        $SparkPenArgs += @("--conversation", $ConversationId)
    }

    $SparkPenLines = [Collections.Generic.List[string]]::new()
    & $SparkPenAgyExe @SparkPenArgs 2>&1 | ForEach-Object {
        $SparkPenLine = [string]$_
        $SparkPenLines.Add($SparkPenLine)
        Add-Content -LiteralPath $LogPath -Value $SparkPenLine -Encoding UTF8
        Write-Host $SparkPenLine
    }
    if ($LASTEXITCODE -ne 0) {
        Write-Warning "Antigravity CLI 退出码为 $LASTEXITCODE；继续解析会话并审计已写产物。"
    }

    $SparkPenDetectedConversation = $ConversationId
    $SparkPenResultStatus = $null
    foreach ($SparkPenLine in $SparkPenLines) {
        try {
            $SparkPenEvent = $SparkPenLine | ConvertFrom-Json
            if ($SparkPenEvent.event -eq "init") {
                $SparkPenDetectedConversation = $SparkPenEvent.conversation_id
            }
            if ($SparkPenEvent.event -eq "result") {
                $SparkPenResultStatus = $SparkPenEvent.result.status
            }
        }
        catch {
            # stderr 可能不是 JSON；原文已保留到日志，不能影响事件解析。
        }
    }
    if (-not $SparkPenDetectedConversation) {
        throw "Antigravity CLI 未返回 conversation_id"
    }
    if ($SparkPenResultStatus -ne "SUCCESS") {
        Write-Warning "Antigravity CLI 终态为 $SparkPenResultStatus；保留已写产物并交给外层硬门禁判定。"
    }
    return $SparkPenDetectedConversation
}

try {
    # 额外移除 Git 的 PATH 入口；Antigravity 权限配置也显式拒绝 Git。
    $env:PATH = $SparkPenPathParts -join ";"
    $SparkPenInitialPrompt = Get-Content -Raw -Encoding UTF8 -LiteralPath $SparkPenPromptPath

    Push-Location -LiteralPath $SparkPenSftRoot
    try {
        $SparkPenConversationId = Invoke-SparkPenAgyTurn `
            -Prompt $SparkPenInitialPrompt `
            -LogPath (Join-Path $SparkPenLogRoot "$SparkPenRunId-generation.ndjson")

        for ($SparkPenRound = 0; $SparkPenRound -le $MaxRepairRounds; $SparkPenRound++) {
            $SparkPenReport = Join-Path $SparkPenLogRoot "$SparkPenRunId-audit-$SparkPenRound.jsonl"
            $SparkPenAuditLines = [Collections.Generic.List[string]]::new()
            & $SparkPenPython $SparkPenAudit $SparkPenCandidatePath `
                --commissions $SparkPenCommissionsPath `
                --min-chars 3000 `
                -o $SparkPenReport 2>&1 | ForEach-Object {
                    $SparkPenAuditLine = [string]$_
                    $SparkPenAuditLines.Add($SparkPenAuditLine)
                    Write-Host $SparkPenAuditLine
                }
            $SparkPenAuditExit = $LASTEXITCODE

            if ($SparkPenAuditExit -eq 0) {
                Write-Host "无人值守原稿硬门禁已通过。conversation_id=$SparkPenConversationId"
                exit 0
            }
            if ($SparkPenRound -ge $MaxRepairRounds) {
                throw "达到最大自动修订轮数，原稿硬门禁仍失败。报告：$SparkPenReport"
            }

            $SparkPenRepairPrompt = @"
外层原稿硬门禁未通过。只修改下列报告中 verdict=REJECT 的文件；已通过文件禁止改动。可以使用指定 Python 运行 `raw_candidate_audit.py` 复核，但不得运行 Git、不得启动其他脚本或子进程。修订时保持原 commission、oracle、单个 story_unit 边界和小说格式；长度不足只能用人物行动、有效阻力、信息错位与场景后果补足，禁止补技术教程、表单、设备清单或近义复述。写完后自行审计一次，然后停止，外层会再次独立审计。

本轮硬门禁输出：
$($SparkPenAuditLines -join "`n")
"@
            $SparkPenConversationId = Invoke-SparkPenAgyTurn `
                -Prompt $SparkPenRepairPrompt `
                -ConversationId $SparkPenConversationId `
                -LogPath (Join-Path $SparkPenLogRoot "$SparkPenRunId-repair-$($SparkPenRound + 1).ndjson")
        }
    }
    finally {
        Pop-Location
    }
}
finally {
    $env:PATH = $SparkPenOriginalPath
}
