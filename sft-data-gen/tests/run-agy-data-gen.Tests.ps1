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
        [Parameter(Mandatory = $true)][bool]$ZeroExit,
        [string]$CandidateFileName = "w200_test.md"
    )
    $scriptPath = Join-Path $Directory "fake-agy.ps1"
    $commandPath = Join-Path $Directory "fake-agy.cmd"
    $body = @"
`$counterPath = '$([IO.Path]::Combine($Directory, 'fake-agy-counter.txt'))'
`$callCount = 0
if (Test-Path -LiteralPath `$counterPath) { `$callCount = [int](Get-Content -Raw -LiteralPath `$counterPath) }
`$callCount++
Set-Content -LiteralPath `$counterPath -Value `$callCount -Encoding ASCII
`$candidate = Join-Path `$env:SPARKPEN_TEST_CANDIDATE_DIR '$CandidateFileName'
if (-not (`$env:SPARKPEN_TEST_SKIP_REPAIR_WRITE -eq '1' -and `$callCount -ge 2)) {
    Set-Content -LiteralPath `$candidate -Value '<think>计划</think>`n`n<conception>单元设计</conception>`n`n一段测试正文。' -Encoding UTF8
}
if (`$env:SPARKPEN_TEST_OUTSIDE_PATH) {
    Set-Content -LiteralPath `$env:SPARKPEN_TEST_OUTSIDE_PATH -Value '未经授权的工作区写入' -Encoding UTF8
}
`$init = [ordered]@{ event = 'init'; conversation_id = 'test-conversation'; init = [ordered]@{ model = 'gemini-3.8-flash-high'; cwd = (Get-Location).Path; agent = 'test-agent'; permission_mode = 'accept-edits' } }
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

function New-FakeRejectAuditScript {
    param([Parameter(Mandatory = $true)][string]$Directory)
    $path = Join-Path $Directory "fake-reject-audit.ps1"
    Set-Content -LiteralPath $path -Value "Write-Output '[REJECT] w200_test'; exit 1" -Encoding UTF8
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
        Remove-Item Env:SPARKPEN_TEST_AUDIT_CAPTURE_PATH -ErrorAction SilentlyContinue
        Remove-Item Env:SPARKPEN_TEST_SKIP_REPAIR_WRITE -ErrorAction SilentlyContinue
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
        Test-Path -LiteralPath (Join-Path $inputRoot "workspace\manifests\scriptwriter_inputs.jsonl") | Should Be $true
        $scriptwriterRows = @(Get-Content -Encoding UTF8 -LiteralPath (Join-Path $inputRoot "workspace\manifests\scriptwriter_inputs.jsonl") | Where-Object { $_.Trim() })
        $scriptwriterRows.Count | Should Be 1
        $run.actual_cwd | Should Be $inputRoot
        $run.turns[0].actual_cwd | Should Be $inputRoot
        $run.turns[0].agent | Should Be "test-agent"
        $run.sandbox_enabled | Should Be $true
    }

    It "单 ID 过滤只生成一条上下文并让投影与审计使用过滤后的清单" {
        $env:SPARKPEN_TEST_CANDIDATE_DIR = $script:CandidateAbsolute
        $script:Commission = Join-Path $script:TempRoot "commission-filtered.jsonl"
        @(
            '{"id":"w200_test_1","project_seed_id":"w200_v2_daily_rel_001","mode":"novel","target_chars":600}'
            '{"id":"w200_test_2","project_seed_id":"w200_v2_daily_rel_001","mode":"novel","target_chars":1800}'
        ) | Set-Content -LiteralPath $script:Commission -Encoding UTF8
        $env:SPARKPEN_TEST_AUDIT_CAPTURE_PATH = Join-Path $script:TempRoot "audit-commissions.jsonl"
        $auditScript = Join-Path $script:TempRoot "filtered-audit.ps1"
        @'
$index = [Array]::IndexOf([array]$args, '--commissions')
$commissionPath = [string]$args[$index + 1]
$rows = @(Get-Content -Encoding UTF8 -LiteralPath $commissionPath | Where-Object { $_.Trim() })
Set-Content -LiteralPath $env:SPARKPEN_TEST_AUDIT_CAPTURE_PATH -Value ($rows -join "`n") -Encoding UTF8
Write-Output '[PASS] w200_test_2'
exit 0
'@ | Set-Content -LiteralPath $auditScript -Encoding UTF8
        $fakeAgy = New-FakeAgyCommand `
            -Directory $script:TempRoot `
            -Success $true `
            -ZeroExit $true `
            -CandidateFileName "w200_test_2.md"

        & $script:Runner `
            -PromptFile $script:Prompt `
            -CandidateDir $script:CandidateRelative `
            -Commissions $script:Commission `
            -CommissionId "w200_test_2" `
            -AgyExe $fakeAgy `
            -PythonExe "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" `
            -AuditScript $auditScript `
            -MaxRepairRounds 0 | Out-Null

        $manifestPath = Get-ChildItem -LiteralPath (Join-Path $script:SftRoot "..\.tmp\antigravity") -Directory |
            Sort-Object LastWriteTime -Descending |
            ForEach-Object { Join-Path $_.FullName "run-manifest.json" } |
            Where-Object {
                (Test-Path -LiteralPath $_) -and
                ((Get-Content -Raw -LiteralPath $_ | ConvertFrom-Json).candidate_directory -eq $script:CandidateAbsolute)
            } |
            Select-Object -First 1
        $run = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
        $run.commissions | Should Be ((Resolve-Path -LiteralPath $script:Commission).Path)
        $run.commission_filter_id | Should Be "w200_test_2"
        (Get-Content -Encoding UTF8 -LiteralPath $run.effective_commissions | Where-Object { $_.Trim() }).Count | Should Be 1
        ((Get-Content -Raw -Encoding UTF8 -LiteralPath $run.effective_commissions | ConvertFrom-Json).id) | Should Be "w200_test_2"
        (Get-Content -Encoding UTF8 -LiteralPath $run.scriptwriter_inputs_source | Where-Object { $_.Trim() }).Count | Should Be 1
        ((Get-Content -Raw -Encoding UTF8 -LiteralPath $run.scriptwriter_inputs_source | ConvertFrom-Json).commission_id) | Should Be "w200_test_2"
        $stagedCommission = Join-Path $run.input_view_directory "workspace\manifests\commission.filtered.jsonl"
        (Get-Content -Encoding UTF8 -LiteralPath $stagedCommission | Where-Object { $_.Trim() }).Count | Should Be 1
        ((Get-Content -Raw -Encoding UTF8 -LiteralPath $stagedCommission | ConvertFrom-Json).id) | Should Be "w200_test_2"
        $capturedAudit = Get-Content -Raw -Encoding UTF8 -LiteralPath $env:SPARKPEN_TEST_AUDIT_CAPTURE_PATH | ConvertFrom-Json
        $capturedAudit.id | Should Be "w200_test_2"
        (Get-Content -Encoding UTF8 -LiteralPath $script:Commission | Where-Object { $_.Trim() }).Count | Should Be 2
        Test-Path -LiteralPath (Join-Path $script:CandidateAbsolute "w200_test_2.md") | Should Be $true
    }

    It "未知单 ID 在调用上下文适配器前直接阻塞" {
        $env:SPARKPEN_TEST_CANDIDATE_DIR = $script:CandidateAbsolute
        $fakeAgy = New-FakeAgyCommand -Directory $script:TempRoot -Success $true -ZeroExit $true
        $threw = $false
        $message = ""
        try {
            & $script:Runner `
                -PromptFile $script:Prompt `
                -CandidateDir $script:CandidateRelative `
                -Commissions $script:Commission `
                -CommissionId "missing-commission" `
                -AgyExe $fakeAgy `
                -PythonExe "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" `
                -AuditScript $script:FakeAudit `
                -MaxRepairRounds 0 | Out-Null
        }
        catch {
            $threw = $true
            $message = $_.Exception.Message
        }
        $threw | Should Be $true
        $message | Should Match "找不到指定 commission_id"
        @(Get-ChildItem -LiteralPath $script:CandidateAbsolute -File -ErrorAction SilentlyContinue).Count | Should Be 0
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

    It "专有模式准备包复用完整 renderer 且不暴露大型手册或 Oracle" {
        $env:SPARKPEN_TEST_CANDIDATE_DIR = $script:CandidateAbsolute
        & $script:Runner `
            -PromptFile $script:Prompt `
            -AuthorEntry v3 `
            -CandidateDir $script:CandidateRelative `
            -Commissions $script:Commission `
            -CommissionId "w200_test" `
            -PrepareOnly `
            -SpecializedInputProjection | Out-Null

        $manifestPath = Get-ChildItem -LiteralPath (Join-Path $script:SftRoot "..\.tmp\antigravity") -Directory |
            Sort-Object LastWriteTime -Descending |
            ForEach-Object { Join-Path $_.FullName "run-manifest.json" } |
            Where-Object {
                (Test-Path -LiteralPath $_) -and
                ((Get-Content -Raw -LiteralPath $_ | ConvertFrom-Json).candidate_directory -eq $script:CandidateAbsolute)
            } |
            Select-Object -First 1
        $run = Get-Content -Raw -LiteralPath $manifestPath | ConvertFrom-Json
        $run.decision | Should Be "prepared_only"
        $run.specialized_input_projection | Should Be $true
        $run.prepare_only | Should Be $true
        $run.label_recipe | Should Be "legacy"
        $inputRoot = $run.allowed_read_roots[0]
        (Test-Path -LiteralPath (Join-Path $inputRoot "agents.md")) | Should Be $false
        (Test-Path -LiteralPath (Join-Path $inputRoot "production-guide.md")) | Should Be $false
        (Test-Path -LiteralPath (Join-Path $inputRoot "workspace\oracles")) | Should Be $false
        (Test-Path -LiteralPath (Join-Path $inputRoot "workspace\manifests\commission.filtered.jsonl")) | Should Be $false
        $packageRoot = Join-Path $inputRoot "specialized"
        (Test-Path -LiteralPath (Join-Path $packageRoot "system.md")) | Should Be $true
        (Test-Path -LiteralPath (Join-Path $packageRoot "user.md")) | Should Be $true
        $package = Get-Content -Raw -LiteralPath (Join-Path $packageRoot "messages.json") | ConvertFrom-Json
        $systemText = Get-Content -Raw -LiteralPath (Join-Path $packageRoot "system.md")
        $systemText | Should Be $package.messages[0].content
        $systemText.Contains("<conception>") | Should Be $true
        $systemText.Contains("<think>") | Should Be $false
        (Get-Content -Raw -LiteralPath (Join-Path $packageRoot "user.md")) | Should Be $package.messages[1].content
        $commission = Get-Content -Raw -LiteralPath (Join-Path $packageRoot "commission.json") | ConvertFrom-Json
        $commission.id | Should Be "w200_test"
        $commission.target_chars | Should Be 600
        ($package | ConvertTo-Json -Depth 30).Contains('"oracle') | Should Be $false
        $run.specialized_renderer.function | Should Be "build_messages"
        (Get-ChildItem -LiteralPath $script:CandidateAbsolute -File -ErrorAction SilentlyContinue).Count | Should Be 0
    }

    It "final_only_v1 必须显式 opt-in 且写入准备包 manifest" {
        $env:SPARKPEN_TEST_CANDIDATE_DIR = $script:CandidateAbsolute
        & $script:Runner `
            -PromptFile $script:Prompt `
            -AuthorEntry v3 `
            -CandidateDir $script:CandidateRelative `
            -Commissions $script:Commission `
            -CommissionId "w200_test" `
            -PrepareOnly `
            -SpecializedInputProjection `
            -LabelRecipe final_only_v1 | Out-Null

        $manifestPath = Get-ChildItem -LiteralPath (Join-Path $script:SftRoot "..\.tmp\antigravity") -Directory |
            Sort-Object LastWriteTime -Descending |
            ForEach-Object { Join-Path $_.FullName "run-manifest.json" } |
            Where-Object {
                (Test-Path -LiteralPath $_) -and
                ((Get-Content -Raw -LiteralPath $_ | ConvertFrom-Json).candidate_directory -eq $script:CandidateAbsolute)
            } |
            Select-Object -First 1
        $run = Get-Content -Raw -LiteralPath $manifestPath | ConvertFrom-Json
        $run.decision | Should Be "prepared_only"
        $run.label_recipe | Should Be "final_only_v1"
        $run.label_recipe_scope | Should Be "offline_training_labels_only"
        $run.label_recipe_requires_no_tools | Should Be $true
        $run.specialized_input_projection | Should Be $true
        (Test-Path -LiteralPath (Join-Path $run.input_view_directory "specialized\messages.json")) | Should Be $true
        (Get-ChildItem -LiteralPath $script:CandidateAbsolute -File -ErrorAction SilentlyContinue).Count | Should Be 0
    }

    It "final_only_v1 没有专有输入投影时直接阻断" {
        $env:SPARKPEN_TEST_CANDIDATE_DIR = $script:CandidateAbsolute
        $fakeAgy = New-FakeAgyCommand -Directory $script:TempRoot -Success $true -ZeroExit $true
        $threw = $false
        $message = ""
        try {
            & $script:Runner `
                -PromptFile $script:Prompt `
                -CandidateDir $script:CandidateRelative `
                -Commissions $script:Commission `
                -AgyExe $fakeAgy `
                -LabelRecipe final_only_v1 | Out-Null
        }
        catch {
            $threw = $true
            $message = $_.Exception.Message
        }
        $threw | Should Be $true
        $message | Should Match "final_only_v1 只允许用于无工具专有输入投影"
        Test-Path -LiteralPath $script:CandidateAbsolute | Should Be $false
    }

    It "final_only_v1 在显式专有投影下允许启动 AGY" {
        $env:SPARKPEN_TEST_CANDIDATE_DIR = $script:CandidateAbsolute
        $fakeAgy = New-FakeAgyCommand -Directory $script:TempRoot -Success $true -ZeroExit $true
        & $script:Runner `
            -PromptFile $script:Prompt `
            -AuthorEntry v3 `
            -CandidateDir $script:CandidateRelative `
            -Commissions $script:Commission `
            -CommissionId "w200_test" `
            -SpecializedInputProjection `
            -AgyExe $fakeAgy `
            -PythonExe "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" `
            -AuditScript $script:FakeAudit `
            -MaxRepairRounds 0 `
            -LabelRecipe final_only_v1 | Out-Null

        $manifestPath = Get-ChildItem -LiteralPath (Join-Path $script:SftRoot "..\.tmp\antigravity") -Directory |
            Sort-Object LastWriteTime -Descending |
            ForEach-Object { Join-Path $_.FullName "run-manifest.json" } |
            Where-Object {
                (Test-Path -LiteralPath $_) -and
                ((Get-Content -Raw -LiteralPath $_ | ConvertFrom-Json).candidate_directory -eq $script:CandidateAbsolute)
            } |
            Select-Object -First 1
        $run = Get-Content -Raw -LiteralPath $manifestPath | ConvertFrom-Json
        $run.decision | Should Be "hard_gate_pass"
        $run.prepare_only | Should Be $false
        $run.label_recipe | Should Be "final_only_v1"
        Test-Path -LiteralPath (Join-Path $script:CandidateAbsolute "w200_test.md") | Should Be $true
    }

    It "专有模式多 commission 在上下文装配前直接阻塞" {
        $env:SPARKPEN_TEST_CANDIDATE_DIR = $script:CandidateAbsolute
        $script:Commission = Join-Path $script:TempRoot "commission-specialized-multiple.jsonl"
        $artifactRoot = Join-Path $script:SftRoot "..\.tmp\antigravity"
        $existingArtifacts = @(Get-ChildItem -LiteralPath $artifactRoot -Directory -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Name)
        @(
            '{"id":"w200_test_1","project_seed_id":"w200_v2_daily_rel_001","mode":"novel","target_chars":600}'
            '{"id":"w200_test_2","project_seed_id":"w200_v2_daily_rel_001","mode":"novel","target_chars":1800}'
        ) | Set-Content -LiteralPath $script:Commission -Encoding UTF8

        $threw = $false
        $message = ""
        try {
            & $script:Runner `
                -PromptFile $script:Prompt `
                -AuthorEntry v3 `
                -CandidateDir $script:CandidateRelative `
                -Commissions $script:Commission `
                -PrepareOnly `
                -SpecializedInputProjection | Out-Null
        }
        catch {
            $threw = $true
            $message = $_.Exception.Message
        }

        $threw | Should Be $true
        $message | Should Match "专有模式输入投影必须严格对应一条 commission"
        (Get-ChildItem -LiteralPath $script:CandidateAbsolute -File -ErrorAction SilentlyContinue).Count | Should Be 0
        $newArtifacts = @(Get-ChildItem -LiteralPath $artifactRoot -Directory -ErrorAction SilentlyContinue |
            Where-Object { $_.Name -notin $existingArtifacts })
        $newArtifacts.Count | Should Be 1
        (Test-Path -LiteralPath (Join-Path $newArtifacts[0].FullName "scriptwriter_inputs.jsonl")) | Should Be $false
    }

    It "返修即使 CLI 成功但正文未变化也记录 unchanged 与前后哈希字节" {
        $env:SPARKPEN_TEST_CANDIDATE_DIR = $script:CandidateAbsolute
        $env:SPARKPEN_TEST_SKIP_REPAIR_WRITE = "1"
        $fakeAgy = New-FakeAgyCommand -Directory $script:TempRoot -Success $true -ZeroExit $true
        $rejectAudit = New-FakeRejectAuditScript -Directory $script:TempRoot
        $threw = $false
        try {
            & $script:Runner `
                -PromptFile $script:Prompt `
                -CandidateDir $script:CandidateRelative `
                -Commissions $script:Commission `
                -AgyExe $fakeAgy `
                -PythonExe "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" `
                -AuditScript $rejectAudit `
                -MaxRepairRounds 1 | Out-Null
        }
        catch {
            $threw = $true
        }
        $threw | Should Be $true
        $manifestPath = Get-ChildItem -LiteralPath (Join-Path $script:SftRoot "..\.tmp\antigravity") -Directory |
            Sort-Object LastWriteTime -Descending |
            ForEach-Object { Join-Path $_.FullName "run-manifest.json" } |
            Where-Object {
                (Test-Path -LiteralPath $_) -and
                ((Get-Content -Raw -LiteralPath $_ | ConvertFrom-Json).candidate_directory -eq $script:CandidateAbsolute)
            } |
            Select-Object -First 1
        $run = Get-Content -Raw -LiteralPath $manifestPath | ConvertFrom-Json
        $run.repairs.Count | Should Be 1
        $run.repairs[0].invocation_status | Should Be "completed"
        $run.repairs[0].status | Should Be "unchanged"
        $run.repairs[0].files.Count | Should Be 1
        $run.repairs[0].files[0].status | Should Be "unchanged"
        $run.repairs[0].files[0].before.bytes | Should Be $run.repairs[0].files[0].after.bytes
        $run.repairs[0].files[0].before.sha256 | Should Be $run.repairs[0].files[0].after.sha256
    }
}
