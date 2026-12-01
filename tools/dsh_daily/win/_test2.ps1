
$exe = (Get-ChildItem "$env:LOCALAPPDATA\OpenAI\Codex\bin" -Recurse -Filter codex.exe | Select-Object -First 1).FullName
"--- flags mentioning sandbox/git/approval:"
& $exe exec --help 2>&1 | Select-String -Pattern 'sandbox|git|approval|--json|--model' | Select-Object -First 8
$wd = Join-Path $env:TEMP 'codex-probe'
New-Item -ItemType Directory -Force -Path $wd | Out-Null
Set-Location $wd
"--- exec run:"
$out = & $exe exec --skip-git-repo-check "Reply with exactly: READY" 2>&1
$code = $LASTEXITCODE
"exit=$code"
"--- stdout/stderr tail:"
$out | Select-Object -Last 12
