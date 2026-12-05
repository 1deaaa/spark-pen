param(
    [Parameter(Mandatory = $true)]
    [ValidatePattern("^[A-Za-z0-9_-]+$")]
    [string]$ProjectSeedId,

    [Parameter(Mandatory = $true)]
    [ValidateSet("novel", "script")]
    [string]$WorkspaceMode,

    [Parameter(Mandatory = $true)]
    [string]$Category,

    [string]$PromptFile = "prompts/w200_v3_seed.md",

    # 仅供可恢复批次使用；逻辑 project_seed_id 不变，物理目录必须是新的隔离目录。
    [string]$SeedDirectory = "",

    [ValidatePattern("^[A-Za-z0-9_-]+$")]
    [string]$RevisionSourceSeedId,

    [string]$RevisionPromptFile,

    [switch]$AllowExistingEmptySeed,

    [string]$Model = "",

    [string]$Effort = "",

    [ValidateRange(1, 120)]
    [int]$TimeoutMinutes = 30,

    [string]$PythonExe = "python",

    [string]$AgyExe = "C:\Users\AIDEA\AppData\Local\agy\bin\agy.exe"
)

$ErrorActionPreference = "Stop"

$SftRoot = (Resolve-Path -LiteralPath $PSScriptRoot).Path
$PenRoot = (Resolve-Path -LiteralPath (Join-Path $SftRoot "..")).Path
$SparkArcRoot = (Resolve-Path -LiteralPath (Join-Path $PenRoot "..")).Path
. (Join-Path $SftRoot "agent-models.ps1")
$ResolvedLiteraryModel = Resolve-SparkPenLiteraryModel -Model $Model -Effort $Effort -ConfigPath (Join-Path $PenRoot "agent-models.json")
$Model = $ResolvedLiteraryModel.Model
$Effort = $ResolvedLiteraryModel.Effort
$ModelConfigSource = $ResolvedLiteraryModel.ConfigPath
$PromptInputPath = if ([IO.Path]::IsPathRooted($PromptFile)) {
    $PromptFile
} else {
    Join-Path $SftRoot $PromptFile
}
$PromptPath = (Resolve-Path -LiteralPath $PromptInputPath).Path
$WorkspaceSeedsRoot = [IO.Path]::GetFullPath((Join-Path $SftRoot "workspace\seeds"))
$SeedPath = if ($SeedDirectory) {
    [IO.Path]::GetFullPath($SeedDirectory)
} else {
    [IO.Path]::GetFullPath((Join-Path $WorkspaceSeedsRoot $ProjectSeedId))
}
if (-not $SeedPath.StartsWith($WorkspaceSeedsRoot + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) {
    throw "SeedDirectory 必须位于 workspace/seeds 内：$SeedPath"
}
$IsRevision = -not [string]::IsNullOrWhiteSpace($RevisionSourceSeedId)
$SourceSeedPath = $null
$RevisionPromptPath = $null
if ($IsRevision) {
    if ([string]::IsNullOrWhiteSpace($RevisionPromptFile)) {
        throw "修订模式必须提供 RevisionPromptFile"
    }
    if ($RevisionSourceSeedId -eq $ProjectSeedId) {
        throw "修订输出种子 ID 不得与旧种子相同"
    }
    if ($RevisionSourceSeedId -match "(?i)_rev\d+$") {
        throw "修订最多一次；不能以修订种子作为新的修订源：$RevisionSourceSeedId"
    }
    $SourceSeedPath = [IO.Path]::GetFullPath((Join-Path $SftRoot ("workspace\seeds\" + $RevisionSourceSeedId)))
    $revisionPromptCandidate = if ([IO.Path]::IsPathRooted($RevisionPromptFile)) {
        $RevisionPromptFile
    }
    else {
        Join-Path $SftRoot $RevisionPromptFile
    }
    $RevisionPromptPath = (Resolve-Path -LiteralPath $revisionPromptCandidate).Path
    if ((Get-Item -LiteralPath $RevisionPromptPath).Length -le 0) {
        throw "修订提示文件为空：$RevisionPromptPath"
    }
}
$RunRoot = Join-Path $PenRoot ".tmp\antigravity-v3-seeds"
$RunId = "{0}-{1}-{2}" -f (Get-Date -Format "yyyyMMdd-HHmmssfff"), $PID, ([guid]::NewGuid().ToString("N").Substring(0, 8))
$ArtifactRoot = Join-Path $RunRoot $RunId
$InputRoot = Join-Path $ArtifactRoot "input-view"
$SourceViewRoot = if ($IsRevision) { Join-Path $InputRoot "source-seed" } else { $null }
$ReferenceRoot = Join-Path $ArtifactRoot "references"
$StreamPath = Join-Path $ArtifactRoot "generation.ndjson"
$ManifestPath = Join-Path $ArtifactRoot "seed-manifest.json"
$PromptSnapshotPath = Join-Path $ReferenceRoot "runtime-prompt.md"
$ParserGatePath = Join-Path $SftRoot "seed_parser_gate.py"
$ParserGateReportPath = Join-Path $ArtifactRoot "parser-gate.json"
$ParserGateLogPath = Join-Path $ArtifactRoot "parser-gate.log"
$OriginalPath = $env:PATH
$PathParts = $OriginalPath -split ";" | Where-Object { $_ -and $_ -notmatch "(?i)(^|[\/])git([\/]|$)" }

function Get-SparkPenFileSha256 {
    param([Parameter(Mandatory = $true)][string]$LiteralPath)
    $stream = [IO.File]::OpenRead([IO.Path]::GetFullPath($LiteralPath))
    try {
        $sha = [Security.Cryptography.SHA256]::Create()
        try {
            return ([BitConverter]::ToString($sha.ComputeHash($stream))).Replace("-", "").ToLowerInvariant()
        }
        finally {
            $sha.Dispose()
        }
    }
    finally {
        $stream.Dispose()
    }
}

function Get-SeedRelativePath {
    param(
        [Parameter(Mandatory = $true)][string]$Root,
        [Parameter(Mandatory = $true)][string]$Path
    )
    $resolvedRoot = [IO.Path]::GetFullPath($Root).TrimEnd([IO.Path]::DirectorySeparatorChar)
    $resolvedPath = [IO.Path]::GetFullPath($Path)
    $relativeMethod = [IO.Path].GetMethod("GetRelativePath", [Type[]]@([string], [string]))
    if ($null -ne $relativeMethod) {
        return [IO.Path]::GetRelativePath($resolvedRoot, $resolvedPath).Replace([IO.Path]::DirectorySeparatorChar, "/")
    }
    if (-not $resolvedPath.StartsWith($resolvedRoot + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) {
        throw "文件不在根目录内：$resolvedPath"
    }
    return $resolvedPath.Substring($resolvedRoot.Length + 1).Replace([IO.Path]::DirectorySeparatorChar, "/")
}

function Get-FileSnapshot {
    param([Parameter(Mandatory = $true)][string]$Root)
    $snapshot = @{}
    if (-not (Test-Path -LiteralPath $Root -PathType Container)) {
        return $snapshot
    }
    $resolved = (Resolve-Path -LiteralPath $Root).Path.TrimEnd([IO.Path]::DirectorySeparatorChar)
    Get-ChildItem -LiteralPath $resolved -File -Recurse | ForEach-Object {
        $relative = Get-SeedRelativePath -Root $resolved -Path $_.FullName
        $snapshot[$relative] = "{0}:{1}" -f $_.Length, (Get-SparkPenFileSha256 -LiteralPath $_.FullName)
    }
    return $snapshot
}

function Assert-InputUnchanged {
    param([Parameter(Mandatory = $true)][hashtable]$Baseline)
    $current = Get-FileSnapshot -Root $InputRoot
    $changes = [Collections.Generic.List[string]]::new()
    foreach ($key in $Baseline.Keys) {
        if (-not $current.ContainsKey($key)) { $changes.Add("删除：$key") }
        elseif ($current[$key] -ne $Baseline[$key]) { $changes.Add("修改：$key") }
    }
    foreach ($key in $current.Keys) {
        if (-not $Baseline.ContainsKey($key)) { $changes.Add("新增：$key") }
    }
    if ($changes.Count -gt 0) {
        throw "输入投影被修改：$($changes -join ', ')"
    }
}

function Copy-ReadOnlyReference {
    param(
        [Parameter(Mandatory = $true)][string]$Source,
        [Parameter(Mandatory = $true)][string]$Destination
    )
    $parent = Split-Path -Parent $Destination
    New-Item -ItemType Directory -Force -Path $parent | Out-Null
    Copy-Item -LiteralPath $Source -Destination $Destination -Force
    (Get-Item -LiteralPath $Destination).IsReadOnly = $true
}

function Copy-ReadOnlyTree {
    param(
        [Parameter(Mandatory = $true)][string]$Source,
        [Parameter(Mandatory = $true)][string]$Destination
    )
    New-Item -ItemType Directory -Force -Path $Destination | Out-Null
    $resolvedSource = (Resolve-Path -LiteralPath $Source).Path
    Get-ChildItem -LiteralPath $resolvedSource -File -Recurse | ForEach-Object {
        $relative = Get-SeedRelativePath -Root $resolvedSource -Path $_.FullName
        $destinationPath = Join-Path $Destination $relative
        New-Item -ItemType Directory -Force -Path (Split-Path -Parent $destinationPath) | Out-Null
        Copy-Item -LiteralPath $_.FullName -Destination $destinationPath -Force
        (Get-Item -LiteralPath $destinationPath).IsReadOnly = $true
    }
}

function Assert-SeedFiles {
    param(
        [Parameter(Mandatory = $true)][string]$Root,
        [Parameter(Mandatory = $true)][string]$ExpectedProjectSeedId,
        [Parameter(Mandatory = $true)][string]$ExpectedWorkspaceMode
    )
    $required = @(
        "seed_index.json",
        ".sparkarc\settings.json",
        "世界观.txt",
        "chr\characters.json",
        "character_relations.json",
        "梗概.txt",
        "节拍表.txt",
        "大纲.txt"
    )
    foreach ($relative in $required) {
        $path = Join-Path $Root $relative
        if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
            throw "种子缺少文件：$relative"
        }
        if ((Get-Item -LiteralPath $path).Length -le 0) {
            throw "种子文件为空：$relative"
        }
    }
    $allowed = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    foreach ($relative in $required) { [void]$allowed.Add($relative.Replace("\", "/")) }
    $actual = @(Get-ChildItem -LiteralPath $Root -File -Recurse | ForEach-Object {
        Get-SeedRelativePath -Root $Root -Path $_.FullName
    })
    $unexpected = @($actual | Where-Object { -not $allowed.Contains($_) })
    if ($unexpected.Count -gt 0) {
        throw "种子目录出现协议之外的文件：$($unexpected -join ', ')"
    }

    $index = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $Root "seed_index.json") | ConvertFrom-Json
    if ([string]$index.project_seed_id -ne $ExpectedProjectSeedId) { throw "seed_index.project_seed_id 不符" }
    if ([string]$index.workspace_mode -ne $ExpectedWorkspaceMode) { throw "seed_index.workspace_mode 不符" }
    $settings = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $Root ".sparkarc\settings.json") | ConvertFrom-Json
    if ([string]$settings.story_tags.workspace_mode -ne $ExpectedWorkspaceMode) { throw "story_tags.workspace_mode 不符" }
    if ($null -ne $settings.story_tags.style) { throw "种子不应提供 style profile" }
    if ($null -ne $settings.active_inspiration_id) { throw "种子不应提供 inspiration" }
    $characters = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $Root "chr\characters.json") | ConvertFrom-Json
    foreach ($property in $characters.PSObject.Properties) {
        if ($property.Name -notmatch "^-?\d+$") { throw "角色 key 不是数字 ID：$($property.Name)" }
        if (-not $property.Value.name -or -not $property.Value.content) { throw "角色记录不完整：$($property.Name)" }
    }
    foreach ($textFile in @("世界观.txt", "梗概.txt", "节拍表.txt", "大纲.txt")) {
        $text = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $Root $textFile)
        if ([string]::IsNullOrWhiteSpace($text)) { throw "文本种子为空：$textFile" }
    }
}

function Get-FileManifest {
    param([Parameter(Mandatory = $true)][string]$Root)
    @(
        Get-ChildItem -LiteralPath $Root -File -Recurse -ErrorAction SilentlyContinue | ForEach-Object {
            [ordered]@{
                relative_path = Get-SeedRelativePath -Root $Root -Path $_.FullName
                bytes = $_.Length
                sha256 = Get-SparkPenFileSha256 -LiteralPath $_.FullName
            }
        }
    )
}

function Assert-SnapshotUnchanged {
    param(
        [Parameter(Mandatory = $true)][hashtable]$Baseline,
        [Parameter(Mandatory = $true)][string]$Root,
        [Parameter(Mandatory = $true)][string]$Description
    )
    $current = Get-FileSnapshot -Root $Root
    $changes = [Collections.Generic.List[string]]::new()
    foreach ($key in $Baseline.Keys) {
        if (-not $current.ContainsKey($key)) { $changes.Add("删除：$key") }
        elseif ($current[$key] -ne $Baseline[$key]) { $changes.Add("修改：$key") }
    }
    foreach ($key in $current.Keys) {
        if (-not $Baseline.ContainsKey($key)) { $changes.Add("新增：$key") }
    }
    if ($changes.Count -gt 0) {
        throw "$Description 被修改：$($changes -join ', ')"
    }
}

function Resolve-PythonExecutable {
    if (Test-Path -LiteralPath $PythonExe -PathType Leaf) {
        return (Resolve-Path -LiteralPath $PythonExe).Path
    }
    $command = Get-Command $PythonExe -ErrorAction SilentlyContinue
    if ($null -eq $command) {
        throw "找不到 Python 解释器：$PythonExe"
    }
    return $command.Source
}

function Invoke-ParserGate {
    if (-not (Test-Path -LiteralPath $ParserGatePath -PathType Leaf)) {
        throw "找不到种子真实解析 gate：$ParserGatePath"
    }
    $python = Resolve-PythonExecutable
    $gateArgs = @(
        $ParserGatePath,
        "--seed-dir", $SeedPath,
        "--project-seed-id", $ProjectSeedId,
        "--workspace-mode", $WorkspaceMode,
        "--output", $ParserGateReportPath
    )
    $gateLines = [Collections.Generic.List[string]]::new()
    & $python @gateArgs 2>&1 | ForEach-Object {
        $line = [string]$_
        $gateLines.Add($line)
        Add-Content -LiteralPath $ParserGateLogPath -Value $line -Encoding UTF8
        Write-Host $line
    }
    $gateExitCode = $LASTEXITCODE
    if (-not (Test-Path -LiteralPath $ParserGateReportPath -PathType Leaf)) {
        throw "真实解析 gate 未生成报告，exit_code=$gateExitCode"
    }
    $gateReport = Get-Content -Raw -Encoding UTF8 -LiteralPath $ParserGateReportPath | ConvertFrom-Json
    $manifest.parser_gate_exit_code = $gateExitCode
    $manifest.parser_gate_decision = [string]$gateReport.decision
    $manifest.parser_gate_errors = @($gateReport.errors)
    if ($gateExitCode -ne 0 -or $gateReport.passed -ne $true) {
        throw "真实 SparkArc 解析 gate 未通过：$([string]$gateReport.decision)"
    }
}

if ($IsRevision) {
    if (-not (Test-Path -LiteralPath $SourceSeedPath -PathType Container)) {
        throw "找不到修订源种子：$SourceSeedPath"
    }
    Assert-SeedFiles -Root $SourceSeedPath -ExpectedProjectSeedId $RevisionSourceSeedId -ExpectedWorkspaceMode $WorkspaceMode
    $sourceSeedBaseline = Get-FileSnapshot -Root $SourceSeedPath
}

New-Item -ItemType Directory -Force -Path $RunRoot | Out-Null
New-Item -ItemType Directory -Force -Path $ArtifactRoot | Out-Null
New-Item -ItemType Directory -Force -Path $InputRoot | Out-Null
New-Item -ItemType Directory -Force -Path $ReferenceRoot | Out-Null
if (Test-Path -LiteralPath $SeedPath) {
    $existingSeedEntries = @(Get-ChildItem -LiteralPath $SeedPath -Force -ErrorAction Stop)
    if (-not $AllowExistingEmptySeed -or $existingSeedEntries.Count -gt 0) {
        throw "项目种子目录必须全新且唯一；仅允许重试本启动器创建的空目录：$SeedPath"
    }
}
New-Item -ItemType Directory -Force -Path $SeedPath | Out-Null

Copy-ReadOnlyReference -Source $PromptPath -Destination (Join-Path $InputRoot "w200_v3_seed.md")
Copy-ReadOnlyReference -Source (Join-Path $SftRoot "agents.md") -Destination (Join-Path $InputRoot "agents.md")
Copy-ReadOnlyReference -Source (Join-Path $SftRoot "production-guide.md") -Destination (Join-Path $InputRoot "production-guide.md")
if ($IsRevision) {
    Copy-ReadOnlyTree -Source $SourceSeedPath -Destination $SourceViewRoot
    Copy-ReadOnlyReference -Source $RevisionPromptPath -Destination (Join-Path $InputRoot "revision-request.md")
}
if ($WorkspaceMode -eq "script") {
    $arcFormat = Join-Path $SparkArcRoot "server\ARC_AI_Format.arc"
    if (Test-Path -LiteralPath $arcFormat -PathType Leaf) {
        Copy-ReadOnlyReference -Source $arcFormat -Destination (Join-Path $InputRoot "ARC_AI_Format.arc")
    }
}
$inputBaseline = Get-FileSnapshot -Root $InputRoot
$initialPrompt = Get-Content -Raw -Encoding UTF8 -LiteralPath $PromptPath
if ($IsRevision) {
    $revisionInstructions = Get-Content -Raw -Encoding UTF8 -LiteralPath $RevisionPromptPath
    $runtimeBoundary = @"

本轮运行时边界（优先级高于其他文字）：
- 当前项目 ID：$ProjectSeedId；当前模式：$WorkspaceMode；题材大类：$Category
- 这是对旧种子的一次且仅一次窄范围修订，不是新故事创作。
- 唯一可读取输入根：$InputRoot；旧种子只读副本：$SourceViewRoot
- 唯一可写项目目录：$SeedPath；不得修改、删除或覆盖旧种子目录：$SourceSeedPath
- 先阅读输入根中的 w200_v3_seed.md、agents.md、production-guide.md、revision-request.md 和 source-seed 中的 8 个旧文件；剧本还可阅读 ARC_AI_Format.arc
- 将旧种子完整复制到新目录，保留未被修订请求命中的内容；只按 revision-request.md 处理已授权的事实/结构一致性问题，不新增文学风格要求、角色、主线事件或生产元话语。
- 新目录中的 seed_index.project_seed_id 必须使用当前项目 ID；新目录必须最终包含协议要求的 8 个文件。
- 不读取任何其他路径，不读取评语、Oracle、候选、装配结果或报告；不得生成正文、accepted、训练记录或额外文件。
- 写完新项目文件后停止，不写新项目目录之外的内容。
"@
    $runtimePrompt = $initialPrompt + "`n`n【已授权修订请求】`n" + $revisionInstructions + $runtimeBoundary
}
else {
    $runtimeBoundary = @"

本轮运行时边界（优先级高于其他文字）：
- 当前项目 ID：$ProjectSeedId
- 当前模式：$WorkspaceMode
- 题材大类：$Category；具体故事由你决定
- 唯一可读取输入根：$InputRoot
- 唯一可写项目目录：$SeedPath
- 先阅读输入根中的 w200_v3_seed.md、agents.md、production-guide.md；剧本还可阅读 ARC_AI_Format.arc
- 不读取任何其他路径，不读取旧项目、旧稿、评语、Oracle、候选、装配结果或报告
- 写完项目文件后停止，不写项目目录之外的内容
"@
    $runtimePrompt = $initialPrompt + $runtimeBoundary
}
$runtimePrompt | Set-Content -LiteralPath $PromptSnapshotPath -Encoding UTF8
if ($IsRevision) {
    Get-FileManifest -Root $SourceSeedPath |
        ConvertTo-Json -Depth 20 |
        Set-Content -LiteralPath (Join-Path $ReferenceRoot "source-seed-manifest.json") -Encoding UTF8
}

$manifest = [ordered]@{
    schema_version = "sparkpen-agy-seed-run-v2"
    run_id = $RunId
    project_seed_id = $ProjectSeedId
    workspace_mode = $WorkspaceMode
    category = $Category
    revision_mode = $IsRevision
    revision_source_seed_id = if ($IsRevision) { $RevisionSourceSeedId } else { $null }
    revision_source_directory = if ($IsRevision) { $SourceSeedPath } else { $null }
    revision_prompt_source = if ($IsRevision) { $RevisionPromptPath } else { $null }
    revision_prompt_snapshot = if ($IsRevision) { Join-Path $InputRoot "revision-request.md" } else { $null }
    revision_attempt = if ($IsRevision) { 1 } else { 0 }
    revision_max_attempts = 1
    model = $Model
    effort = $Effort
    model_config_source = $ModelConfigSource
    prompt_source = $PromptPath
    prompt_snapshot = $PromptSnapshotPath
    input_view = $InputRoot
    seed_directory = $SeedPath
    sandbox_enabled = $true
    allowed_read_roots = @($InputRoot)
    allowed_write_roots = @($SeedPath)
    cli_executable = $AgyExe
    source_seed_files = if ($IsRevision) { @(Get-FileManifest -Root $SourceSeedPath) } else { @() }
    source_seed_unchanged = if ($IsRevision) { $null } else { $true }
    parser_gate_script = $ParserGatePath
    parser_gate_report = $ParserGateReportPath
    parser_gate_exit_code = $null
    parser_gate_decision = $null
    parser_gate_errors = @()
    decision = "not_started"
    exit_code = $null
    result_status = $null
    conversation_id = $null
    manual_intervention = $false
    retries = 0
    started_at = (Get-Date).ToUniversalTime().ToString("o")
    finished_at = $null
    error = $null
    files = @()
}
$manifest | ConvertTo-Json -Depth 20 | Set-Content -LiteralPath $ManifestPath -Encoding UTF8

try {
    if (-not (Test-Path -LiteralPath $AgyExe -PathType Leaf)) { throw "找不到 Antigravity CLI：$AgyExe" }
    $env:PATH = $PathParts -join ";"
    $args = @(
        "-p", $runtimePrompt,
        "--model", $Model,
        "--effort", $Effort,
        "--mode", "accept-edits",
        "--sandbox",
        "--add-dir", $InputRoot,
        "--add-dir", $SeedPath,
        "--output-format", "stream-json",
        "--print-timeout", "${TimeoutMinutes}m"
    )
    Push-Location -LiteralPath $InputRoot
    try {
        $lines = [Collections.Generic.List[string]]::new()
        & $AgyExe @args 2>&1 | ForEach-Object {
            $line = [string]$_
            $lines.Add($line)
            Add-Content -LiteralPath $StreamPath -Value $line -Encoding UTF8
            Write-Host $line
        }
    }
    finally {
        Pop-Location
    }
    $exitCode = $LASTEXITCODE
    $conversationId = $null
    $resultStatus = $null
    $initModel = $null
    foreach ($line in $lines) {
        try {
            $event = $line | ConvertFrom-Json
            if ($event.event -eq "init") {
                $conversationId = [string]$event.conversation_id
                $initModel = [string]$event.init.model
            }
            if ($event.event -eq "result") { $resultStatus = [string]$event.result.status }
        }
        catch {
        }
    }
    $manifest.exit_code = $exitCode
    $manifest.result_status = $resultStatus
    $manifest.conversation_id = $conversationId
    if (-not $conversationId) { throw "AGY 未返回 conversation_id" }
    if ($initModel -ne $Model) { throw "AGY 模型不符：$initModel != $Model" }
    if ($exitCode -ne 0 -or $resultStatus -ne "SUCCESS") {
        throw "AGY 双门禁失败：exit_code=$exitCode result_status=$resultStatus"
    }
    Assert-InputUnchanged -Baseline $inputBaseline
    if ($IsRevision) {
        Assert-SnapshotUnchanged -Baseline $sourceSeedBaseline -Root $SourceSeedPath -Description "旧种子"
        $manifest.source_seed_unchanged = $true
    }
    Assert-SeedFiles -Root $SeedPath -ExpectedProjectSeedId $ProjectSeedId -ExpectedWorkspaceMode $WorkspaceMode
    Invoke-ParserGate
    $manifest.decision = if ($IsRevision) { "revision_hard_gate_pass" } else { "seed_hard_gate_pass" }
}
catch {
    $manifest.decision = "blocked"
    $manifest.error = $_.Exception.Message
    throw
}
finally {
    $env:PATH = $OriginalPath
    if ($IsRevision) {
        try {
            Assert-SnapshotUnchanged -Baseline $sourceSeedBaseline -Root $SourceSeedPath -Description "旧种子"
            $manifest.source_seed_unchanged = $true
        }
        catch {
            $manifest.source_seed_unchanged = $false
            if (-not $manifest.error) {
                $manifest.error = $_.Exception.Message
            }
        }
    }
    if (-not (Test-Path -LiteralPath $ParserGateReportPath -PathType Leaf)) {
        try {
            Invoke-ParserGate
        }
        catch {
            $manifest.parser_gate_error = $_.Exception.Message
        }
    }
    $manifest.finished_at = (Get-Date).ToUniversalTime().ToString("o")
    $manifest.files = @(Get-FileManifest -Root $SeedPath)
    $manifest | ConvertTo-Json -Depth 20 | Set-Content -LiteralPath $ManifestPath -Encoding UTF8
}
