param(
    [Parameter(Mandatory = $true)]
    [string]$PromptFile,

    [ValidateSet("v2", "v3")]
    [string]$AuthorEntry = "v2",

    [Parameter(Mandatory = $true)]
    [string]$CandidateDir,

    # 可恢复批次使用新的物理种子目录；默认仍按 project_seed_id 定位。
    [string]$SeedDirectory = "",

    [Parameter(Mandatory = $true)]
    [string]$Commissions,

    # 可选：只运行指定的一条委任；源清单保持不变。
    [string]$CommissionId = "",

    [string[]]$ReferenceFiles = @(),

    # 当前单元已有的真实现场前文，由编排者提供并在调用前快照。
    [string]$RequestContextFile = "",

    [string]$Model = "",

    [string]$Effort = "",

    [ValidateRange(1, 120)]
    [int]$TimeoutMinutes = 30,

    [ValidateRange(0, 8)]
    [int]$MaxRepairRounds = 1,

    [ValidateRange(0.01, 0.90)]
    [double]$AuditWindow = 0.30,

    # 仅供确定性测试替换外部进程；正式运行使用默认绝对路径。
    [string]$AgyExe = "C:\Users\AIDEA\AppData\Local\agy\bin\agy.exe",

    [string]$PythonExe = "D:\APP\conda\envs\llm\python.exe",

    [string]$ContextPythonExe = "D:\APP\conda\envs\llm\python.exe",

    [string]$ContextAdapter = "",

    [string]$AuditScript = "",

    # 仅在显式开启时使用：把完整专有模式 system/user 渲染结果放入作者输入视图。
    [switch]$SpecializedInputProjection,

    # 新批次可直接捕获真实写作入口消息，旧批次缺省仍使用原镜像。
    [switch]$CaptureSpecializedMessages,

    # 只准备并快照输入包，不启动 AGY、不执行审计、不生成正文。
    [switch]$PrepareOnly,

    # 训练标注配方只作为显式离线实验元数据记录；默认保持历史行为。
    [ValidateSet("legacy", "final_only_v1")]
    [string]$LabelRecipe = "legacy",

    [ValidateSet("frozen_window_v1", "context_soft_v1")]
    [string]$LengthPolicy = "frozen_window_v1"
)

$ErrorActionPreference = "Stop"

$SparkPenSftRoot = (Resolve-Path -LiteralPath $PSScriptRoot).Path
$SparkPenRoot = (Resolve-Path -LiteralPath (Join-Path $SparkPenSftRoot "..")).Path
$SparkArcRoot = (Resolve-Path -LiteralPath (Join-Path $SparkPenRoot "..")).Path
. (Join-Path $SparkPenSftRoot "agent-models.ps1")
$SparkPenResolvedLiteraryModel = Resolve-SparkPenLiteraryModel -Model $Model -Effort $Effort -ConfigPath (Join-Path $SparkPenRoot "agent-models.json")
$Model = $SparkPenResolvedLiteraryModel.Model
$Effort = $SparkPenResolvedLiteraryModel.Effort
$SparkPenModelConfigSource = $SparkPenResolvedLiteraryModel.ConfigPath
$SparkPenAgyExe = $AgyExe
$SparkPenPython = $PythonExe
$SparkPenContextPython = $ContextPythonExe
$SparkPenAudit = if ($AuditScript) { (Resolve-Path -LiteralPath $AuditScript).Path } else { Join-Path $SparkPenSftRoot "raw_candidate_audit.py" }
$SparkPenContextAdapter = if ($ContextAdapter) { (Resolve-Path -LiteralPath $ContextAdapter).Path } else { Join-Path $SparkPenSftRoot "sparkarc_scriptwriter_context.py" }
$SparkPenPromptPath = (Resolve-Path -LiteralPath $PromptFile).Path
$SparkPenAuthorPromptName = "literary-author-$AuthorEntry.md"
$SparkPenAuthorPromptPath = Join-Path $SparkPenSftRoot $SparkPenAuthorPromptName
$SparkPenCandidatePath = [IO.Path]::GetFullPath((Join-Path $SparkPenSftRoot $CandidateDir))
$SparkPenCommissionsPath = (Resolve-Path -LiteralPath $Commissions).Path
$SparkPenCommissionFilterId = [string]$CommissionId
$SparkPenWorkspaceRoot = [IO.Path]::GetFullPath((Join-Path $SparkPenSftRoot "workspace"))
$SparkPenCandidateOutputRoot = [IO.Path]::GetFullPath((Join-Path $SparkPenWorkspaceRoot "candidates"))
$SparkPenLogRoot = Join-Path $SparkPenRoot ".tmp\antigravity"
# 毫秒时间戳在多进程批量生产时可能碰撞；进程号和短 GUID 只用于运行产物命名，
# 不改变样本 ID、委任身份或模型输入。
$SparkPenRunId = "{0}-{1}-{2}" -f (Get-Date -Format "yyyyMMdd-HHmmssfff"), $PID, ([guid]::NewGuid().ToString("N").Substring(0, 8))
$SparkPenArtifactRoot = Join-Path $SparkPenLogRoot $SparkPenRunId
$SparkPenSnapshotRoot = Join-Path $SparkPenArtifactRoot "references"
$SparkPenInputViewRoot = Join-Path $SparkPenArtifactRoot "input-view"
$SparkPenRuntimePromptPath = Join-Path $SparkPenSnapshotRoot "runtime-prompt.md"
$SparkPenRunManifest = Join-Path $SparkPenArtifactRoot "run-manifest.json"
$SparkPenScriptwriterInputSource = Join-Path $SparkPenArtifactRoot "scriptwriter_inputs.jsonl"
$SparkPenRequestContextSnapshot = $null
$SparkPenAllowedSpeakerArgs = @()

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
$SparkPenCanonicalCharactersSource = Join-Path $SparkPenArtifactRoot "characters.canonical.json"
$SparkPenCanonicalRelationsSource = Join-Path $SparkPenArtifactRoot "character_relations.canonical.json"
$SparkPenScriptwriterInputViewPath = Join-Path $SparkPenInputViewRoot "workspace\manifests\scriptwriter_inputs.jsonl"
$SparkPenSpecializedProjectionRoot = Join-Path $SparkPenArtifactRoot "specialized-input"
$SparkPenSpecializedProjectionManifest = Join-Path $SparkPenSpecializedProjectionRoot "projection-manifest.json"
$SparkPenOutcome = "not_started"
$SparkPenError = $null
$SparkPenActualCwd = $null
$SparkPenTurnSummaries = [Collections.Generic.List[object]]::new()
$SparkPenAuditReports = [Collections.Generic.List[string]]::new()
$SparkPenRepairSummaries = [Collections.Generic.List[object]]::new()
$SparkPenSpecializedProjection = $null
$SparkPenEffectiveCommissionsPath = $SparkPenCommissionsPath

