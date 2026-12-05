$ErrorActionPreference = "Stop"

$script:SftRoot = Split-Path -Parent (Split-Path -Parent $PSCommandPath)
$script:SeedRunner = Join-Path $script:SftRoot "run-agy-seed-gen.ps1"
. (Join-Path $script:SftRoot "agent-models.ps1")
$script:DefaultLiteraryModel = (Resolve-SparkPenLiteraryModel).Model
$script:DailySeed = Join-Path $script:SftRoot "workspace\seeds\w200_scope_daily_001"
$script:ComedySeed = Join-Path $script:SftRoot "workspace\seeds\w200_scope_comedy_002"
$script:ArtifactRoot = Join-Path (Split-Path -Parent $script:SftRoot) ".tmp\antigravity-v3-seeds"

function New-TestDirectory {
    $path = Join-Path ([IO.Path]::GetTempPath()) ("sparkpen-seed-test-" + [guid]::NewGuid().ToString("N"))
    New-Item -ItemType Directory -Force -Path $path | Out-Null
    return $path
}

function New-ValidSeedFixture {
    param([Parameter(Mandatory = $true)][string]$Directory)
    Copy-Item -LiteralPath $script:ComedySeed -Destination $Directory -Recurse -Force
    $beatPath = Join-Path $Directory "节拍表.txt"
    $rawBeat = Get-Content -Raw -Encoding UTF8 -LiteralPath $beatPath
    $rawBeat = $rawBeat.Replace("无则写无", "暂无新的揭示")
    $rawBeat = $rawBeat.Replace(("无则写" + [char]0x201c + "无" + [char]0x201d), "暂无新的揭示")
    $rawBeat = $rawBeat.Replace(("无则写" + [char]0x2018 + "无" + [char]0x2019), "暂无新的揭示")
    $rawBeat |
        Set-Content -LiteralPath $beatPath -Encoding UTF8
    $indexPath = Join-Path $Directory "seed_index.json"
    $index = Get-Content -Raw -Encoding UTF8 -LiteralPath $indexPath | ConvertFrom-Json
    $index.project_seed_id = "seed_test_fixture"
    $index | ConvertTo-Json -Depth 20 | Set-Content -LiteralPath $indexPath -Encoding UTF8
}

