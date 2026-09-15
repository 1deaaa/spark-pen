param(
    [switch]$Execute,
    [string]$Python = 'D:\APP\conda\envs\unsloth\python.exe',
    [string]$Model = 'D:\unsloth-workspace\models\qwopus-v3',
    [string]$Adapter = 'D:\unsloth-workspace\runs\autodl-20260914-train-only-b1\adapter-final',
    [string]$OutputRoot = '',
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
$LoopTask = 'dev_real_07_l1800'
$PositiveTask = 'dev_real_01_l1200'
if (-not $OutputRoot) {
    $stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
    $OutputRoot = "D:\unsloth-workspace\runs\adapter-diagnostic-$stamp"
}

function Invoke-CheckedPython {
    param([Parameter(ValueFromRemainingArguments = $true)][string[]]$Arguments)
    Write-Host ('+ ' + $Python + ' ' + ($Arguments -join ' '))
    & $Python @Arguments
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
    Invoke-CheckedPython $Gate 'gate' '--report' (Join-Path $runDir 'eval_report.json') `
        '--task-id' $TaskId '--phase' $Phase '--decision' $decision `
        '--model' $Model '--adapter' $Adapter
    return Get-Content $decision -Raw | ConvertFrom-Json
}

Write-Host 'SparkPen 本地 HF adapter 两题诊断'
Write-Host "输出目录：$OutputRoot"
Write-Host "1. 已知循环题 $LoopTask，最多 $LoopMaxNewTokens token"
Write-Host "2. 仅第一题自然 EOS 后运行正对照 $PositiveTask，最多 $PositiveMaxNewTokens token"
Write-Host '3. 本脚本不训练、不生成 baseline、不读取 blind、不连接 AutoDL'
Write-Host "4. HF 评测注意力后端：$EvalAttentionBackend"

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
Invoke-CheckedPython (Join-Path $PSScriptRoot 'freeze_eval.py') 'validate' '--out-root' $TaskRoot

$loopDecision = Invoke-Sentinel -TaskId $LoopTask -Phase 'loop' `
    -MaxNewTokens $LoopMaxNewTokens -Name '01-loop-sentinel'
if ($loopDecision.status -ne 'PROCEED_POSITIVE_CONTROL') {
    Write-Host "诊断结束：$($loopDecision.status)"
    Write-Host '无需开启 AutoDL；进入训练/数据配方归因。'
    exit 0
}

$positiveDecision = Invoke-Sentinel -TaskId $PositiveTask -Phase 'positive' `
    -MaxNewTokens $PositiveMaxNewTokens -Name '02-positive-control'
Write-Host "诊断结束：$($positiveDecision.status)"
if ($positiveDecision.status -eq 'PROCEED_CLOUD_MERGE') {
    Write-Host '可以把 02-positive-control-decision.json 同步到云端，执行 BF16 merge 与 Q8_0 转换。'
} else {
    Write-Host '无需开启 AutoDL；进入训练/数据配方归因。'
}