if ($PrepareOnly -and -not $SpecializedInputProjection) {
    throw "-PrepareOnly 必须与 -SpecializedInputProjection 一起使用"
}
if ($LabelRecipe -eq "final_only_v1" -and -not $SpecializedInputProjection) {
    throw "-LabelRecipe final_only_v1 只允许用于无工具专有输入投影"
}
if ($CaptureSpecializedMessages -and -not $SpecializedInputProjection) {
    throw "-CaptureSpecializedMessages 必须与 -SpecializedInputProjection 一起使用"
}
if ($LengthPolicy -eq "context_soft_v1" -and ($LabelRecipe -ne "final_only_v1" -or -not $CaptureSpecializedMessages)) {
    throw "context_soft_v1 必须配合 final_only_v1、真实入口捕获和专有输入投影"
}

if ($SparkPenCommissionFilterId.Length -gt 0) {
    $SparkPenCommissionFilterId = $SparkPenCommissionFilterId.Trim()
    if (-not $SparkPenCommissionFilterId -or $SparkPenCommissionFilterId -match "[\x00-\x1F\\/]") {
        throw "CommissionId 非法：$CommissionId"
    }
}

if (-not $PrepareOnly -and -not (Test-Path -LiteralPath $SparkPenAgyExe -PathType Leaf)) {
    throw "找不到 Antigravity CLI：$SparkPenAgyExe"
}
if (-not $PrepareOnly -and -not (Test-Path -LiteralPath $SparkPenPython -PathType Leaf)) {
    throw "找不到指定 Python：$SparkPenPython"
}
if (-not (Test-Path -LiteralPath $SparkPenContextPython -PathType Leaf)) {
    throw "找不到上下文适配器 Python：$SparkPenContextPython"
}
if (-not (Test-Path -LiteralPath $SparkPenContextAdapter -PathType Leaf)) {
    throw "找不到 SparkArc 上下文适配器：$SparkPenContextAdapter"
}
if (-not (Test-Path -LiteralPath $SparkPenAuthorPromptPath -PathType Leaf)) {
    throw "找不到作者入口提示：$SparkPenAuthorPromptPath"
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
$SparkPenAllCommissionRows = @(
    Get-Content -Encoding UTF8 -LiteralPath $SparkPenCommissionsPath |
        Where-Object { $_.Trim() } |
        ForEach-Object { $_ | ConvertFrom-Json }
)
if (-not $SparkPenAllCommissionRows -or $SparkPenAllCommissionRows.Count -eq 0) {
    throw "委任清单为空"
}
$SparkPenCommissionRows = $SparkPenAllCommissionRows
if ($SparkPenCommissionFilterId) {
    $SparkPenMatches = @(
        $SparkPenAllCommissionRows |
            Where-Object { ([string]$_.id) -ieq $SparkPenCommissionFilterId }
    )
    if ($SparkPenMatches.Count -eq 0) {
        throw "找不到指定 commission_id：$SparkPenCommissionFilterId"
    }
    if ($SparkPenMatches.Count -ne 1) {
        throw "指定 commission_id 不唯一：$SparkPenCommissionFilterId"
    }
    $SparkPenCommissionRows = @($SparkPenMatches[0])
    $SparkPenEffectiveCommissionsPath = Join-Path $SparkPenArtifactRoot "commission.filtered.jsonl"
    $SparkPenEffectiveLines = @(
        $SparkPenCommissionRows | ForEach-Object {
            $_ | ConvertTo-Json -Compress -Depth 30
        }
    )
    [IO.File]::WriteAllText(
        $SparkPenEffectiveCommissionsPath,
        (($SparkPenEffectiveLines -join [Environment]::NewLine) + [Environment]::NewLine),
        [Text.UTF8Encoding]::new($false)
    )
    (Get-Item -LiteralPath $SparkPenEffectiveCommissionsPath).IsReadOnly = $true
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
if ($SpecializedInputProjection -and $SparkPenCommissionRows.Count -ne 1) {
    throw "专有模式输入投影必须严格对应一条 commission；请使用 -CommissionId"
}
$SparkPenProjectSeedId = $SparkPenProjectIds[0]
if ($SparkPenProjectSeedId -match "[\\/\x00-\x1F]") {
    throw "委任存在非法 project_seed_id：$SparkPenProjectSeedId"
}
$SparkPenSeedsRoot = [IO.Path]::GetFullPath((Join-Path $SparkPenSftRoot "workspace\seeds"))
$SparkPenSeedSourceRoot = if ($SeedDirectory) {
    [IO.Path]::GetFullPath($SeedDirectory)
} else {
    Join-Path $SparkPenSeedsRoot $SparkPenProjectSeedId
}
if (-not $SparkPenSeedSourceRoot.StartsWith($SparkPenSeedsRoot + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) {
    throw "SeedDirectory 必须位于 workspace/seeds 内：$SparkPenSeedSourceRoot"
}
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
if ($LengthPolicy -eq "context_soft_v1") { $SparkPenAuditMinChars = 800 }
if ($RequestContextFile -and $SparkPenCommissionRows.Count -ne 1) {
    throw "RequestContextFile 只能绑定一条委任；请显式选择 CommissionId"
}
$SparkPenOriginalPath = $env:PATH
$SparkPenPathParts = $SparkPenOriginalPath -split ";" | Where-Object {
    $_ -and $_ -notmatch "(?i)(^|[\\/])git([\\/]|$)"
}

function Get-SparkPenRelativePath {
    param(
        [Parameter(Mandatory = $true)][string]$Root,
        [Parameter(Mandatory = $true)][string]$Path
    )
    $resolvedRoot = [IO.Path]::GetFullPath($Root).TrimEnd([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar)
    $resolvedPath = [IO.Path]::GetFullPath($Path)
    $prefix = $resolvedRoot + [IO.Path]::DirectorySeparatorChar
    if (-not $resolvedPath.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase)) {
        throw "路径不在根目录内：root=$resolvedRoot path=$resolvedPath"
    }
    return $resolvedPath.Substring($prefix.Length).Replace([IO.Path]::DirectorySeparatorChar, "/")
}

function Get-SparkPenRelativeFileName {
    param([Parameter(Mandatory = $true)][string]$Path)
    return Get-SparkPenRelativePath -Root $SparkPenCandidatePath -Path $Path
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

function Get-SparkPenFileSnapshot {
    param(
        [Parameter(Mandatory = $true)][string]$Root,
        [string]$ExcludeRoot = "",
        [string[]]$ExcludeRoots = @()
    )
    $snapshot = @{}
    if (-not (Test-Path -LiteralPath $Root -PathType Container)) {
        return $snapshot
    }
    $resolvedRoot = (Resolve-Path -LiteralPath $Root).Path.TrimEnd([IO.Path]::DirectorySeparatorChar)
    $resolvedExcludeRoots = @($ExcludeRoot) + @($ExcludeRoots) |
        Where-Object { $_ } |
        ForEach-Object { [IO.Path]::GetFullPath($_).TrimEnd([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar) } |
        Sort-Object -Unique
    Get-ChildItem -LiteralPath $resolvedRoot -File -Recurse | ForEach-Object {
        $fullPath = [IO.Path]::GetFullPath($_.FullName)
        $isExcluded = $false
        foreach ($resolvedExclude in $resolvedExcludeRoots) {
            $excludePrefix = $resolvedExclude + [IO.Path]::DirectorySeparatorChar
            if ($fullPath.Equals($resolvedExclude, [StringComparison]::OrdinalIgnoreCase) -or
                $fullPath.StartsWith($excludePrefix, [StringComparison]::OrdinalIgnoreCase)) {
                $isExcluded = $true
                break
            }
        }
        if (-not $isExcluded) {
            $relative = Get-SparkPenRelativePath -Root $resolvedRoot -Path $fullPath
            $hash = Get-SparkPenFileSha256 -LiteralPath $fullPath
            $snapshot[$relative] = "{0}:{1}" -f $_.Length, $hash
        }
    }
    return $snapshot
}

function Assert-SparkPenSnapshotUnchanged {
    param(
        [Parameter(Mandatory = $true)][hashtable]$Baseline,
        [Parameter(Mandatory = $true)][string]$Root,
        [string]$ExcludeRoot = "",
        [string[]]$ExcludeRoots = @(),
        [Parameter(Mandatory = $true)][string]$Label
    )
    $current = Get-SparkPenFileSnapshot `
        -Root $Root `
        -ExcludeRoot $ExcludeRoot `
        -ExcludeRoots $ExcludeRoots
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

function Get-SparkPenFileFacts {
    param(
        [Parameter(Mandatory = $true)][string]$Root,
        [string]$ExcludeRoot = ""
    )
    $facts = @{}
    if (-not (Test-Path -LiteralPath $Root -PathType Container)) {
        return $facts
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
        $relative = Get-SparkPenRelativePath -Root $resolvedRoot -Path $fullPath
        $facts[$relative] = [ordered]@{
            bytes = [int64]$_.Length
            sha256 = Get-SparkPenFileSha256 -LiteralPath $fullPath
        }
    }
    return $facts
}

function Compare-SparkPenFileFacts {
    param(
        [Parameter(Mandatory = $true)][hashtable]$Before,
        [Parameter(Mandatory = $true)][hashtable]$After
    )
    $paths = @($Before.Keys + $After.Keys | Sort-Object -Unique)
    $files = [Collections.Generic.List[object]]::new()
    $changed = $false
    foreach ($relative in $paths) {
        $beforeFact = if ($Before.ContainsKey($relative)) { $Before[$relative] } else { $null }
        $afterFact = if ($After.ContainsKey($relative)) { $After[$relative] } else { $null }
        $same = $null -ne $beforeFact -and $null -ne $afterFact -and
            [int64]$beforeFact.bytes -eq [int64]$afterFact.bytes -and
            [string]$beforeFact.sha256 -eq [string]$afterFact.sha256
        $status = if ($same) { "unchanged" } elseif ($null -eq $beforeFact) { "added" } elseif ($null -eq $afterFact) { "deleted" } else { "modified" }
        if ($status -ne "unchanged") {
            $changed = $true
        }
        $files.Add([ordered]@{
            relative_path = [string]$relative
            status = $status
            before = $beforeFact
            after = $afterFact
        })
    }
    return [ordered]@{
        status = if ($changed) { "changed" } else { "unchanged" }
        files = @($files)
    }
}

function New-SparkPenScriptwriterInputProjection {
    $adapterArgs = @(
        $SparkPenContextAdapter,
        "--seed-dir", $SparkPenSeedSourceRoot,
        "--commissions", $SparkPenEffectiveCommissionsPath,
        "--output", $SparkPenScriptwriterInputSource,
        "--sparkarc-root", $SparkArcRoot,
        "--temp-root", (Join-Path $SparkPenArtifactRoot "context-temp"),
        "--canonical-characters-output", $SparkPenCanonicalCharactersSource,
        "--canonical-relations-output", $SparkPenCanonicalRelationsSource
    )
    if ($CaptureSpecializedMessages) { $adapterArgs += "--capture-specialized" }
    if ($SparkPenRequestContextSnapshot) { $adapterArgs += @("--request-context-file", $SparkPenRequestContextSnapshot) }
    $previousErrorAction = $ErrorActionPreference
    try {
        # 适配器依赖可能输出非错误的库告警；保留原文但不能把 stderr 告警当成失败。
        $ErrorActionPreference = "Continue"
        $adapterLines = @(& $SparkPenContextPython @adapterArgs 2>&1)
        $adapterExitCode = $LASTEXITCODE
    }
    finally {
        $ErrorActionPreference = $previousErrorAction
    }
    if ($adapterExitCode -ne 0 -or -not (Test-Path -LiteralPath $SparkPenScriptwriterInputSource -PathType Leaf)) {
        throw "真实 Scriptwriter 上下文适配器失败：exit_code=$adapterExitCode`n$($adapterLines -join "`n")"
    }
    foreach ($requiredPath in @($SparkPenCanonicalCharactersSource, $SparkPenCanonicalRelationsSource)) {
        if (-not (Test-Path -LiteralPath $requiredPath -PathType Leaf)) {
            throw "上下文适配器未生成输入投影：$requiredPath"
        }
    }

    $rows = @(
        Get-Content -Encoding UTF8 -LiteralPath $SparkPenScriptwriterInputSource |
            Where-Object { $_.Trim() } |
            ForEach-Object { $_ | ConvertFrom-Json }
    )
    if ($rows.Count -ne $SparkPenCommissionRows.Count) {
        throw "冻结 Scriptwriter 输入数量不符：$($rows.Count) != $($SparkPenCommissionRows.Count)"
    }
    $expectedIds = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    foreach ($commission in $SparkPenCommissionRows) {
        [void]$expectedIds.Add([string]$commission.id)
    }
    $actualIds = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    foreach ($row in $rows) {
        $commissionId = [string]$row.commission_id
        if (-not $commissionId -or -not $actualIds.Add($commissionId)) {
            throw "冻结 Scriptwriter 输入存在空或重复 commission_id：$commissionId"
        }
        if ($row.schema_version -ne "sparkarc-scriptwriter-input-v1") {
            throw "冻结 Scriptwriter 输入 schema 不符：$commissionId"
        }
        if (-not $expectedIds.Contains($commissionId)) {
            throw "冻结 Scriptwriter 输入出现委任之外的 ID：$commissionId"
        }
    }
    if ($actualIds.Count -ne $expectedIds.Count) {
        throw "冻结 Scriptwriter 输入未覆盖全部委任"
    }
}

function Initialize-SparkPenInputView {
    New-Item -ItemType Directory -Force -Path $SparkPenInputViewRoot | Out-Null

    # 作者提示通过 -p 直接传入；这里保留同一份只读副本，供需要核对协议的回合读取。
    Copy-SparkPenReadOnlyFile -Source $SparkPenPromptPath -Destination (Join-Path $SparkPenInputViewRoot "prompt.md")
    $authorReferenceFiles = if ($SpecializedInputProjection) {
        @($SparkPenAuthorPromptName)
    } else {
        @($SparkPenAuthorPromptName, "agents.md", "production-guide.md")
    }
    foreach ($fileName in $authorReferenceFiles) {
        Copy-SparkPenReadOnlyFile `
            -Source (Join-Path $SparkPenSftRoot $fileName) `
            -Destination (Join-Path $SparkPenInputViewRoot $fileName)
    }
    $arcFormatSource = Join-Path $SparkArcRoot "server\ARC_AI_Format.arc"
    if (-not $SpecializedInputProjection -and (Test-Path -LiteralPath $arcFormatSource -PathType Leaf)) {
        Copy-SparkPenReadOnlyFile `
            -Source $arcFormatSource `
            -Destination (Join-Path $SparkPenInputViewRoot "ARC_AI_Format.arc")
    }

    $stagedSeedRoot = Join-Path (Join-Path $SparkPenInputViewRoot "workspace\seeds") $SparkPenProjectSeedId
    foreach ($fileName in @("世界观.txt", "大纲.txt", "梗概.txt", "节拍表.txt")) {
        Copy-SparkPenReadOnlyFile `
            -Source (Join-Path $SparkPenSeedSourceRoot $fileName) `
            -Destination (Join-Path $stagedSeedRoot $fileName)
    }
    Copy-SparkPenReadOnlyFile `
        -Source $SparkPenCanonicalCharactersSource `
        -Destination (Join-Path $stagedSeedRoot "chr\characters.json")
    $relationsSource = Join-Path $SparkPenSeedSourceRoot "character_relations.json"
    if (Test-Path -LiteralPath $relationsSource -PathType Leaf) {
        Copy-SparkPenReadOnlyFile `
            -Source $SparkPenCanonicalRelationsSource `
            -Destination (Join-Path $stagedSeedRoot "character_relations.json")
    }
    Write-SparkPenReadOnlyJsonProjection `
        -Source (Join-Path $SparkPenSeedSourceRoot ".sparkarc\settings.json") `
        -Destination (Join-Path $stagedSeedRoot ".sparkarc\settings.json") `
        -Properties @("story_tags")
    # 不投影 seed_context：它是历史装配缓存，包含重复大纲/前情，不能成为作者输入。

    $stagedCommissionRoot = Join-Path $SparkPenInputViewRoot "workspace\manifests"
    $stagedCommissionPath = Join-Path $stagedCommissionRoot ([IO.Path]::GetFileName($SparkPenEffectiveCommissionsPath))
    if (-not $SpecializedInputProjection) {
        Copy-SparkPenReadOnlyFile -Source $SparkPenEffectiveCommissionsPath -Destination $stagedCommissionPath
    }
    Copy-SparkPenReadOnlyFile -Source $SparkPenScriptwriterInputSource -Destination $SparkPenScriptwriterInputViewPath
}

function New-SparkPenSpecializedInputProjection {
    if (-not $SpecializedInputProjection) {
        return
    }
    $commission = $SparkPenCommissionRows[0]
    $suffix = if ($commission.mode -eq "novel") { ".md" } else { ".arc" }
    $expectedFileName = "$([string]$commission.id)$suffix"
    $candidateRelativePath = (Join-Path $CandidateDir $expectedFileName).Replace("\\", "/")
    $projectionArgs = @(
        (Join-Path $SparkPenSftRoot "specialized_input_projection.py"),
        "--scriptwriter-inputs", $SparkPenScriptwriterInputSource,
        "--commissions", $SparkPenEffectiveCommissionsPath,
        "--commission-id", [string]$commission.id,
        "--output-dir", $SparkPenSpecializedProjectionRoot,
        "--candidate-relative-path", $candidateRelativePath,
        "--candidate-absolute-path", (Join-Path $SparkPenCandidatePath $expectedFileName)
    )
    $previousErrorAction = $ErrorActionPreference
    try {
        # Windows PowerShell 5.1 会把退出码为 0 的原生 stderr 警告包装成
        # NativeCommandError；先完整捕获，再只按退出码和产物判定。
        $ErrorActionPreference = "Continue"
        $projectionLines = @(& $SparkPenContextPython @projectionArgs 2>&1)
        $projectionExitCode = $LASTEXITCODE
    }
    finally {
        $ErrorActionPreference = $previousErrorAction
    }
    if ($projectionExitCode -ne 0 -or -not (Test-Path -LiteralPath $SparkPenSpecializedProjectionManifest -PathType Leaf)) {
        throw "专有模式输入投影失败：exit_code=$projectionExitCode`n$($projectionLines -join "`n")"
    }
    $script:SparkPenSpecializedProjection = Get-Content -Raw -Encoding UTF8 -LiteralPath $SparkPenSpecializedProjectionManifest | ConvertFrom-Json
    if ([string]$SparkPenSpecializedProjection.commission_id -ne [string]$commission.id) {
        throw "专有模式输入投影委任 ID 不一致：$($SparkPenSpecializedProjection.commission_id) != $($commission.id)"
    }
    if ([int]$SparkPenSpecializedProjection.target_chars -ne [int]$commission.target_chars) {
        throw "专有模式输入投影目标不一致：$($SparkPenSpecializedProjection.target_chars) != $($commission.target_chars)"
    }
    if ($SparkPenSpecializedProjection.oracle_exposed -ne $false -or $SparkPenSpecializedProjection.review_material_exposed -ne $false) {
        throw "专有模式输入投影暴露了禁止材料"
    }

    $stagedProjectionRoot = Join-Path $SparkPenInputViewRoot "specialized"
    foreach ($fileName in @("author_input.json", "commission.json", "messages.json", "system.md", "user.md", "projection-manifest.json")) {
        Copy-SparkPenReadOnlyFile `
            -Source (Join-Path $SparkPenSpecializedProjectionRoot $fileName) `
            -Destination (Join-Path $stagedProjectionRoot $fileName)
    }
    if ($SparkPenSpecializedProjection.arc_reference_required -eq $true) {
        $arcFormatSource = Join-Path $SparkArcRoot "server\ARC_AI_Format.arc"
        if (-not (Test-Path -LiteralPath $arcFormatSource -PathType Leaf)) {
            throw "renderer 未包含 ARC reference 且真实 ARC 格式文件不存在：$arcFormatSource"
        }
        Copy-SparkPenReadOnlyFile `
            -Source $arcFormatSource `
            -Destination (Join-Path $SparkPenInputViewRoot "ARC_AI_Format.arc")
    }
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
                sha256 = Get-SparkPenFileSha256 -LiteralPath $_.FullName
            }
        })
    }
    $manifest = [ordered]@{
        schema_version = "sparkpen-agy-run-v2"
        author_entry = $AuthorEntry
        author_prompt = $SparkPenAuthorPromptPath
        run_id = $SparkPenRunId
        # AGY 实际在输入投影根运行；脚本所在目录另行记录，避免把两者混淆。
        working_directory = $SparkPenInputViewRoot
        script_directory = $SparkPenSftRoot
        actual_cwd = $SparkPenActualCwd
        candidate_directory = $SparkPenCandidatePath
        commissions = $SparkPenCommissionsPath
        effective_commissions = $SparkPenEffectiveCommissionsPath
        commission_filter_id = if ($SparkPenCommissionFilterId) { $SparkPenCommissionFilterId } else { $null }
        scriptwriter_inputs_source = $SparkPenScriptwriterInputSource
        scriptwriter_inputs_view = $SparkPenScriptwriterInputViewPath
        canonical_characters_source = $SparkPenCanonicalCharactersSource
        canonical_relations_source = $SparkPenCanonicalRelationsSource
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
        effort = $Effort
        model_config_source = $SparkPenModelConfigSource
        timeout_minutes = $TimeoutMinutes
        audit_window = $AuditWindow
        audit_min_chars_from_commissions = $SparkPenAuditMinChars
        cli_executable = $SparkPenAgyExe
        python_executable = $SparkPenPython
        context_python_executable = $SparkPenContextPython
        context_adapter = $SparkPenContextAdapter
        request_context_source = $RequestContextFile
        request_context_snapshot = $SparkPenRequestContextSnapshot
        audit_script = $SparkPenAudit
        label_recipe = $LabelRecipe
        label_recipe_external = $true
        length_policy = $LengthPolicy
        decision = $Decision
        error = $ErrorMessage
        turns = @($SparkPenTurnSummaries)
        audit_reports = @($SparkPenAuditReports)
        candidate_files = $candidateFiles
        repairs = @($SparkPenRepairSummaries)
    }
    if ($SpecializedInputProjection) {
        $manifest["input_projection_mode"] = "specialized"
        $manifest["specialized_input_projection"] = $true
        $manifest["prepare_only"] = [bool]$PrepareOnly
        $manifest["specialized_projection_manifest"] = $SparkPenSpecializedProjectionManifest
        $manifest["specialized_input_view"] = Join-Path $SparkPenInputViewRoot "specialized"
        $manifest["specialized_renderer"] = if ($SparkPenSpecializedProjection) {
            $SparkPenSpecializedProjection.renderer
        } else {
            $null
        }
        $manifest["label_recipe_scope"] = "offline_training_labels_only"
        $manifest["label_recipe_requires_no_tools"] = $true
    }
    $manifest | ConvertTo-Json -Depth 20 | Set-Content -LiteralPath $SparkPenRunManifest -Encoding UTF8
}

