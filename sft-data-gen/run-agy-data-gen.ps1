param(
    [Parameter(Mandatory = $true)]
    [string]$PromptFile,

    [Parameter(Mandatory = $true)]
    [string]$CandidateDir,

    [Parameter(Mandatory = $true)]
    [string]$Commissions,

    [string[]]$ReferenceFiles = @(),

    [ValidateSet("gemini-3.7-flash-high")]
    [string]$Model = "gemini-3.7-flash-high",

    [ValidateRange(1, 120)]
    [int]$TimeoutMinutes = 30,

    [ValidateRange(0, 8)]
    [int]$MaxRepairRounds = 1,

    [ValidateRange(0.01, 0.90)]
    [double]$AuditWindow = 0.30,

    # 仅供确定性测试替换外部进程；正式运行使用默认绝对路径。
    [string]$AgyExe = "C:\Users\AIDEA\AppData\Local\agy\bin\agy.exe",

    [string]$PythonExe = "D:\APP\conda\envs\llm\python.exe",

    [string]$AuditScript = ""
)

$ErrorActionPreference = "Stop"

$SparkPenSftRoot = (Resolve-Path -LiteralPath $PSScriptRoot).Path
$SparkPenRoot = (Resolve-Path -LiteralPath (Join-Path $SparkPenSftRoot "..")).Path
$SparkArcRoot = (Resolve-Path -LiteralPath (Join-Path $SparkPenRoot "..")).Path
$SparkPenAgyExe = $AgyExe
$SparkPenPython = $PythonExe
$SparkPenAudit = if ($AuditScript) { (Resolve-Path -LiteralPath $AuditScript).Path } else { Join-Path $SparkPenSftRoot "raw_candidate_audit.py" }
$SparkPenPromptPath = (Resolve-Path -LiteralPath $PromptFile).Path
$SparkPenCandidatePath = [IO.Path]::GetFullPath((Join-Path $SparkPenSftRoot $CandidateDir))
$SparkPenCommissionsPath = (Resolve-Path -LiteralPath $Commissions).Path
$SparkPenWorkspaceRoot = [IO.Path]::GetFullPath((Join-Path $SparkPenSftRoot "workspace"))
$SparkPenLogRoot = Join-Path $SparkPenRoot ".tmp\antigravity"
$SparkPenRunId = Get-Date -Format "yyyyMMdd-HHmmssfff"
$SparkPenArtifactRoot = Join-Path $SparkPenLogRoot $SparkPenRunId
$SparkPenSnapshotRoot = Join-Path $SparkPenArtifactRoot "references"
$SparkPenInputViewRoot = Join-Path $SparkPenArtifactRoot "input-view"
$SparkPenRuntimePromptPath = Join-Path $SparkPenSnapshotRoot "runtime-prompt.md"
$SparkPenRunManifest = Join-Path $SparkPenArtifactRoot "run-manifest.json"
$SparkPenOutcome = "not_started"
$SparkPenError = $null
$SparkPenTurnSummaries = [Collections.Generic.List[object]]::new()
$SparkPenAuditReports = [Collections.Generic.List[string]]::new()

