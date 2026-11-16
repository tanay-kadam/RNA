param([string]$Server = '10.12.17.6')
$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $PSScriptRoot
$sshOptions = @('-i', (Join-Path $env:USERPROFILE '.ssh/rna_seeklab'), '-o', 'IdentitiesOnly=yes', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes', '-o', 'HostKeyAlias=seeklab-01.ece.ncsu.edu', '-o', 'ConnectTimeout=12', '-o', 'ServerAliveInterval=10', '-o', 'ServerAliveCountMax=2')
$runLine = (Select-String -Path (Join-Path $repoRoot 'configs/rna_deadline_tests_20261113.yaml') -Pattern '^run_name:').Line
$runName = $runLine.Split(':', 2)[1].Trim()
if ($runName -notmatch '^[a-zA-Z0-9_-]+$') { throw 'Invalid run name.' }
& ssh @sshOptions "tkadam@$Server" 'echo $SSH_CONNECTION'
if ($LASTEXITCODE -ne 0) { throw 'Could not connect with the saved strict host identity.' }
$stamp = (Get-Date).ToUniversalTime().ToString('yyyyMMdd_HHmmss')
$archiveName = "deadline_source_$stamp.zip"
$archivePath = Join-Path $repoRoot ('tmp/' + $archiveName)
$files = @('src/models/deadline_projects.py', 'scripts/run_deadline_tests.py', 'scripts/verify_deadline_tests.py', 'scripts/launch_deadline_tests.py', 'tests/test_deadline_projects.py', 'configs/rna_deadline_tests_20261113.yaml', 'docs/deadline_tests_plan_20261113.md', 'docs/deadline_project_shortlist_20261113.md')
Add-Type -AssemblyName System.IO.Compression.FileSystem
Add-Type -AssemblyName System.IO.Compression
$archive = [System.IO.Compression.ZipFile]::Open($archivePath, [System.IO.Compression.ZipArchiveMode]::Create)
try {
    foreach ($relative in $files) {
        [System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile($archive, (Join-Path $repoRoot $relative), $relative, [System.IO.Compression.CompressionLevel]::Optimal) | Out-Null
    }
} finally { $archive.Dispose() }
& scp @sshOptions $archivePath "tkadam@${Server}:/home/tkadam/rna_remote/$archiveName"
if ($LASTEXITCODE -ne 0) { throw 'Source upload failed.' }
$launchCode = @'
import json, os, pathlib, subprocess, zipfile
root=pathlib.Path('/home/tkadam/rna_remote')
run=root/'results/runs/RUN_PLACEHOLDER'
if (run/'orchestration_status.json').exists():
    raise SystemExit('Preserving existing run; inspect before launching another.')
with zipfile.ZipFile(root/'ARCHIVE_PLACEHOLDER') as archive:
    for entry in archive.namelist():
        if not (root/entry).resolve().is_relative_to(root):
            raise ValueError('Unsafe archive path')
    archive.extractall(root)
run.mkdir(parents=True,exist_ok=True)
env=dict(os.environ)
env['PYTHONPATH']='.oneweek_deps:.leaderboard_envs/graphgpt_deps:.meeting_deps:.integrated_deps:.pivot_deps'
env.update({k:'4' for k in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS']})
with (run/'launcher_console.log').open('w') as output:
    process=subprocess.Popen(['python3','scripts/launch_deadline_tests.py','--config','configs/rna_deadline_tests_20261113.yaml'],cwd=root,env=env,stdout=output,stderr=subprocess.STDOUT,start_new_session=True)
print(json.dumps({'status':'launched','pid':process.pid,'run':str(run)}))
'@
$launchCode = $launchCode.Replace('ARCHIVE_PLACEHOLDER', $archiveName).Replace('RUN_PLACEHOLDER', $runName)
$launchCode | & ssh @sshOptions "tkadam@$Server" 'cd /home/tkadam/rna_remote && python3 -'
if ($LASTEXITCODE -ne 0) { throw 'Remote launch failed; inspect the retained output.' }
