param(
    [switch]$Execute,
    [string]$Python = 'D:\APP\conda\envs\unsloth\python.exe',
    [string]$Model = 'D:\unsloth-workspace\models\qwopus-v3',
    [string]$Adapter = 'D:\unsloth-workspace\runs\autodl-20260914-train-only-b1\adapter-final',
    [string]$OutputRoot = '',
    [string[]]$LoopTasks = @('dev_real_07_l1800'),
    [string]$PositiveTask = 'dev_real_01_l1200',
    [switch]$DiagnosticOnly,
    [int]$LoopMaxNewTokens = 3072,
    [int]$PositiveMaxNewTokens = 3072,
    [int]$EvalMaxSeqLength = 65536,
    [ValidateSet('auto', 'efficient-expanded-gqa')]
    [string]$EvalAttentionBackend = 'efficient-expanded-gqa'
)

$ErrorActionPreference = 'Stop'
$Repo = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$TaskRoot = Join-Path $Repo 'benchmark\tasks\independent_eval_v1'
$DevEval = Join-Path $TaskRoot 'dev.jsonl'
$Gate = Join-Path $PSScriptRoot 'adapter_diagnostic_gate.py'
$Runner = Join-Path $Repo 'sft-data-gen\formal_sft_runner.py'
if (-not $OutputRoot) {
    $stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
    $OutputRoot = "D:\unsloth-workspace\runs\adapter-diagnostic-$stamp"
}

function Invoke-CheckedPython {
    param([Parameter(ValueFromRemainingArguments = $true)][string[]]$Arguments)
    Write-Host ('+ ' + $Python + ' ' + ($Arguments -join ' '))
    & $Python @Arguments | Out-Host
    if ($LASTEXITCODE -ne 0) {
        throw "Python 命令失败，exit=$LASTEXITCODE"
    }
}

function Invoke-Sentinel {
    param(
        [string]$TaskId,
        [string]$Phase,
        [int]$MaxNewTokens,
        [string]$Name
    )
    $taskFile = Join-Path $OutputRoot "$Name-task.jsonl"
    $runDir = Join-Path $OutputRoot "$Name-hf"
    $decision = Join-Path $OutputRoot "$Name-decision.json"
    Invoke-CheckedPython $Gate 'select' '--source' $DevEval '--task-id' $TaskId '--output' $taskFile
    Invoke-CheckedPython $Runner 'evaluate' '--execute' `
        '--model' $Model '--adapter' $Adapter '--eval-data' $taskFile `
        '--run-dir' $runDir '--run-role' 'sft' `
        '--eval-max-seq-length' $EvalMaxSeqLength `
        '--eval-max-new-tokens' $MaxNewTokens `
        '--eval-attention-backend' $EvalAttentionBackend '--seed' 3407
    $gateArgs = @(
        'gate', '--report', (Join-Path $runDir 'eval_report.json'),
        '--task-id', $TaskId, '--phase', $Phase, '--decision', $decision,
        '--model', $Model, '--adapter', $Adapter, '--tasks', $DevEval
    )
    if ($Phase -eq 'positive' -and $EffectiveDiagnosticOnly) {
        $gateArgs += '--local-only'
    }
    Invoke-CheckedPython $Gate @gateArgs
    return Get-Content $decision -Raw | ConvertFrom-Json
}

if (-not $LoopTasks -or $LoopTasks.Count -eq 0) {
    throw '至少需要一个公开长题任务。'
}
$allTaskIds = @($LoopTasks) + $PositiveTask
if (($allTaskIds | Where-Object { $_ -match 'blind' }).Count -gt 0) {
    throw '诊断任务不得包含 blind。'
}
if (($LoopTasks | Where-Object { $_ -eq $PositiveTask }).Count -gt 0) {
    throw '正对照任务不得与长题任务重复。'
}
$EffectiveDiagnosticOnly = $DiagnosticOnly -or $LoopTasks.Count -gt 1

Write-Host 'SparkPen 本地 HF adapter 两题诊断'
Write-Host "输出目录：$OutputRoot"
Write-Host "1. 公开长题 $($LoopTasks -join ', ')，每题最多 $LoopMaxNewTokens token"
Write-Host "2. 仅至少一题未触发机械复读时运行正对照 $PositiveTask，最多 $PositiveMaxNewTokens token"
Write-Host '3. 本脚本不训练、不生成 baseline、不读取 blind、不连接 AutoDL'
Write-Host "4. HF 评测注意力后端：$EvalAttentionBackend"
Write-Host "5. 仅本地诊断：$EffectiveDiagnosticOnly"

if (-not $Execute) {
    Write-Host '[DRY-RUN] 传入 -Execute 后才加载模型和写入运行目录。'
    exit 0
}

foreach ($path in @($Python, $Model, $Adapter, $DevEval, $Gate, $Runner)) {
    if (-not (Test-Path -LiteralPath $path)) {
        throw "必需路径不存在：$path"
    }
}
New-Item -ItemType Directory -Path $OutputRoot -Force | Out-Null
Invoke-CheckedPython (Join-Path $PSScriptRoot 'freeze_eval.py') 'validate' '--out-root' $TaskRoot '--split' 'dev'

$longDecisions = @()
$longIndex = 0
foreach ($taskId in $LoopTasks) {
    $longIndex++
    $safeTaskId = $taskId -replace '[^A-Za-z0-9_.-]', '_'
    $longDecisions += Invoke-Sentinel -TaskId $taskId -Phase 'loop' `
        -MaxNewTokens $LoopMaxNewTokens -Name ('{0:00}-long-{1}' -f $longIndex, $safeTaskId)
}