if (-not (Test-Path -LiteralPath $SparkPenAgyExe -PathType Leaf)) {
    throw "找不到 Antigravity CLI：$SparkPenAgyExe"
}
if (-not (Test-Path -LiteralPath $SparkPenPython -PathType Leaf)) {
    throw "找不到指定 Python：$SparkPenPython"
}
if (-not $SparkPenCandidatePath.StartsWith($SparkPenWorkspaceRoot + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) {
    throw "候选目录必须位于 sft-data-gen/workspace：$SparkPenCandidatePath"
}

# 新批次拒绝复用任何已有目录，避免旧文件在无人值守重跑时伪装成新产物。
if (Test-Path -LiteralPath $SparkPenCandidatePath) {
    throw "候选目录必须是全新且唯一的路径，拒绝复用：$SparkPenCandidatePath"
}

New-Item -ItemType Directory -Force -Path $SparkPenLogRoot | Out-Null
New-Item -ItemType Directory -Force -Path $SparkPenArtifactRoot | Out-Null
New-Item -ItemType Directory -Force -Path $SparkPenSnapshotRoot | Out-Null
New-Item -ItemType Directory -Force -Path $SparkPenCandidatePath | Out-Null
$SparkPenInputViewRoot = [IO.Path]::GetFullPath($SparkPenInputViewRoot)
$SparkPenCommissionRows = Get-Content -Encoding UTF8 -LiteralPath $SparkPenCommissionsPath |
    Where-Object { $_.Trim() } |
    ForEach-Object { $_ | ConvertFrom-Json }
if (-not $SparkPenCommissionRows -or $SparkPenCommissionRows.Count -eq 0) {
    throw "委任清单为空"
}
$SparkPenProjectIds = @(
    $SparkPenCommissionRows |
        ForEach-Object { [string]$_.project_seed_id } |
        Where-Object { $_ } |
        Sort-Object -Unique
)
if ($SparkPenProjectIds.Count -ne 1) {
    throw "委任清单必须属于同一个 project_seed_id，无法建立隔离输入视图"
}
$SparkPenProjectSeedId = $SparkPenProjectIds[0]
if ($SparkPenProjectSeedId -match "[\\/\x00-\x1F]") {
    throw "委任存在非法 project_seed_id：$SparkPenProjectSeedId"
}
$SparkPenSeedSourceRoot = Join-Path $SparkPenSftRoot ("workspace\seeds\" + $SparkPenProjectSeedId)
if (-not (Test-Path -LiteralPath $SparkPenSeedSourceRoot -PathType Container)) {
    throw "找不到项目种子目录：$SparkPenSeedSourceRoot"
}
$SparkPenExpectedNames = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
foreach ($SparkPenCommission in $SparkPenCommissionRows) {
    $SparkPenId = [string]$SparkPenCommission.id
    if (-not $SparkPenId -or $SparkPenId -match "[\\/\x00-\x1F]") {
        throw "委任存在非法 id：$SparkPenId"
    }
    $SparkPenSuffix = if ($SparkPenCommission.mode -eq "novel") { ".md" } else { ".arc" }
    $SparkPenExpectedName = "$SparkPenId$SparkPenSuffix"
    if (-not $SparkPenExpectedNames.Add($SparkPenExpectedName)) {
        throw "委任存在重复候选文件：$SparkPenExpectedName"
    }
    $SparkPenTarget = 0
    if (-not [int]::TryParse([string]$SparkPenCommission.target_chars, [ref]$SparkPenTarget) -or $SparkPenTarget -le 0) {
        throw "委任存在非法 target_chars：$SparkPenId"
    }
}
$SparkPenCommissionMinimum = ($SparkPenCommissionRows | ForEach-Object {
    $target = [double]$_.target_chars
    [math]::Floor($target * (1.0 - $AuditWindow))
} | Measure-Object -Minimum).Minimum
$SparkPenAuditMinChars = [math]::Max(1, [int]$SparkPenCommissionMinimum)
$SparkPenOriginalPath = $env:PATH
$SparkPenPathParts = $SparkPenOriginalPath -split ";" | Where-Object {
    $_ -and $_ -notmatch "(?i)(^|[\\/])git([\\/]|$)"
}

function Get-SparkPenRelativeFileName {
    param([Parameter(Mandatory = $true)][string]$Path)
    return [IO.Path]::GetRelativePath($SparkPenCandidatePath, $Path).Replace([IO.Path]::DirectorySeparatorChar, "/")
}

function Copy-SparkPenReadOnlyFile {
    param(
        [Parameter(Mandatory = $true)][string]$Source,
        [Parameter(Mandatory = $true)][string]$Destination
    )
    if (-not (Test-Path -LiteralPath $Source -PathType Leaf)) {
        throw "隔离输入缺少文件：$Source"
    }
    $destinationParent = Split-Path -Parent $Destination
    New-Item -ItemType Directory -Force -Path $destinationParent | Out-Null
    Copy-Item -LiteralPath $Source -Destination $Destination -Force
    (Get-Item -LiteralPath $Destination).IsReadOnly = $true
}

function Write-SparkPenReadOnlyJsonProjection {
    param(
        [Parameter(Mandatory = $true)][string]$Source,
        [Parameter(Mandatory = $true)][string]$Destination,
        [Parameter(Mandatory = $true)][string[]]$Properties
    )
    if (-not (Test-Path -LiteralPath $Source -PathType Leaf)) {
        throw "隔离输入缺少 JSON：$Source"
    }
    $sourceObject = Get-Content -Raw -Encoding UTF8 -LiteralPath $Source | ConvertFrom-Json
    $projection = [ordered]@{}
    foreach ($property in $Properties) {
        $propertyValue = $sourceObject.PSObject.Properties[$property]
        if ($null -ne $propertyValue) {
            $projection[$property] = $propertyValue.Value
        }
    }
    $destinationParent = Split-Path -Parent $Destination
    New-Item -ItemType Directory -Force -Path $destinationParent | Out-Null
    $projection | ConvertTo-Json -Depth 30 | Set-Content -LiteralPath $Destination -Encoding UTF8
    (Get-Item -LiteralPath $Destination).IsReadOnly = $true
}

function Write-SparkPenCharactersProjection {
    param(
        [Parameter(Mandatory = $true)][string]$Source,
        [Parameter(Mandatory = $true)][string]$Destination
    )
    if (-not (Test-Path -LiteralPath $Source -PathType Leaf)) {
        throw "隔离输入缺少角色 JSON：$Source"
    }
    $sourceObject = Get-Content -Raw -Encoding UTF8 -LiteralPath $Source | ConvertFrom-Json
    $projection = [ordered]@{}
    $nextId = 0
    foreach ($property in $sourceObject.PSObject.Properties) {
        $rawId = [string]$property.Name
        if ($rawId -match "^-?\d+$") {
            $characterId = [string]([int]$rawId)
        }
        else {
            while ($projection.Contains($nextId.ToString())) {
                $nextId++
            }
            $characterId = $nextId.ToString()
            $nextId++
        }
        $record = $property.Value
        $projection[$characterId] = [ordered]@{
            name = [string]($record.name ?? $rawId)
            content = [string]($record.content ?? "")
        }
    }
    $destinationParent = Split-Path -Parent $Destination
    New-Item -ItemType Directory -Force -Path $destinationParent | Out-Null
    $projection | ConvertTo-Json -Depth 30 | Set-Content -LiteralPath $Destination -Encoding UTF8
    (Get-Item -LiteralPath $Destination).IsReadOnly = $true
}

function Get-SparkPenFileSnapshot {
    param(
        [Parameter(Mandatory = $true)][string]$Root,
        [string]$ExcludeRoot = ""
    )
    $snapshot = @{}
    if (-not (Test-Path -LiteralPath $Root -PathType Container)) {
        return $snapshot
    }
    $resolvedRoot = (Resolve-Path -LiteralPath $Root).Path.TrimEnd([IO.Path]::DirectorySeparatorChar)
    $excludePrefix = ""
    if ($ExcludeRoot) {
        $resolvedExclude = [IO.Path]::GetFullPath($ExcludeRoot).TrimEnd([IO.Path]::DirectorySeparatorChar)
        $excludePrefix = $resolvedExclude + [IO.Path]::DirectorySeparatorChar
    }
    Get-ChildItem -LiteralPath $resolvedRoot -File -Recurse | ForEach-Object {
        $fullPath = [IO.Path]::GetFullPath($_.FullName)
        if ($excludePrefix -and $fullPath.StartsWith($excludePrefix, [StringComparison]::OrdinalIgnoreCase)) {
            return
        }
        $relative = [IO.Path]::GetRelativePath($resolvedRoot, $fullPath).Replace([IO.Path]::DirectorySeparatorChar, "/")
        $hash = (Get-FileHash -Algorithm SHA256 -LiteralPath $fullPath).Hash.ToLowerInvariant()
        $snapshot[$relative] = "{0}:{1}" -f $_.Length, $hash
    }
    return $snapshot
}

function Assert-SparkPenSnapshotUnchanged {
    param(
        [Parameter(Mandatory = $true)][hashtable]$Baseline,
        [Parameter(Mandatory = $true)][string]$Root,
        [string]$ExcludeRoot = "",
        [Parameter(Mandatory = $true)][string]$Label
    )
    $current = Get-SparkPenFileSnapshot -Root $Root -ExcludeRoot $ExcludeRoot
    $changes = [Collections.Generic.List[string]]::new()
    foreach ($relative in $Baseline.Keys) {
        if (-not $current.ContainsKey($relative)) {
            $changes.Add("删除：$relative")
        } elseif ($current[$relative] -ne $Baseline[$relative]) {
            $changes.Add("修改：$relative")
        }
    }
    foreach ($relative in $current.Keys) {
        if (-not $Baseline.ContainsKey($relative)) {
            $changes.Add("新增：$relative")
        }
    }
    if ($changes.Count -gt 0) {
        throw "$Label发生越界变更：$($changes -join ', ')"
    }
}

function Initialize-SparkPenInputView {
    New-Item -ItemType Directory -Force -Path $SparkPenInputViewRoot | Out-Null

    # 作者提示通过 -p 直接传入；这里保留同一份只读副本，供需要核对协议的回合读取。
    Copy-SparkPenReadOnlyFile -Source $SparkPenPromptPath -Destination (Join-Path $SparkPenInputViewRoot "prompt.md")
    foreach ($fileName in @("literary-author-v2.md", "agents.md", "production-guide.md")) {
        Copy-SparkPenReadOnlyFile `
            -Source (Join-Path $SparkPenSftRoot $fileName) `
            -Destination (Join-Path $SparkPenInputViewRoot $fileName)
    }
    $arcFormatSource = Join-Path $SparkArcRoot "server\ARC_AI_Format.arc"
    if (Test-Path -LiteralPath $arcFormatSource -PathType Leaf) {
        Copy-SparkPenReadOnlyFile `
            -Source $arcFormatSource `
            -Destination (Join-Path $SparkPenInputViewRoot "ARC_AI_Format.arc")
    }

    $stagedSeedRoot = Join-Path $SparkPenInputViewRoot ("workspace\seeds\" + $SparkPenProjectSeedId)
    foreach ($fileName in @("世界观.txt", "大纲.txt", "梗概.txt", "节拍表.txt")) {
        Copy-SparkPenReadOnlyFile `
            -Source (Join-Path $SparkPenSeedSourceRoot $fileName) `
            -Destination (Join-Path $stagedSeedRoot $fileName)
    }
    Write-SparkPenCharactersProjection `
        -Source (Join-Path $SparkPenSeedSourceRoot "chr\characters.json") `
        -Destination (Join-Path $stagedSeedRoot "chr\characters.json")
    $relationsSource = Join-Path $SparkPenSeedSourceRoot "character_relations.json"
    if (Test-Path -LiteralPath $relationsSource -PathType Leaf) {
        Copy-SparkPenReadOnlyFile `
            -Source $relationsSource `
            -Destination (Join-Path $stagedSeedRoot "character_relations.json")
    }
    Write-SparkPenReadOnlyJsonProjection `
        -Source (Join-Path $SparkPenSeedSourceRoot ".sparkarc\settings.json") `
        -Destination (Join-Path $stagedSeedRoot ".sparkarc\settings.json") `
        -Properties @("story_tags")
    # 不投影 seed_context：它是历史装配缓存，包含重复大纲/前情，不能成为作者输入。

    $stagedCommissionPath = Join-Path $SparkPenInputViewRoot ("workspace\manifests\" + [IO.Path]::GetFileName($SparkPenCommissionsPath))
    Copy-SparkPenReadOnlyFile -Source $SparkPenCommissionsPath -Destination $stagedCommissionPath
}

function Assert-SparkPenNoUnexpectedFiles {
    $actual = @(Get-ChildItem -LiteralPath $SparkPenCandidatePath -File -Recurse | ForEach-Object {
        Get-SparkPenRelativeFileName -Path $_.FullName
    })
    $unexpected = @($actual | Where-Object { -not $SparkPenExpectedNames.Contains($_) })
    if ($unexpected.Count -gt 0) {
        throw "候选目录出现委任之外的文件：$($unexpected -join ', ')"
    }
}

function Assert-SparkPenFinalFiles {
    Assert-SparkPenNoUnexpectedFiles
    $actual = @(Get-ChildItem -LiteralPath $SparkPenCandidatePath -File -Recurse | ForEach-Object {
        Get-SparkPenRelativeFileName -Path $_.FullName
    })
    $missing = @($SparkPenExpectedNames | Where-Object { $_ -notin $actual })
    if ($missing.Count -gt 0) {
        throw "硬门禁通过前仍缺少候选文件：$($missing -join ', ')"
    }
    foreach ($name in $SparkPenExpectedNames) {
        $path = Join-Path $SparkPenCandidatePath $name
        if ((Get-Item -LiteralPath $path).Length -le 0) {
            throw "候选文件为空：$name"
        }
    }
}

function Save-SparkPenCandidateSnapshot {
    param([Parameter(Mandatory = $true)][string]$Label)
    $destination = Join-Path $SparkPenArtifactRoot "$Label-candidates"
    if (Test-Path -LiteralPath $destination) {
        Remove-Item -LiteralPath $destination -Recurse -Force
    }
    Copy-Item -LiteralPath $SparkPenCandidatePath -Destination $destination -Recurse -Force
    return $destination
}

function Save-SparkPenRunManifest {
    param([string]$Decision = $SparkPenOutcome, [string]$ErrorMessage = $SparkPenError)
    $candidateFiles = @()
    if (Test-Path -LiteralPath $SparkPenCandidatePath) {
        $candidateFiles = @(Get-ChildItem -LiteralPath $SparkPenCandidatePath -File -Recurse | ForEach-Object {
            [ordered]@{
                relative_path = Get-SparkPenRelativeFileName -Path $_.FullName
                bytes = $_.Length
                sha256 = (Get-FileHash -Algorithm SHA256 -LiteralPath $_.FullName).Hash.ToLowerInvariant()
            }
        })
    }
    $manifest = [ordered]@{
        schema_version = "sparkpen-agy-run-v2"
        run_id = $SparkPenRunId
        # AGY 实际在输入投影根运行；脚本所在目录另行记录，避免把两者混淆。
        working_directory = $SparkPenInputViewRoot
        script_directory = $SparkPenSftRoot
        candidate_directory = $SparkPenCandidatePath
        commissions = $SparkPenCommissionsPath
        prompt_snapshot = (Join-Path $SparkPenSnapshotRoot "prompt.md")
        runtime_prompt_snapshot = $SparkPenRuntimePromptPath
        reference_manifest = (Join-Path $SparkPenSnapshotRoot "manifest.json")
        input_view_directory = $SparkPenInputViewRoot
        allowed_read_roots = @($SparkPenInputViewRoot)
        allowed_write_roots = @($SparkPenCandidatePath)
        sandbox_enabled = $true
        boundary_check = "input_view_and_workspace_snapshot_after_each_turn"
        isolation_note = "当前为工作区内输入投影与快照校验，用于防止误读；不等于 OS 级安全隔离证明。"
        model = $Model
        effort = "high"
        timeout_minutes = $TimeoutMinutes
        audit_window = $AuditWindow
        audit_min_chars_from_commissions = $SparkPenAuditMinChars
        cli_executable = $SparkPenAgyExe
        python_executable = $SparkPenPython
        audit_script = $SparkPenAudit
        decision = $Decision
        error = $ErrorMessage
        turns = @($SparkPenTurnSummaries)
        audit_reports = @($SparkPenAuditReports)
        candidate_files = $candidateFiles
    }
    $manifest | ConvertTo-Json -Depth 20 | Set-Content -LiteralPath $SparkPenRunManifest -Encoding UTF8
}

# 保留真实传入提示、委任和显式引用的不可变快照；装配后的 messages 不替代这些快照。
$SparkPenReferenceSources = @($SparkPenPromptPath, $SparkPenCommissionsPath) + @($ReferenceFiles)
$SparkPenReferenceRows = [Collections.Generic.List[object]]::new()
$SparkPenSeenReferences = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
Copy-Item -LiteralPath $SparkPenPromptPath -Destination (Join-Path $SparkPenSnapshotRoot "prompt.md") -Force
$SparkPenReferenceIndex = 0
foreach ($source in $SparkPenReferenceSources) {
    $resolved = (Resolve-Path -LiteralPath $source).Path
    if (-not (Test-Path -LiteralPath $resolved -PathType Leaf)) {
        throw "引用不是文件：$resolved"
    }
    if (-not $SparkPenSeenReferences.Add($resolved)) {
        continue
    }
    $hash = Get-FileHash -Algorithm SHA256 -LiteralPath $resolved
    $leaf = [IO.Path]::GetFileName($resolved)
    $snapshotName = "ref_{0:D2}_{1}" -f $SparkPenReferenceIndex, $leaf
    $snapshotPath = Join-Path $SparkPenSnapshotRoot $snapshotName
    Copy-Item -LiteralPath $resolved -Destination $snapshotPath -Force
    $SparkPenReferenceRows.Add([ordered]@{
        source = $resolved
        snapshot = $snapshotPath
        bytes = (Get-Item -LiteralPath $resolved).Length
        sha256 = $hash.Hash.ToLowerInvariant()
    })
    $SparkPenReferenceIndex++
}
$SparkPenReferenceRows | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath (Join-Path $SparkPenSnapshotRoot "manifest.json") -Encoding UTF8
Initialize-SparkPenInputView
$SparkPenInputViewBaseline = Get-SparkPenFileSnapshot -Root $SparkPenInputViewRoot
$SparkPenWorkspaceBaseline = Get-SparkPenFileSnapshot -Root $SparkPenWorkspaceRoot -ExcludeRoot $SparkPenCandidatePath
Save-SparkPenRunManifest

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
        "--sandbox",
        "--add-dir", $SparkPenInputViewRoot,
        "--add-dir", $SparkPenCandidatePath,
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
    $SparkPenExitCode = $LASTEXITCODE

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
    $SparkPenInitModel = $null
    foreach ($SparkPenLine in $SparkPenLines) {
        try {
            $SparkPenEvent = $SparkPenLine | ConvertFrom-Json
            if ($SparkPenEvent.event -eq "init") {
                $SparkPenInitModel = [string]$SparkPenEvent.init.model
            }
        }
        catch {
        }
    }
    if ($SparkPenInitModel -ne $Model) {
        throw "AGY 实际模型与锁定模型不一致：$SparkPenInitModel != $Model"
    }
    if ($SparkPenExitCode -ne 0 -or $SparkPenResultStatus -ne "SUCCESS") {
        throw "AGY 双门禁失败：exit_code=$SparkPenExitCode result_status=$SparkPenResultStatus"
    }
    return [PSCustomObject]@{
        conversation_id = $SparkPenDetectedConversation
        exit_code = $SparkPenExitCode
        result_status = $SparkPenResultStatus
        model = $SparkPenInitModel
        log_path = $LogPath
    }
}

try {
    # 额外移除 Git 的 PATH 入口；Antigravity 权限配置也显式拒绝 Git。
    $env:PATH = $SparkPenPathParts -join ";"
    $SparkPenInitialPrompt = Get-Content -Raw -Encoding UTF8 -LiteralPath $SparkPenPromptPath
    $SparkPenRuntimeBoundary = @"

本轮运行时隔离边界（优先级高于文件中的路径示例）：
- 可读取的输入根只有：$SparkPenInputViewRoot
- 唯一可写的候选绝对目录只有：$SparkPenCandidatePath
- 请从可读输入根中的 workspace/seeds/$SparkPenProjectSeedId/、workspace/manifests/$([IO.Path]::GetFileName($SparkPenCommissionsPath))、literary-author-v2.md、agents.md、production-guide.md 和（剧本需要时）ARC_AI_Format.arc 读取材料。
- 角色 JSON 已投影为 SparkArc 数字角色 ID；不要读取或修改任何其他路径；不要读取 Oracle、评审、旧稿、装配结果或报告。
- 当前边界是工作区内的输入投影与快照校验，用于防止误读，不是 OS 级安全隔离证明。
"@
    $SparkPenRuntimePrompt = $SparkPenInitialPrompt + $SparkPenRuntimeBoundary
    $SparkPenRuntimePrompt | Set-Content -LiteralPath $SparkPenRuntimePromptPath -Encoding UTF8

    Push-Location -LiteralPath $SparkPenInputViewRoot
    try {
        $SparkPenTurn = Invoke-SparkPenAgyTurn `
            -Prompt $SparkPenRuntimePrompt `
            -LogPath (Join-Path $SparkPenLogRoot "$SparkPenRunId-generation.ndjson")
        $SparkPenConversationId = $SparkPenTurn.conversation_id
        $SparkPenTurnSummaries.Add($SparkPenTurn)
        Assert-SparkPenNoUnexpectedFiles
        Assert-SparkPenSnapshotUnchanged -Baseline $SparkPenInputViewBaseline -Root $SparkPenInputViewRoot -Label "隔离输入视图"
        Assert-SparkPenSnapshotUnchanged -Baseline $SparkPenWorkspaceBaseline -Root $SparkPenWorkspaceRoot -ExcludeRoot $SparkPenCandidatePath -Label "原工作区"
        Save-SparkPenCandidateSnapshot -Label "initial" | Out-Null
        Save-SparkPenRunManifest

        for ($SparkPenRound = 0; $SparkPenRound -le $MaxRepairRounds; $SparkPenRound++) {
            $SparkPenReport = Join-Path $SparkPenLogRoot "$SparkPenRunId-audit-$SparkPenRound.jsonl"
            $SparkPenAuditLines = [Collections.Generic.List[string]]::new()
            & $SparkPenPython $SparkPenAudit $SparkPenCandidatePath `
                --commissions $SparkPenCommissionsPath `
                --min-chars $SparkPenAuditMinChars `
                --window $AuditWindow `
                -o $SparkPenReport 2>&1 | ForEach-Object {
                    $SparkPenAuditLine = [string]$_
                    $SparkPenAuditLines.Add($SparkPenAuditLine)
                    Write-Host $SparkPenAuditLine
                }
            $SparkPenAuditExit = $LASTEXITCODE
            $SparkPenAuditReports.Add($SparkPenReport)
            Assert-SparkPenSnapshotUnchanged -Baseline $SparkPenInputViewBaseline -Root $SparkPenInputViewRoot -Label "隔离输入视图"
            Assert-SparkPenSnapshotUnchanged -Baseline $SparkPenWorkspaceBaseline -Root $SparkPenWorkspaceRoot -ExcludeRoot $SparkPenCandidatePath -Label "原工作区"
            Save-SparkPenRunManifest

            if ($SparkPenAuditExit -eq 0) {
                Assert-SparkPenFinalFiles
                $SparkPenOutcome = "hard_gate_pass"
                Write-Host "无人值守原稿硬门禁已通过。conversation_id=$SparkPenConversationId"
                break
            }
            if ($SparkPenRound -ge $MaxRepairRounds) {
                throw "达到最大自动修订轮数，原稿硬门禁仍失败。报告：$SparkPenReport"
            }

            Assert-SparkPenNoUnexpectedFiles
            $SparkPenRepairPrompt = @"
$SparkPenRuntimeBoundary
外层原稿硬门禁未通过。只处理报告中 verdict=REJECT 的文件，已通过文件禁止改动。只根据委任、真实格式协议和下方客观审计原因修正；不得加入批次、版本、评审、返修说明或生产元话语，不得修改委任目标、项目事实、story_unit 边界或输出格式。不得运行 Git、不得下载或启动训练。写完后停止，外层会再次独立审计。

本轮硬门禁输出：
$($SparkPenAuditLines -join "`n")
"@
            $SparkPenTurn = Invoke-SparkPenAgyTurn `
                -Prompt $SparkPenRepairPrompt `
                -ConversationId $SparkPenConversationId `
                -LogPath (Join-Path $SparkPenLogRoot "$SparkPenRunId-repair-$($SparkPenRound + 1).ndjson")
            $SparkPenConversationId = $SparkPenTurn.conversation_id
            $SparkPenTurnSummaries.Add($SparkPenTurn)
            Assert-SparkPenNoUnexpectedFiles
            Assert-SparkPenSnapshotUnchanged -Baseline $SparkPenInputViewBaseline -Root $SparkPenInputViewRoot -Label "隔离输入视图"
            Assert-SparkPenSnapshotUnchanged -Baseline $SparkPenWorkspaceBaseline -Root $SparkPenWorkspaceRoot -ExcludeRoot $SparkPenCandidatePath -Label "原工作区"
            Save-SparkPenCandidateSnapshot -Label "repair-$($SparkPenRound + 1)" | Out-Null
            Save-SparkPenRunManifest
        }
        if ($SparkPenOutcome -ne "hard_gate_pass") {
            throw "原稿硬门禁未完成"
        }
    }
    finally {
        Pop-Location
    }
}
catch {
    $SparkPenOutcome = "blocked"
    $SparkPenError = $_.Exception.Message
    Save-SparkPenRunManifest
    throw
}
finally {
    $env:PATH = $SparkPenOriginalPath
    Save-SparkPenRunManifest
}
