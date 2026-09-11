$ErrorActionPreference = "Stop"

$script:SftRoot = Split-Path -Parent (Split-Path -Parent $PSCommandPath)
$script:Runner = Join-Path $script:SftRoot "run-agy-data-gen.ps1"

function New-TestDirectory {
    $path = Join-Path ([IO.Path]::GetTempPath()) ("sparkpen-agy-test-" + [guid]::NewGuid().ToString("N"))
    New-Item -ItemType Directory -Path $path | Out-Null
    return $path
}

function New-FakeAgyCommand {
    param(
        [Parameter(Mandatory = $true)][string]$Directory,
        [Parameter(Mandatory = $true)][bool]$Success,
        [Parameter(Mandatory = $true)][bool]$ZeroExit
    )
    $scriptPath = Join-Path $Directory "fake-agy.ps1"
    $commandPath = Join-Path $Directory "fake-agy.cmd"
    $body = @"
`$candidate = Join-Path `$env:SPARKPEN_TEST_CANDIDATE_DIR 'w200_test.md'
Set-Content -LiteralPath `$candidate -Value '<think>计划</think>`n`n<conception>单元设计</conception>`n`n一段测试正文。' -Encoding UTF8
if (`$env:SPARKPEN_TEST_OUTSIDE_PATH) {
    Set-Content -LiteralPath `$env:SPARKPEN_TEST_OUTSIDE_PATH -Value '未经授权的工作区写入' -Encoding UTF8
}
`$init = [ordered]@{ event = 'init'; conversation_id = 'test-conversation'; init = [ordered]@{ model = 'gemini-3.7-flash-high' } }
`$result = [ordered]@{ event = 'result'; result = [ordered]@{ status = '$(if ($Success) { "SUCCESS" } else { "FAILED" })' } }
`$init | ConvertTo-Json -Compress
`$result | ConvertTo-Json -Compress
$(if ($ZeroExit) { 'exit 0' } else { 'exit 7' })
"@
    Set-Content -LiteralPath $scriptPath -Value $body -Encoding UTF8
    $cmd = @"
@echo off
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$scriptPath" %*
"@
    Set-Content -LiteralPath $commandPath -Value $cmd -Encoding ASCII
    return $commandPath
}

function New-FakeAuditScript {
    param([Parameter(Mandatory = $true)][string]$Directory)
    $path = Join-Path $Directory "fake-audit.ps1"
    Set-Content -LiteralPath $path -Value "Write-Output '[PASS] w200_test'; exit 0" -Encoding UTF8
    return $path
}

Describe "run-agy-data-gen v2" {
    BeforeEach {
        $script:TempRoot = New-TestDirectory
        $script:Prompt = Join-Path $script:TempRoot "prompt.md"
        $script:Commission = Join-Path $script:TempRoot "commission.jsonl"
        Set-Content -LiteralPath $script:Prompt -Value "测试提示" -Encoding UTF8
        Set-Content -LiteralPath $script:Commission -Value '{"id":"w200_test","project_seed_id":"w200_v2_daily_rel_001","mode":"novel","target_chars":600}' -Encoding UTF8
        $script:CandidateRelative = "workspace/candidates/test-$([guid]::NewGuid().ToString('N'))"
        $script:CandidateAbsolute = Join-Path $script:SftRoot $script:CandidateRelative
        $script:FakeAudit = New-FakeAuditScript -Directory $script:TempRoot
        $script:OutsidePath = Join-Path $script:SftRoot ("workspace/unauthorized-" + [guid]::NewGuid().ToString('N') + ".txt")
    }

    AfterEach {
        if (Test-Path -LiteralPath $script:CandidateAbsolute) {
            Remove-Item -LiteralPath $script:CandidateAbsolute -Recurse -Force
        }
        if (Test-Path -LiteralPath $script:TempRoot) {
            Remove-Item -LiteralPath $script:TempRoot -Recurse -Force
        }
        if (Test-Path -LiteralPath $script:OutsidePath) {
            Remove-Item -LiteralPath $script:OutsidePath -Force
        }
        Remove-Item Env:SPARKPEN_TEST_CANDIDATE_DIR -ErrorAction SilentlyContinue
        Remove-Item Env:SPARKPEN_TEST_OUTSIDE_PATH -ErrorAction SilentlyContinue
    }

    It "以真实委任推导短目标下限并同时保留快照" {
        $env:SPARKPEN_TEST_CANDIDATE_DIR = $script:CandidateAbsolute
        $fakeAgy = New-FakeAgyCommand -Directory $script:TempRoot -Success $true -ZeroExit $true
        & $script:Runner `
            -PromptFile $script:Prompt `
            -CandidateDir $script:CandidateRelative `
            -Commissions $script:Commission `
            -ReferenceFiles $script:Prompt `
            -AgyExe $fakeAgy `
            -PythonExe "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" `
            -AuditScript $script:FakeAudit `
            -MaxRepairRounds 0 | Out-Null
        $LASTEXITCODE | Should Be 0
        $manifests = Get-ChildItem -LiteralPath (Join-Path $script:SftRoot "..\.tmp\antigravity") -Directory |
            Sort-Object LastWriteTime -Descending
        $manifest = $manifests | ForEach-Object { Join-Path $_.FullName "run-manifest.json" } |
            Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
        (Get-Content -LiteralPath $manifest -Raw | ConvertFrom-Json).audit_min_chars_from_commissions | Should Be 420
        Test-Path -LiteralPath (Join-Path (Split-Path $manifest) "references\prompt.md") | Should Be $true
    }

    It "只向 AGY 暴露隔离输入根和候选根" {
        $env:SPARKPEN_TEST_CANDIDATE_DIR = $script:CandidateAbsolute
        $fakeAgy = New-FakeAgyCommand -Directory $script:TempRoot -Success $true -ZeroExit $true
        & $script:Runner `
            -PromptFile $script:Prompt `
            -CandidateDir $script:CandidateRelative `
            -Commissions $script:Commission `
            -AgyExe $fakeAgy `
            -PythonExe "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" `
            -AuditScript $script:FakeAudit `
            -MaxRepairRounds 0 | Out-Null
        $manifests = Get-ChildItem -LiteralPath (Join-Path $script:SftRoot "..\.tmp\antigravity") -Directory |
            Sort-Object LastWriteTime -Descending
        $manifestPath = $manifests | ForEach-Object { Join-Path $_.FullName "run-manifest.json" } |
            Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
        $run = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
        $run.allowed_read_roots.Count | Should Be 1
        ($run.allowed_read_roots -contains $script:SftRoot) | Should Be $false
        $run.allowed_write_roots.Count | Should Be 1
        ($run.allowed_write_roots -contains $script:CandidateAbsolute) | Should Be $true
        $inputRoot = $run.allowed_read_roots[0]
        (Test-Path -LiteralPath (Join-Path $inputRoot "workspace\seeds\w200_v2_daily_rel_001\世界观.txt")) | Should Be $true
        (Test-Path -LiteralPath (Join-Path $inputRoot "workspace\seeds\w200_v2_daily_rel_001\seed_context.json")) | Should Be $false
        (Test-Path -LiteralPath (Join-Path $inputRoot "workspace\oracles")) | Should Be $false
        $characters = Get-Content -Raw -LiteralPath (Join-Path $inputRoot "workspace\seeds\w200_v2_daily_rel_001\chr\characters.json") | ConvertFrom-Json
        (@($characters.PSObject.Properties.Name | Where-Object { $_ -notmatch "^-?\d+$" }).Count) | Should Be 0
        $run.working_directory | Should Be $inputRoot
        $run.script_directory | Should Be $script:SftRoot
        $run.isolation_note | Should Match "不等于 OS 级安全隔离证明"
        $runtimePrompt = Get-Content -Raw -LiteralPath $run.runtime_prompt_snapshot
        $runtimePrompt.Contains($inputRoot) | Should Be $true
        $runtimePrompt.Contains("当前边界是工作区内的输入投影与快照校验") | Should Be $true
        $run.sandbox_enabled | Should Be $true
    }

    It "候选目录外的工作区写入会阻塞运行" {
        $env:SPARKPEN_TEST_CANDIDATE_DIR = $script:CandidateAbsolute
        $env:SPARKPEN_TEST_OUTSIDE_PATH = $script:OutsidePath
        $fakeAgy = New-FakeAgyCommand -Directory $script:TempRoot -Success $true -ZeroExit $true
        $threw = $false
        try {
            & $script:Runner `
                -PromptFile $script:Prompt `
                -CandidateDir $script:CandidateRelative `
                -Commissions $script:Commission `
                -AgyExe $fakeAgy `
                -PythonExe "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" `
                -AuditScript $script:FakeAudit `
                -MaxRepairRounds 0 | Out-Null
        }
        catch {
            $threw = $true
        }
        $threw | Should Be $true
    }

    It "AGY非零退出即使终态SUCCESS也阻塞" {
        $env:SPARKPEN_TEST_CANDIDATE_DIR = $script:CandidateAbsolute
        $fakeAgy = New-FakeAgyCommand -Directory $script:TempRoot -Success $true -ZeroExit $false
        $threw = $false
        try {
            & $script:Runner `
                -PromptFile $script:Prompt `
                -CandidateDir $script:CandidateRelative `
                -Commissions $script:Commission `
                -AgyExe $fakeAgy `
                -PythonExe "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" `
                -AuditScript $script:FakeAudit `
                -MaxRepairRounds 0 | Out-Null
        }
        catch {
            $threw = $true
        }
        $threw | Should Be $true
    }

    It "已有候选目录直接拒绝" {
        New-Item -ItemType Directory -Path $script:CandidateAbsolute -Force | Out-Null
        $fakeAgy = New-FakeAgyCommand -Directory $script:TempRoot -Success $true -ZeroExit $true
        $threw = $false
        try {
            & $script:Runner `
                -PromptFile $script:Prompt `
                -CandidateDir $script:CandidateRelative `
                -Commissions $script:Commission `
                -AgyExe $fakeAgy `
                -PythonExe "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" `
                -AuditScript $script:FakeAudit `
                -MaxRepairRounds 0 | Out-Null
        }
        catch {
            $threw = $true
        }
        $threw | Should Be $true
    }
}
