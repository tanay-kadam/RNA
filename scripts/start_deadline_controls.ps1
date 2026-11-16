param([string]$Server = '10.12.17.6')
$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $PSScriptRoot
$sshOptions = @('-i', (Join-Path $env:USERPROFILE '.ssh/rna_seeklab'), '-o', 'IdentitiesOnly=yes', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes', '-o', 'HostKeyAlias=seeklab-01.ece.ncsu.edu', '-o', 'ConnectTimeout=12', '-o', 'ServerAliveInterval=10', '-o', 'ServerAliveCountMax=2')
$stamp = (Get-Date).ToUniversalTime().ToString('yyyyMMdd_HHmmss')
$archiveName = "deadline_controls_source_$stamp.zip"
$archivePath = Join-Path $repoRoot ('tmp/' + $archiveName)
$files = @('scripts/check_deadline_controls.py', 'scripts/finish_deadline_tests.py', 'scripts/package_deadline_tests.py', 'tests/test_deadline_controls.py', 'configs/rna_deadline_controls_20261113.yaml', 'docs/deadline_controls_plan_20261113.md')
Add-Type -AssemblyName System.IO.Compression.FileSystem
Add-Type -AssemblyName System.IO.Compression
$archive = [System.IO.Compression.ZipFile]::Open($archivePath, [System.IO.Compression.ZipArchiveMode]::Create)
try {
    foreach ($relative in $files) {
        [System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile($archive, (Join-Path $repoRoot $relative), $relative, [System.IO.Compression.CompressionLevel]::Optimal) | Out-Null
    }
} finally { $archive.Dispose() }
& scp @sshOptions $archivePath "tkadam@${Server}:/home/tkadam/rna_remote/$archiveName"
if ($LASTEXITCODE -ne 0) { throw 'Control source upload failed.' }
$code = @'
import json, os, pathlib, subprocess, zipfile
root=pathlib.Path('/home/tkadam/rna_remote')
run=root/'results/runs/rna_deadline_tests_20261113_v1'
if json.loads((run/'orchestration_status.json').read_text())['status']!='complete':
    raise SystemExit('Primary workflow has not finished.')
if (run/'final_status.json').exists():
    raise SystemExit('Preserving existing final-stage status; inspect before relaunch.')
with zipfile.ZipFile(root/'ARCHIVE_PLACEHOLDER') as archive:
    for entry in archive.namelist():
        if not (root/entry).resolve().is_relative_to(root):
            raise ValueError('Unsafe archive path')
    archive.extractall(root)
env=dict(os.environ)
env['PYTHONPATH']='.oneweek_deps:.leaderboard_envs/graphgpt_deps:.meeting_deps:.integrated_deps:.pivot_deps'
env.update({k:'4' for k in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS']})
with (run/'final_launcher.log').open('w') as output:
    p=subprocess.Popen(['python3','scripts/finish_deadline_tests.py','--config','configs/rna_deadline_controls_20261113.yaml'],cwd=root,env=env,stdout=output,stderr=subprocess.STDOUT,start_new_session=True)
print(json.dumps({'pid':p.pid,'status':'launched controls and final checks'}))
'@
$code = $code.Replace('ARCHIVE_PLACEHOLDER', $archiveName)
$code | & ssh @sshOptions "tkadam@$Server" 'cd /home/tkadam/rna_remote && python3 -'
if ($LASTEXITCODE -ne 0) { throw 'Control launch failed.' }