# 保留真实传入提示、委任和显式引用的不可变快照；装配后的 messages 不替代这些快照。
$SparkPenReferenceSources = @($SparkPenPromptPath, $SparkPenAuthorPromptPath, $SparkPenCommissionsPath) + @($ReferenceFiles)
if ($RequestContextFile) { $SparkPenReferenceSources += (Resolve-Path -LiteralPath $RequestContextFile).Path }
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
    $hash = Get-SparkPenFileSha256 -LiteralPath $resolved
    $leaf = [IO.Path]::GetFileName($resolved)
    $snapshotName = "ref_{0:D2}_{1}" -f $SparkPenReferenceIndex, $leaf
    $snapshotPath = Join-Path $SparkPenSnapshotRoot $snapshotName
    Copy-Item -LiteralPath $resolved -Destination $snapshotPath -Force
    $SparkPenReferenceRows.Add([ordered]@{
        source = $resolved
        snapshot = $snapshotPath
        bytes = (Get-Item -LiteralPath $resolved).Length
        sha256 = $hash
    })
    $SparkPenReferenceIndex++
}
$SparkPenReferenceRows | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath (Join-Path $SparkPenSnapshotRoot "manifest.json") -Encoding UTF8
if ($RequestContextFile) {
    $contextSource = (Resolve-Path -LiteralPath $RequestContextFile).Path
    $SparkPenRequestContextSnapshot = ($SparkPenReferenceRows | Where-Object { $_.source -eq $contextSource } | Select-Object -First 1).snapshot
    if (-not $SparkPenRequestContextSnapshot) { throw "现场前文未进入引用快照" }
}
New-SparkPenScriptwriterInputProjection
Initialize-SparkPenInputView
New-SparkPenSpecializedInputProjection
if ($SpecializedInputProjection) {
    $SparkPenAuthorInputPath = Join-Path $SparkPenSpecializedProjectionRoot "author_input.json"
    $SparkPenAuthorInput = Get-Content -Raw -Encoding UTF8 -LiteralPath $SparkPenAuthorInputPath | ConvertFrom-Json
    foreach ($property in $SparkPenAuthorInput.chr_map.PSObject.Properties) {
        $name = [string]$property.Value
        if ($name -and $name -notin @("旁白", "?")) {
            $SparkPenAllowedSpeakerArgs += @("--allowed-speaker", $name)
        }
    }
}
$SparkPenInputViewBaseline = Get-SparkPenFileSnapshot -Root $SparkPenInputViewRoot
# candidates 是多个 runner 的并发管理输出区；每个 run 仍单独校验自己的候选白名单。
# 共享快照继续覆盖 workspace 其余区域，避免把正常的并发候选落盘误判成越界写入。
$SparkPenWorkspaceSnapshotExcludeRoots = @($SparkPenCandidatePath)
if ($SparkPenCandidatePath.StartsWith($SparkPenCandidateOutputRoot + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) {
    $SparkPenWorkspaceSnapshotExcludeRoots += $SparkPenCandidateOutputRoot
}
$SparkPenWorkspaceBaseline = Get-SparkPenFileSnapshot `
    -Root $SparkPenWorkspaceRoot `
    -ExcludeRoots $SparkPenWorkspaceSnapshotExcludeRoots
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
        "--effort", $Effort,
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
    $SparkPenInitModel = $null
    $SparkPenInitAgent = $null
    $SparkPenInitPermissionMode = $null
    $SparkPenInitCwd = $null
    foreach ($SparkPenLine in $SparkPenLines) {
        try {
            $SparkPenEvent = $SparkPenLine | ConvertFrom-Json
            if ($SparkPenEvent.event -eq "init") {
                $SparkPenDetectedConversation = $SparkPenEvent.conversation_id
                $SparkPenInitModel = [string]$SparkPenEvent.init.model
                $SparkPenInitAgent = [string]$SparkPenEvent.init.agent
                $SparkPenInitPermissionMode = [string]$SparkPenEvent.init.permission_mode
                if ($null -ne $SparkPenEvent.init.cwd) {
                    $SparkPenInitCwd = [string]$SparkPenEvent.init.cwd
                }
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
        agent = $SparkPenInitAgent
        permission_mode = $SparkPenInitPermissionMode
        actual_cwd = $SparkPenInitCwd
        log_path = $LogPath
    }
}

try {
    # 额外移除 Git 的 PATH 入口；Antigravity 权限配置也显式拒绝 Git。
    $env:PATH = $SparkPenPathParts -join ";"
    $SparkPenInitialPrompt = Get-Content -Raw -Encoding UTF8 -LiteralPath $SparkPenPromptPath
    if ($SpecializedInputProjection) {
        $SparkPenRuntimeBoundary = @"

本轮运行时隔离边界（优先级高于文件中的路径示例）：
- 可读取的输入根只有：$SparkPenInputViewRoot
- 唯一可写的候选绝对目录只有：$SparkPenCandidatePath
- 本轮委任只有 $($SparkPenCommissionRows.Count) 条；允许创建的候选文件只有：$($SparkPenExpectedNames -join ', ')
- 必须使用委任 ID 对应的精确文件名；禁止创建 raw_completion.txt、story_unit.md、README 或任何报告/副本文件
- 完整的真实专有模式 system/user 位于 specialized/system.md 与 specialized/user.md；由本轮投影清单指定的真实写作入口捕获或兼容渲染器产生，是本轮作者消息的完整权威来源，必须优先遵守其中的输出协议。
- 读取 specialized/commission.json 仅确认单条委任身份和目标；候选输出路径以本运行时边界给出的唯一可写根与精确文件名为准。不要把 author_input.json 当作需要重复读取的作者消息：它只用于输入审计；不要自行裁剪或重建世界观、角色、大纲、叙事记忆或当前 context。
- specialized/system.md 已包含真实的 conception 交付协议；其中没有 SparkPen 历史训练数据附加的非空 think 要求。非空 <think> 仅属于历史训练监督门禁，不属于 SparkArc 正文格式；内部推理保持在模型内部。不要另造文学规则、剧情、评审标准或 teacher model 逻辑，也不要把自检、批次、版本或返修过程写入候选正文。
- 当前 label_recipe=$LabelRecipe；当它为 final_only_v1 时，候选文件只能写一个 <conception>...</conception> 与其后的真实正文，严禁写入 <think>、<|im_start|>、<|im_end|> 或其他消息控制标记；本轮没有工具轨迹。
- 专有输入投影不主动提供 agents.md、production-guide.md、Oracle、评审、旧稿、装配结果或报告；只有在 projection-manifest.json 标记 renderer 未包含 ARC reference 时才读取 ARC_AI_Format.arc。
- 角色 JSON 的对象键是 SparkArc 内部绑定 ID；这只是存储层格式，不是 ARC 说话人写法。ARC 正文必须使用 specialized/system.md“可用说话人标记”列出的 `[角色正式名]`、`[旁白]` 或 `[?]`，不得输出 `[数字ID]`。不要读取或修改任何其他路径。
- 当前边界是工作区内的输入投影与快照校验，用于防止误读，不是 OS 级安全隔离证明。
"@
    } else {
        $SparkPenRuntimeBoundary = @"

本轮运行时隔离边界（优先级高于文件中的路径示例）：
- 可读取的输入根只有：$SparkPenInputViewRoot
- 唯一可写的候选绝对目录只有：$SparkPenCandidatePath
- 本轮委任只有 $($SparkPenCommissionRows.Count) 条；允许创建的候选文件只有：$($SparkPenExpectedNames -join ', ')
- 必须使用委任 ID 对应的精确文件名；禁止创建 raw_completion.txt、story_unit.md、README 或任何报告/副本文件
- 最终候选文件必须按真实格式包含一个中文叙事规划 <think>...</think> 和一个唯一的 <conception>...</conception>；不要把自检报告写入候选正文
- 请先读取可读输入根中的 workspace/manifests/scriptwriter_inputs.jsonl；它是本轮真实 Scriptwriter 上下文的冻结权威输入，不要从种子文件自行拼接重复的 full_outline、narrative_memory、context 或 chr_map。
- 项目事实可从 workspace/seeds/$SparkPenProjectSeedId/、workspace/manifests/$([IO.Path]::GetFileName($SparkPenEffectiveCommissionsPath))、$SparkPenAuthorPromptName、agents.md、production-guide.md 和（剧本需要时）ARC_AI_Format.arc 核对。
- 角色 JSON 的对象键是 SparkArc 内部绑定 ID；这只是存储层格式，不是 ARC 说话人写法。ARC 正文必须使用真实 Scriptwriter prompt 中列出的 `[角色正式名]`、`[旁白]` 或 `[?]`，不得输出 `[数字ID]`。不要读取或修改任何其他路径；不要读取 Oracle、评审、旧稿、装配结果或报告。
- 当前边界是工作区内的输入投影与快照校验，用于防止误读，不是 OS 级安全隔离证明。
"@
    }
    $SparkPenRuntimePrompt = $SparkPenInitialPrompt + $SparkPenRuntimeBoundary
    $SparkPenRuntimePrompt | Set-Content -LiteralPath $SparkPenRuntimePromptPath -Encoding UTF8

    if ($PrepareOnly) {
        $SparkPenActualCwd = $SparkPenInputViewRoot
        $SparkPenOutcome = "prepared_only"
        Save-SparkPenRunManifest
        return
    }

    Push-Location -LiteralPath $SparkPenInputViewRoot
    try {
        $SparkPenTurn = Invoke-SparkPenAgyTurn `
            -Prompt $SparkPenRuntimePrompt `
            -LogPath (Join-Path $SparkPenLogRoot ("{0}-generation.ndjson" -f $SparkPenRunId))
        $SparkPenConversationId = $SparkPenTurn.conversation_id
        if ($SparkPenTurn.actual_cwd) {
            $SparkPenActualCwd = [string]$SparkPenTurn.actual_cwd
        }
        $SparkPenTurnSummaries.Add($SparkPenTurn)
        Assert-SparkPenNoUnexpectedFiles
        Assert-SparkPenSnapshotUnchanged -Baseline $SparkPenInputViewBaseline -Root $SparkPenInputViewRoot -Label "隔离输入视图"
        Assert-SparkPenSnapshotUnchanged `
            -Baseline $SparkPenWorkspaceBaseline `
            -Root $SparkPenWorkspaceRoot `
            -ExcludeRoots $SparkPenWorkspaceSnapshotExcludeRoots `
            -Label "原工作区"
        Save-SparkPenCandidateSnapshot -Label "initial" | Out-Null
        Save-SparkPenRunManifest

        for ($SparkPenRound = 0; $SparkPenRound -le $MaxRepairRounds; $SparkPenRound++) {
            $SparkPenReport = Join-Path $SparkPenLogRoot ("{0}-audit-{1}.jsonl" -f $SparkPenRunId, $SparkPenRound)
            $SparkPenAuditLines = [Collections.Generic.List[string]]::new()
            $SparkPenAuditArgs = @(
                $SparkPenCandidatePath,
                "--commissions", $SparkPenEffectiveCommissionsPath,
                "--min-chars", $SparkPenAuditMinChars,
                "--window", $AuditWindow,
                "--label-recipe", $LabelRecipe,
                "--length-policy", $LengthPolicy,
                "-o", $SparkPenReport
            ) + $SparkPenAllowedSpeakerArgs
            & $SparkPenPython $SparkPenAudit @SparkPenAuditArgs 2>&1 | ForEach-Object {
                    $SparkPenAuditLine = [string]$_
                    $SparkPenAuditLines.Add($SparkPenAuditLine)
                    Write-Host $SparkPenAuditLine
                }
            $SparkPenAuditExit = $LASTEXITCODE
            $SparkPenAuditReports.Add($SparkPenReport)
            Assert-SparkPenSnapshotUnchanged -Baseline $SparkPenInputViewBaseline -Root $SparkPenInputViewRoot -Label "隔离输入视图"
            Assert-SparkPenSnapshotUnchanged `
                -Baseline $SparkPenWorkspaceBaseline `
                -Root $SparkPenWorkspaceRoot `
                -ExcludeRoots $SparkPenWorkspaceSnapshotExcludeRoots `
                -Label "原工作区"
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
            $SparkPenRepairRound = $SparkPenRound + 1
            $SparkPenRepairBefore = Get-SparkPenFileFacts -Root $SparkPenCandidatePath
            $SparkPenRepairInvocation = "completed"
            $SparkPenRepairError = $null
            try {
                $SparkPenTurn = Invoke-SparkPenAgyTurn `
                    -Prompt $SparkPenRepairPrompt `
                    -ConversationId $SparkPenConversationId `
                    -LogPath (Join-Path $SparkPenLogRoot ("{0}-repair-{1}.ndjson" -f $SparkPenRunId, $SparkPenRepairRound))
                $SparkPenConversationId = $SparkPenTurn.conversation_id
                if ($SparkPenTurn.actual_cwd) {
                    $SparkPenActualCwd = [string]$SparkPenTurn.actual_cwd
                }
                $SparkPenTurnSummaries.Add($SparkPenTurn)
                Assert-SparkPenNoUnexpectedFiles
                Assert-SparkPenSnapshotUnchanged -Baseline $SparkPenInputViewBaseline -Root $SparkPenInputViewRoot -Label "隔离输入视图"
                Assert-SparkPenSnapshotUnchanged `
                    -Baseline $SparkPenWorkspaceBaseline `
                    -Root $SparkPenWorkspaceRoot `
                    -ExcludeRoots $SparkPenWorkspaceSnapshotExcludeRoots `
                    -Label "原工作区"
            }
            catch {
                $SparkPenRepairInvocation = "failed"
                $SparkPenRepairError = $_.Exception.Message
                throw
            }
            finally {
                $SparkPenRepairAfter = Get-SparkPenFileFacts -Root $SparkPenCandidatePath
                $SparkPenRepairComparison = Compare-SparkPenFileFacts `
                    -Before $SparkPenRepairBefore `
                    -After $SparkPenRepairAfter
                $SparkPenRepairSummaries.Add([ordered]@{
                    round = $SparkPenRepairRound
                    invocation_status = $SparkPenRepairInvocation
                    error = $SparkPenRepairError
                    status = $SparkPenRepairComparison.status
                    files = $SparkPenRepairComparison.files
                })
                Save-SparkPenRunManifest
            }
            Save-SparkPenCandidateSnapshot -Label "repair-$SparkPenRepairRound" | Out-Null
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