$metricsUnavailable = @($longDecisions | Where-Object {
        $_.task.diagnostic_metrics.status -ne 'PASS' -or $null -eq $_.task.mechanical_loop
    })
$hasNonMechanicalLong = @($longDecisions | Where-Object {
        $_.task.diagnostic_metrics.status -eq 'PASS' -and $_.task.mechanical_loop -eq $false
    }).Count -gt 0
$longSummary = [ordered]@{
    format_version = 'sparkpen-adapter-diagnostic-b6-v1'
    created_at = (Get-Date).ToUniversalTime().ToString('o')
    adapter = (Resolve-Path -LiteralPath $Adapter).Path
    model = (Resolve-Path -LiteralPath $Model).Path
    tasks_source = (Resolve-Path -LiteralPath $DevEval).Path
    eval_max_seq_length = $EvalMaxSeqLength
    loop_max_new_tokens = $LoopMaxNewTokens
    positive_max_new_tokens = $PositiveMaxNewTokens
    long_task_count = $longDecisions.Count
    long_tasks = $longDecisions
    metrics_status = if ($metricsUnavailable.Count) { 'FAIL' } else { 'PASS' }
    has_non_mechanical_long = $hasNonMechanicalLong
    positive_control = if ($metricsUnavailable.Count) { 'NOT_RUN_METRICS_UNAVAILABLE' } elseif ($hasNonMechanicalLong) { 'PENDING' } else { 'NOT_RUN_ALL_LONG_TASKS_MECHANICAL_LOOP' }
}
$longSummaryPath = Join-Path $OutputRoot '00-long-sentinels-summary.json'
$longSummary | ConvertTo-Json -Depth 50 | Set-Content -LiteralPath $longSummaryPath -Encoding UTF8
if ($metricsUnavailable.Count -gt 0) {
    throw "长题诊断指标缺失或无效，拒绝运行正对照；详见 $longSummaryPath"
}
if (-not $hasNonMechanicalLong) {
    Write-Host '诊断结束：所有长题均触发机械复读，未运行正对照。'
    exit 0
}

$positiveDecision = Invoke-Sentinel -TaskId $PositiveTask -Phase 'positive' `
    -MaxNewTokens $PositiveMaxNewTokens -Name '02-positive-control'
Write-Host "诊断结束：$($positiveDecision.status)"
$positiveDecision | ConvertTo-Json -Depth 50 | Set-Content -LiteralPath (Join-Path $OutputRoot '03-positive-control-summary.json') -Encoding UTF8
$failedLongTasks = @($longDecisions | Where-Object {
        $_.status -ne 'PROCEED_POSITIVE_CONTROL' -or $_.task.mechanical_loop -ne $false
    })
$longSummary.positive_control = $positiveDecision
$longSummary.overall_status = if ($failedLongTasks.Count -gt 0) {
    'STOP_MIXED_LONG_FAILURE'
} elseif ($EffectiveDiagnosticOnly) {
    'PASS_LOCAL_DIAGNOSTIC'
} else {
    $positiveDecision.status
}
$longSummary.cloud_merge_authorized = (
    $failedLongTasks.Count -eq 0 -and
    -not $EffectiveDiagnosticOnly -and
    $positiveDecision.cloud_merge_authorized -eq $true
)
$longSummary | ConvertTo-Json -Depth 50 | Set-Content -LiteralPath $longSummaryPath -Encoding UTF8
if ($longSummary.cloud_merge_authorized) {
    Write-Host '全部长题与正对照通过，云端 merge/Q8 已获机器授权。'
} else {
    Write-Host "本地诊断完成：$($longSummary.overall_status)；不授权云端 merge/Q8。"
}