function New-FakeSeedAgyCommand {
    param(
        [Parameter(Mandatory = $true)][string]$Directory,
        [Parameter(Mandatory = $true)][ValidateSet("success", "failed", "invalid")][string]$Status
    )
    $scriptPath = Join-Path $Directory ("fake-seed-agy-" + $Status + ".ps1")
    $commandPath = Join-Path $Directory ("fake-seed-agy-" + $Status + ".cmd")
    $resultStatus = if ($Status -eq "success" -or $Status -eq "invalid") { "SUCCESS" } else { "FAILED" }
    $copyBlock = if ($Status -eq "success" -or $Status -eq "invalid") {
        $invalidBlock = if ($Status -eq "invalid") {
            @"
Add-Content -LiteralPath (Join-Path `$outputRoot '节拍表.txt') -Value '无则写“无”' -Encoding UTF8
"@
        }
        else {
            ""
        }
        @"
`$source = `$env:SPARKPEN_TEST_FIXTURE
`$outputRoot = `$env:SPARKPEN_TEST_OUTPUT_ROOT
if (-not `$outputRoot) { throw 'fake AGY 未收到输出目录' }
Copy-Item -Path (Join-Path `$source '*') -Destination `$outputRoot -Recurse -Force
`$indexPath = Join-Path `$outputRoot 'seed_index.json'
`$index = Get-Content -Raw -Encoding UTF8 -LiteralPath `$indexPath | ConvertFrom-Json
`$index.project_seed_id = `$env:SPARKPEN_TEST_OUTPUT_ID
`$index | ConvertTo-Json -Depth 20 | Set-Content -LiteralPath `$indexPath -Encoding UTF8
$invalidBlock
"@
    }
    else {
        ""
    }
    $body = @"
`$counterPath = Join-Path `$env:SPARKPEN_TEST_FIXTURE_ROOT 'agy-count.txt'
`$count = 0
if (Test-Path -LiteralPath `$counterPath) { `$count = [int](Get-Content -Raw -LiteralPath `$counterPath) }
`$count++
Set-Content -LiteralPath `$counterPath -Value `$count -Encoding ASCII
$copyBlock
`$modelIndex = [Array]::IndexOf([array]`$args, '--model')
`$requestedModel = if (`$modelIndex -ge 0 -and (`$modelIndex + 1) -lt `$args.Count) { [string]`$args[`$modelIndex + 1] } else { '$($script:DefaultLiteraryModel)' }
`$init = [ordered]@{ event = 'init'; conversation_id = 'test-seed-conversation'; init = [ordered]@{ model = `$requestedModel } }
`$result = [ordered]@{ event = 'result'; result = [ordered]@{ status = '$resultStatus' } }
`$init | ConvertTo-Json -Compress
`$result | ConvertTo-Json -Compress
exit 0
"@
    Set-Content -LiteralPath $scriptPath -Value $body -Encoding UTF8
    $cmd = @"
@echo off
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$scriptPath" %*
"@
    Set-Content -LiteralPath $commandPath -Value $cmd -Encoding ASCII
    return $commandPath
}

function Get-LatestSeedManifest {
    param([Parameter(Mandatory = $true)][string]$ProjectSeedId)
    Get-ChildItem -LiteralPath $script:ArtifactRoot -Directory -ErrorAction SilentlyContinue |
        Sort-Object LastWriteTime -Descending |
        ForEach-Object {
            $manifestPath = Join-Path $_.FullName "seed-manifest.json"
            if (Test-Path -LiteralPath $manifestPath) {
                $manifest = Get-Content -Raw -Encoding UTF8 -LiteralPath $manifestPath | ConvertFrom-Json
                if ([string]$manifest.project_seed_id -eq $ProjectSeedId) { return $manifest }
            }
        } |
        Select-Object -First 1
}

Describe "run-agy-seed-gen revision 与真实解析 gate" {
    BeforeEach {
        $script:TempRoot = New-TestDirectory
        $script:Fixture = Join-Path $script:TempRoot "fixture"
        New-ValidSeedFixture -Directory $script:Fixture
        $env:SPARKPEN_TEST_FIXTURE = $script:Fixture
        $env:SPARKPEN_TEST_FIXTURE_ROOT = $script:TempRoot
    }

    AfterEach {
        Remove-Item Env:SPARKPEN_TEST_FIXTURE -ErrorAction SilentlyContinue
        Remove-Item Env:SPARKPEN_TEST_FIXTURE_ROOT -ErrorAction SilentlyContinue
        Remove-Item Env:SPARKPEN_TEST_OUTPUT_ID -ErrorAction SilentlyContinue
        Remove-Item Env:SPARKPEN_TEST_OUTPUT_ROOT -ErrorAction SilentlyContinue
        if (Test-Path -LiteralPath $script:TempRoot) {
            Remove-Item -LiteralPath $script:TempRoot -Recurse -Force
        }
        Get-ChildItem -LiteralPath (Join-Path $script:SftRoot "workspace\seeds") -Directory -ErrorAction SilentlyContinue |
            Where-Object { $_.Name -like "seed_test_*" } |
            Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
    }

    It "真实 gate 通过正例并拒绝 daily 当前负例" {
        $positiveReport = Join-Path $script:TempRoot "positive.json"
        & "D:\APP\conda\python.exe" (Join-Path $script:SftRoot "seed_parser_gate.py") `
            --seed-dir $script:Fixture --project-seed-id seed_test_fixture --workspace-mode script --output $positiveReport | Out-Null
        $LASTEXITCODE | Should Be 0
        (Get-Content -Raw -Encoding UTF8 -LiteralPath $positiveReport | ConvertFrom-Json).decision | Should Be "pass"

        $negativeReport = Join-Path $script:TempRoot "negative.json"
        & "D:\APP\conda\python.exe" (Join-Path $script:SftRoot "seed_parser_gate.py") `
            --seed-dir $script:DailySeed --project-seed-id w200_scope_daily_001 --workspace-mode novel --output $negativeReport | Out-Null
        $LASTEXITCODE | Should Be 1
        $negative = Get-Content -Raw -Encoding UTF8 -LiteralPath $negativeReport | ConvertFrom-Json
        $negative.decision | Should Be "reject"
        @($negative.errors | Where-Object { $_.code -eq "outline_field_missing" }).Count | Should Be 3
    }

    It "拒绝三类结构 JSON 的错误顶层类型" {
        @("seed_index.json", ".sparkarc\settings.json", "chr\characters.json") | ForEach-Object {
            Set-Content -LiteralPath (Join-Path $script:Fixture $_) -Value "[]" -Encoding UTF8
        }
        $reportPath = Join-Path $script:TempRoot "invalid-json-shape.json"
        & "D:\APP\conda\python.exe" (Join-Path $script:SftRoot "seed_parser_gate.py") `
            --seed-dir $script:Fixture --project-seed-id seed_test_fixture --workspace-mode script --output $reportPath | Out-Null
        $LASTEXITCODE | Should Be 1
        $report = Get-Content -Raw -Encoding UTF8 -LiteralPath $reportPath | ConvertFrom-Json
        @($report.errors | Where-Object { $_.code -eq "invalid_json_shape" }).Count | Should Be 3
    }

    It "修订成功时只写独立目录、只调用一次并保留旧种子哈希" {
        $outputId = "seed_test_revision_$([guid]::NewGuid().ToString('N'))"
        $env:SPARKPEN_TEST_OUTPUT_ID = $outputId
        $env:SPARKPEN_TEST_OUTPUT_ROOT = Join-Path $script:SftRoot ("workspace\seeds\" + $outputId)
        $oldOutlineHash = (Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $script:ComedySeed "大纲.txt")).Hash
        $fakeAgy = New-FakeSeedAgyCommand -Directory $script:TempRoot -Status success
        & $script:SeedRunner `
            -ProjectSeedId $outputId `
            -WorkspaceMode script `
            -Category "喜剧" `
            -RevisionSourceSeedId "w200_scope_comedy_002" `
            -RevisionPromptFile "prompts/w200_scope_comedy_revision_20260911.md" `
            -AgyExe $fakeAgy `
            -PythonExe "D:\APP\conda\python.exe" | Out-Null

        $outputPath = Join-Path $script:SftRoot ("workspace\seeds\" + $outputId)
        Test-Path -LiteralPath $outputPath | Should Be $true
        (Get-LatestSeedManifest -ProjectSeedId $outputId).decision | Should Be "revision_hard_gate_pass"
        (Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $script:TempRoot "agy-count.txt")).Trim() | Should Be "1"
        (Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $script:ComedySeed "大纲.txt")).Hash | Should Be $oldOutlineHash
        Remove-Item -LiteralPath $outputPath -Recurse -Force
    }

    It "AGY 失败和真实解析失败都写入 blocked manifest" {
        $failedId = "seed_test_failed_$([guid]::NewGuid().ToString('N'))"
        $env:SPARKPEN_TEST_OUTPUT_ID = $failedId
        $env:SPARKPEN_TEST_OUTPUT_ROOT = Join-Path $script:SftRoot ("workspace\seeds\" + $failedId)
        $failedAgy = New-FakeSeedAgyCommand -Directory $script:TempRoot -Status failed
        try {
            & $script:SeedRunner -ProjectSeedId $failedId -WorkspaceMode script -Category "喜剧" `
                -RevisionSourceSeedId "w200_scope_comedy_002" `
                -RevisionPromptFile "prompts/w200_scope_comedy_revision_20260911.md" `
                -AgyExe $failedAgy -PythonExe "D:\APP\conda\python.exe" | Out-Null
        }
        catch {
        }
        (Get-LatestSeedManifest -ProjectSeedId $failedId).decision | Should Be "blocked"

        $invalidId = "seed_test_invalid_$([guid]::NewGuid().ToString('N'))"
        $env:SPARKPEN_TEST_OUTPUT_ID = $invalidId
        $env:SPARKPEN_TEST_OUTPUT_ROOT = Join-Path $script:SftRoot ("workspace\seeds\" + $invalidId)
        $invalidAgy = New-FakeSeedAgyCommand -Directory $script:TempRoot -Status invalid
        try {
            & $script:SeedRunner -ProjectSeedId $invalidId -WorkspaceMode script -Category "喜剧" `
                -RevisionSourceSeedId "w200_scope_comedy_002" `
                -RevisionPromptFile "prompts/w200_scope_comedy_revision_20260911.md" `
                -AgyExe $invalidAgy -PythonExe "D:\APP\conda\python.exe" | Out-Null
        }
        catch {
        }
        $invalidManifest = Get-LatestSeedManifest -ProjectSeedId $invalidId
        $invalidManifest.decision | Should Be "blocked"
        $invalidManifest.parser_gate_decision | Should Be "reject"
        $invalidManifest.parser_gate_errors[0].code | Should Be "literal_template_residue"
    }

    It "禁止用修订种子继续修订，也禁止覆盖同名旧目录" {
        $fakeAgy = New-FakeSeedAgyCommand -Directory $script:TempRoot -Status success
        $threw = $false
        try {
            & $script:SeedRunner -ProjectSeedId "seed_test_revision_02" -WorkspaceMode script -Category "喜剧" `
                -RevisionSourceSeedId "seed_test_revision_01" `
                -RevisionPromptFile "prompts/w200_scope_comedy_revision_20260911.md" `
                -AgyExe $fakeAgy -PythonExe "D:\APP\conda\python.exe" | Out-Null
        }
        catch {
            $threw = $true
        }
        $threw | Should Be $true

        $sameId = "w200_scope_comedy_002"
        $threw = $false
        try {
            & $script:SeedRunner -ProjectSeedId $sameId -WorkspaceMode script -Category "喜剧" `
                -RevisionSourceSeedId $sameId `
                -RevisionPromptFile "prompts/w200_scope_comedy_revision_20260911.md" `
                -AgyExe $fakeAgy -PythonExe "D:\APP\conda\python.exe" | Out-Null
        }
        catch {
            $threw = $true
        }
        $threw | Should Be $true
    }
}
