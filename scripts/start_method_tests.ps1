param(
    [string]$Server = 'seeklab-01.ece.ncsu.edu',
    [int]$WaitMinutes = 0
)
$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $PSScriptRoot
$keyPath = Join-Path $env:USERPROFILE '.ssh/rna_seeklab'
$sshOptions = @('-i', $keyPath, '-o', 'IdentitiesOnly=yes', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes', '-o', 'HostKeyAlias=seeklab-01.ece.ncsu.edu', '-o', 'ConnectTimeout=10', '-o', 'ServerAliveInterval=10', '-o', 'ServerAliveCountMax=2')
$runLine = (Select-String -Path (Join-Path $repoRoot 'configs/rna_method_tests_20261112.yaml') -Pattern '^run_name:').Line
$runName = $runLine.Split(':', 2)[1].Trim()
if ($runName -notmatch '^[a-zA-Z0-9_-]+$') { throw 'Invalid configured run name.' }
$deadline = (Get-Date).AddMinutes($WaitMinutes)
$connection = $null
do {
    $previousPreference = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    $answer = & ssh @sshOptions "tkadam@$Server" 'echo $SSH_CONNECTION' 2>&1
    $sshExit = $LASTEXITCODE
    $ErrorActionPreference = $previousPreference
    if ($sshExit -eq 0) {
        $connection = ($answer | Out-String).Trim()
        break
    }
    Write-Output ('Seeklab unavailable: ' + (($answer | Out-String).Trim()))
    if ((Get-Date) -ge $deadline) { throw 'Seeklab unavailable; no data fits started.' }
    Start-Sleep -Seconds 30
} while ($true)
$parts = $connection -split '\s+'
if ($parts.Count -ne 4) { throw 'Unexpected SSH_CONNECTION response.' }
$verifiedAddress = $parts[2]
Write-Output ('Verified Seeklab address: ' + $verifiedAddress)
$cachePath = Join-Path $repoRoot '.cache'
New-Item -ItemType Directory -Path $cachePath -Force | Out-Null
@{hostname='seeklab-01.ece.ncsu.edu'; address=$verifiedAddress; host_key_verification='strict saved host key'; checked_utc=(Get-Date).ToUniversalTime().ToString('o')} | ConvertTo-Json | Set-Content (Join-Path $cachePath 'verified_seeklab_address.json')
$stamp = (Get-Date).ToUniversalTime().ToString('yyyyMMdd_HHmmss')
$archiveName = "method_tests_source_$stamp.zip"
$archivePath = Join-Path $repoRoot ('tmp/' + $archiveName)
New-Item -ItemType Directory -Path (Split-Path $archivePath) -Force | Out-Null
$files = @(
    'src/models/method_tests.py',
    'scripts/run_method_tests.py',
    'scripts/verify_method_tests.py',
    'scripts/launch_method_tests.py',
    'scripts/package_method_tests.py',
    'tests/test_method_tests.py',
    'configs/rna_method_tests_20261112.yaml',
    'docs/method_tests_plan_20261112.md',
    'docs/method_ideas_20261112.md'
)
Add-Type -AssemblyName System.IO.Compression.FileSystem
Add-Type -AssemblyName System.IO.Compression
$archive = [System.IO.Compression.ZipFile]::Open($archivePath, [System.IO.Compression.ZipArchiveMode]::Create)
try {
    foreach ($relative in $files) {
        [System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile($archive, (Join-Path $repoRoot $relative), $relative, [System.IO.Compression.CompressionLevel]::Optimal) | Out-Null
    }
} finally { $archive.Dispose() }
$remoteAddress = if ($verifiedAddress.Contains(':')) { "[$verifiedAddress]" } else { $verifiedAddress }
& scp @sshOptions $archivePath "tkadam@${remoteAddress}:/home/tkadam/rna_remote/$archiveName"
if ($LASTEXITCODE -ne 0) { throw 'Source upload failed; no data fits started.' }
$launchCode = @'
import json, os, pathlib, subprocess, zipfile
root=pathlib.Path('/home/tkadam/rna_remote')
os.chdir(root)
run=root/'results/runs/RUN_PLACEHOLDER'
if (run/'summary.json').exists():
    raise SystemExit('Preserving existing completed run; inspect it rather than launching twice.')
status=run/'orchestration_status.json'
if status.exists():
    previous=json.loads(status.read_text())
    if previous.get('status')=='running':
        try:
            os.kill(previous['pid'],0)
        except ProcessLookupError:
            pass
        else:
            raise SystemExit('A method workflow is already running.')
with zipfile.ZipFile(root/'ARCHIVE_PLACEHOLDER') as archive:
    for entry in archive.namelist():
        resolved=(root/entry).resolve()
        if not resolved.is_relative_to(root):
            raise ValueError('Unsafe source archive entry')
    archive.extractall(root)
run.mkdir(parents=True,exist_ok=True)
env=dict(os.environ)
env['PYTHONPATH']='.oneweek_deps:.leaderboard_envs/graphgpt_deps:.meeting_deps:.integrated_deps:.pivot_deps'
env.update({k:'4' for k in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS']})
with (run/'launcher_console.log').open('w') as output:
    process=subprocess.Popen(['python3','scripts/launch_method_tests.py','--config','configs/rna_method_tests_20261112.yaml'],cwd=root,env=env,stdout=output,stderr=subprocess.STDOUT,start_new_session=True)
print(json.dumps({'status':'launched','pid':process.pid,'run':str(run)}))
'@
$launchCode = $launchCode.Replace('ARCHIVE_PLACEHOLDER', $archiveName)
$launchCode = $launchCode.Replace('RUN_PLACEHOLDER', $runName)
$launchCode | & ssh @sshOptions "tkadam@$verifiedAddress" 'cd /home/tkadam/rna_remote && python3 -'
if ($LASTEXITCODE -ne 0) { throw 'Remote launch failed; inspect the printed reason.' }
