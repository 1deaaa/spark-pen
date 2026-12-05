# 读取 SparkPen 根目录 agent-models.json 的共享 PowerShell 辅助函数。

function Get-SparkPenAgentModelsPath {
    param([string]$PenRoot)
    if (-not $PenRoot) {
        $PenRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot "..")).Path
    }
    return (Join-Path $PenRoot "agent-models.json")
}

function Get-SparkPenAgentModelsConfig {
    param([string]$ConfigPath)
    if (-not $ConfigPath) {
        $ConfigPath = Get-SparkPenAgentModelsPath
    }
    if (-not (Test-Path -LiteralPath $ConfigPath -PathType Leaf)) {
        throw "找不到模型角色真相源配置文件：$ConfigPath"
    }
    $config = Get-Content -Raw -Encoding UTF8 -LiteralPath $ConfigPath | ConvertFrom-Json
    if ($null -eq $config -or $null -eq $config.roles -or $null -eq $config.roles.literary_agent) {
        throw "模型角色配置文件格式无效，缺少 roles.literary_agent：$ConfigPath"
    }
    return [PSCustomObject]@{
        ConfigPath = (Resolve-Path -LiteralPath $ConfigPath).Path
        Config = $config
    }
}

function Resolve-SparkPenLiteraryModel {
    param(
        [string]$Model = "",
        [string]$Effort = "",
        [string]$ConfigPath = ""
    )
    $loaded = Get-SparkPenAgentModelsConfig -ConfigPath $ConfigPath
    $cfg = $loaded.Config
    $literary = $cfg.roles.literary_agent

    $allowedSlugs = [Collections.Generic.List[string]]::new()
    foreach ($roleName in @("main_agent", "subagent", "literary_agent")) {
        $roleObj = $cfg.roles.$roleName
        if ($null -ne $roleObj -and -not [string]::IsNullOrWhiteSpace([string]$roleObj.cli_slug)) {
            $slug = [string]$roleObj.cli_slug
            if (-not $allowedSlugs.Contains($slug)) {
                $allowedSlugs.Add($slug)
            }
        }
    }
    if ($null -ne $cfg.legacy_repro_cli_slugs) {
        foreach ($legacySlug in @($cfg.legacy_repro_cli_slugs)) {
            $text = [string]$legacySlug
            if (-not [string]::IsNullOrWhiteSpace($text) -and -not $allowedSlugs.Contains($text)) {
                $allowedSlugs.Add($text)
            }
        }
    }

    $allowedEfforts = @($cfg.allowed_efforts | ForEach-Object { [string]$_ })
    if ($allowedEfforts.Count -eq 0) {
        throw "agent-models.json 缺少 allowed_efforts：$($loaded.ConfigPath)"
    }

    $resolvedModel = if ([string]::IsNullOrWhiteSpace($Model)) { [string]$literary.cli_slug } else { $Model }
    $resolvedEffort = if ([string]::IsNullOrWhiteSpace($Effort)) { [string]$literary.effort } else { $Effort }

    if (-not $allowedSlugs.Contains($resolvedModel)) {
        throw "未登记的模型 slug：$resolvedModel（请先在 $($loaded.ConfigPath) 中登记；当前允许：$($allowedSlugs -join ', ')）"
    }
    if ($allowedEfforts -notcontains $resolvedEffort) {
        throw "无效的 reasoning effort：$resolvedEffort（允许值：$($allowedEfforts -join ', ')）"
    }

    return [PSCustomObject]@{
        ConfigPath = $loaded.ConfigPath
        Model = $resolvedModel
        Effort = $resolvedEffort
        ModelName = [string]$literary.model_name
        SlugVerified = [bool]$literary.slug_verified_via_agy_models
    }
}
