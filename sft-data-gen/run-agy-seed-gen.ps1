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

    [switch]$AllowExistingEmptySeed,

    [ValidateSet("gemini-3.7-flash-high")]
    [string]$Model = "gemini-3.7-flash-high",

    [ValidateRange(1, 120)]
    [int]$TimeoutMinutes = 30,

    [string]$AgyExe = "C:\Users\AIDEA\AppData\Local\agy\bin\agy.exe"
)

$ErrorActionPreference = "Stop"

$SftRoot = (Resolve-Path -LiteralPath $PSScriptRoot).Path
$PenRoot = (Resolve-Path -LiteralPath (Join-Path $SftRoot "..")).Path
$SparkArcRoot = (Resolve-Path -LiteralPath (Join-Path $PenRoot "..")).Path
$PromptPath = (Resolve-Path -LiteralPath (Join-Path $SftRoot $PromptFile)).Path
$SeedPath = [IO.Path]::GetFullPath((Join-Path $SftRoot ("workspace\seeds\" + $ProjectSeedId)))
$RunRoot = Join-Path $PenRoot ".tmp\antigravity-v3-seeds"
$RunId = Get-Date -Format "yyyyMMdd-HHmmssfff"
$ArtifactRoot = Join-Path $RunRoot $RunId
$InputRoot = Join-Path $ArtifactRoot "input-view"
$ReferenceRoot = Join-Path $ArtifactRoot "references"
$StreamPath = Join-Path $ArtifactRoot "generation.ndjson"
$ManifestPath = Join-Path $ArtifactRoot "seed-manifest.json"
$PromptSnapshotPath = Join-Path $ReferenceRoot "runtime-prompt.md"
$OriginalPath = $env:PATH
$PathParts = $OriginalPath -split ";" | Where-Object { $_ -and $_ -notmatch "(?i)(^|[\/])git([\/]|$)" }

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
        $snapshot[$relative] = "{0}:{1}" -f $_.Length, (Get-FileHash -Algorithm SHA256 -LiteralPath $_.FullName).Hash.ToLowerInvariant()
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

function Assert-SeedFiles {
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
        $path = Join-Path $SeedPath $relative
        if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
            throw "种子缺少文件：$relative"
        }
        if ((Get-Item -LiteralPath $path).Length -le 0) {
            throw "种子文件为空：$relative"
        }
    }
    $allowed = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    foreach ($relative in $required) { [void]$allowed.Add($relative.Replace("\", "/")) }
    $actual = @(Get-ChildItem -LiteralPath $SeedPath -File -Recurse | ForEach-Object {
        [IO.Path]::GetRelativePath($SeedPath, $_.FullName).Replace([IO.Path]::DirectorySeparatorChar, "/")
    })
    $unexpected = @($actual | Where-Object { -not $allowed.Contains($_) })
    if ($unexpected.Count -gt 0) {
        throw "种子目录出现协议之外的文件：$($unexpected -join ', ')"
    }

    $index = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $SeedPath "seed_index.json") | ConvertFrom-Json
    if ([string]$index.project_seed_id -ne $ProjectSeedId) { throw "seed_index.project_seed_id 不符" }
    if ([string]$index.workspace_mode -ne $WorkspaceMode) { throw "seed_index.workspace_mode 不符" }
    $settings = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $SeedPath ".sparkarc\settings.json") | ConvertFrom-Json
    if ([string]$settings.story_tags.workspace_mode -ne $WorkspaceMode) { throw "story_tags.workspace_mode 不符" }
    if ($null -ne $settings.story_tags.style) { throw "种子不应提供 style profile" }
    if ($null -ne $settings.active_inspiration_id) { throw "种子不应提供 inspiration" }
    $characters = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $SeedPath "chr\characters.json") | ConvertFrom-Json
    foreach ($property in $characters.PSObject.Properties) {
        if ($property.Name -notmatch "^-?\d+$") { throw "角色 key 不是数字 ID：$($property.Name)" }
        if (-not $property.Value.name -or -not $property.Value.content) { throw "角色记录不完整：$($property.Name)" }
    }
    foreach ($textFile in @("世界观.txt", "梗概.txt", "节拍表.txt", "大纲.txt")) {
        $text = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $SeedPath $textFile)
        if ([string]::IsNullOrWhiteSpace($text)) { throw "文本种子为空：$textFile" }
    }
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
if ($WorkspaceMode -eq "script") {
    $arcFormat = Join-Path $SparkArcRoot "server\ARC_AI_Format.arc"
    if (Test-Path -LiteralPath $arcFormat -PathType Leaf) {
        Copy-ReadOnlyReference -Source $arcFormat -Destination (Join-Path $InputRoot "ARC_AI_Format.arc")
    }
}
$inputBaseline = Get-FileSnapshot -Root $InputRoot
$initialPrompt = Get-Content -Raw -Encoding UTF8 -LiteralPath $PromptPath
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
$runtimePrompt | Set-Content -LiteralPath $PromptSnapshotPath -Encoding UTF8

$manifest = [ordered]@{
    schema_version = "sparkpen-agy-seed-run-v1"
    run_id = $RunId
    project_seed_id = $ProjectSeedId
    workspace_mode = $WorkspaceMode
    category = $Category
    model = $Model
    effort = "high"
    prompt_source = $PromptPath
    prompt_snapshot = $PromptSnapshotPath
    input_view = $InputRoot
    seed_directory = $SeedPath
    sandbox_enabled = $true
    allowed_read_roots = @($InputRoot)
    allowed_write_roots = @($SeedPath)
    cli_executable = $AgyExe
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
        "--effort", "high",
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
    if (-not $conversationId) { throw "AGY 未返回 conversation_id" }
    if ($initModel -ne $Model) { throw "AGY 模型不符：$initModel != $Model" }
    if ($exitCode -ne 0 -or $resultStatus -ne "SUCCESS") {
        throw "AGY 双门禁失败：exit_code=$exitCode result_status=$resultStatus"
    }
    Assert-InputUnchanged -Baseline $inputBaseline
    Assert-SeedFiles
    $manifest.decision = "seed_hard_gate_pass"
    $manifest.exit_code = $exitCode
    $manifest.result_status = $resultStatus
    $manifest.conversation_id = $conversationId
}
catch {
    $manifest.decision = "blocked"
    $manifest.error = $_.Exception.Message
    throw
}
finally {
    $env:PATH = $OriginalPath
    $manifest.finished_at = (Get-Date).ToUniversalTime().ToString("o")
    $manifest.files = @(
        Get-ChildItem -LiteralPath $SeedPath -File -Recurse -ErrorAction SilentlyContinue | ForEach-Object {
            [ordered]@{
                relative_path = Get-SeedRelativePath -Root $SeedPath -Path $_.FullName
                bytes = $_.Length
                sha256 = (Get-FileHash -Algorithm SHA256 -LiteralPath $_.FullName).Hash.ToLowerInvariant()
            }
        }
    )
    $manifest | ConvertTo-Json -Depth 20 | Set-Content -LiteralPath $ManifestPath -Encoding UTF8
}
