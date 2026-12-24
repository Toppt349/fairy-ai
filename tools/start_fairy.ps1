param([switch]$Check)

$ErrorActionPreference = 'Stop'
$env:PYTHON_MANAGER_AUTOMATIC_INSTALL = '0'
$env:PYLAUNCHER_ALLOW_INSTALL = ''
$env:PYTHONHOME = ''
$env:PYTHONPATH = ''
$env:PYTHONUTF8 = '1'
$project = Split-Path -Parent $PSScriptRoot
$environment = Join-Path $project '.venv'
$consolePython = Join-Path $environment 'Scripts\python.exe'
$windowPython = Join-Path $environment 'Scripts\pythonw.exe'
$runtimeCheck = 'import sys; raise SystemExit(not (sys.version_info >= (3, 12) and sys.maxsize > 2**32))'

function Test-Python($Executable, [string[]]$Arguments) {
    try {
        & $Executable @Arguments *> $null
        return $LASTEXITCODE -eq 0
    } catch {
        return $false
    }
}

function Find-BasePython {
    $candidates = @(
        foreach ($launcher in Get-Command py.exe -CommandType Application -All -ErrorAction SilentlyContinue) {
            foreach ($version in @('-3.12', '-3.13', '-3.14', '-3')) {
                @{ Path = $launcher.Source; Flags = @($version) }
            }
        }
        foreach ($python in Get-Command python.exe, python3.exe -CommandType Application -All -ErrorAction SilentlyContinue) {
            if ($python.Source -notlike '*\Microsoft\WindowsApps\*') {
                @{ Path = $python.Source; Flags = @() }
            }
        }
        if ($env:LOCALAPPDATA) {
            $userPython = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python312\python.exe'
            if (Test-Path -LiteralPath $userPython -PathType Leaf) {
                @{ Path = $userPython; Flags = @() }
            }
        }
    )
    foreach ($candidate in $candidates) {
        if (Test-Python $candidate.Path ($candidate.Flags + @('-I', '-c', $runtimeCheck))) {
            return $candidate
        }
    }
}

function Restore-Python {
    $python = Find-BasePython
    if ($python) { return $python }

    $winget = Get-Command winget.exe -CommandType Application -ErrorAction SilentlyContinue
    if (-not $Check -and $winget) {
        $answer = Read-Host 'ต้องการ Python 3.12 ขึ้นไปแบบ 64 บิต ติดตั้ง Python 3.12 ผ่าน WinGet หรือไม่ [y/N]'
        if ($answer -match '^(y|yes)$') {
            & $winget.Source install --id Python.Python.3.12 --exact --source winget --scope user | Out-Host
            if ($LASTEXITCODE -eq 0) {
                $python = Find-BasePython
                if ($python) { return $python }
            }
        }
    }
    throw 'ติดตั้ง Python 3.12 ขึ้นไปแบบ 64 บิต จาก https://www.python.org/downloads/windows/ แล้วเปิด Start Fairy.cmd ใหม่'
}

function Test-Environment {
    $config = Join-Path $environment 'pyvenv.cfg'
    if (-not (Test-Path -LiteralPath $config -PathType Leaf) -or
        -not (Test-Path -LiteralPath $windowPython -PathType Leaf)) {
        return $false
    }

    $marker = Join-Path $environment 'fairy-checkout.txt'
    if (Test-Path -LiteralPath $marker -PathType Leaf) {
        if ((Get-Content -LiteralPath $marker -Raw).Trim() -ne $project) { return $false }
    } else {
        # Older CPython-created environments record the original location in this field.
        $command = Select-String -LiteralPath $config -Pattern '^command\s*=' | Select-Object -First 1
        if ($command -and -not ($command.Line.EndsWith(" $environment", 'OrdinalIgnoreCase') -or
                $command.Line.EndsWith((' "' + $environment + '"'), 'OrdinalIgnoreCase'))) {
            return $false
        }
    }
    return Test-Python $consolePython @('-I', '-c', $runtimeCheck)
}

function Invoke-Python($Executable, [string[]]$Arguments, $Failure) {
    & $Executable @Arguments
    if ($LASTEXITCODE -ne 0) { throw $Failure }
}

$mutex = $null
$acquired = $false
try {
    Set-Location -LiteralPath $project
    if (-not (Test-Path -LiteralPath (Join-Path $project 'pyproject.toml') -PathType Leaf) -or
        -not (Test-Path -LiteralPath (Join-Path $project 'fairy\__main__.py') -PathType Leaf)) {
        throw 'เปิด Start Fairy.cmd จากโฟลเดอร์โปรเจกต์ที่คัดลอกมาครบ'
    }

    $hash = [Security.Cryptography.SHA256]::Create()
    try {
        $key = [BitConverter]::ToString($hash.ComputeHash([Text.Encoding]::UTF8.GetBytes($project.ToUpperInvariant())))
    } finally {
        $hash.Dispose()
    }
    $mutex = [Threading.Mutex]::new($false, "Local\FairyAI-Setup-$key")
    try {
        $acquired = $mutex.WaitOne(0)
    } catch [Threading.AbandonedMutexException] {
        $acquired = $true
    }
    if (-not $acquired) { throw 'Fairy AI กำลังเตรียมโปรแกรมอยู่ในหน้าต่างอื่น' }

    $created = -not (Test-Environment)
    if ($created) {
        $python = Restore-Python
        if (Test-Path -LiteralPath $environment) {
            $backup = '.venv.previous-' + [guid]::NewGuid().ToString('N').Substring(0, 8)
            Rename-Item -LiteralPath $environment -NewName $backup
            Write-Host "เก็บสภาพแวดล้อมเดิมไว้ใน $backup"
        }
        Write-Host 'กำลังสร้างสภาพแวดล้อม Python สำหรับ Fairy AI…'
        Invoke-Python $python.Path ($python.Flags + @('-I', '-X', 'utf8', '-m', 'venv', $environment)) `
            'สร้าง .venv ไม่สำเร็จ ตรวจสิทธิ์การเขียนโฟลเดอร์โปรเจกต์แล้วลองใหม่'
    }

    $needsInstall = $created -or -not (Test-Python $consolePython @('-I', '-c', 'import httpx, numpy, PIL, uiautomation; import PySide6.QtWidgets'))
    if ($needsInstall) {
        Write-Host 'กำลังติดตั้งส่วนประกอบของ Fairy AI ครั้งแรก…'
        if (-not (Test-Python $consolePython @('-I', '-X', 'utf8', '-m', 'pip', '--version'))) {
            Invoke-Python $consolePython @('-s', '-P', '-X', 'utf8', '-m', 'ensurepip') 'ติดตั้ง pip ไม่สำเร็จ'
        }
        $install = @('-I', '-X', 'utf8', '-m', 'pip', '--disable-pip-version-check', 'install', '-e', '.')
        if (Test-Path -LiteralPath (Join-Path $project 'constraints.txt') -PathType Leaf) {
            $install += @('-c', 'constraints.txt')
        }
        Invoke-Python $consolePython $install `
            'ติดตั้งส่วนประกอบไม่สำเร็จ ตรวจข้อความด้านบนและการเชื่อมต่ออินเทอร์เน็ตแล้วเปิดใหม่'
    }
    if ($Check -or $needsInstall) {
        Invoke-Python $consolePython @('-E', '-X', 'utf8', '-c', 'import fairy.__main__') 'ตรวจการนำเข้า Fairy AI ไม่สำเร็จ'
    }
    $marker = Join-Path $environment 'fairy-checkout.txt'
    if (-not (Test-Path -LiteralPath $marker -PathType Leaf)) {
        Set-Content -LiteralPath $marker -Value $project -Encoding UTF8
    }

    if ($Check) {
        Write-Host 'Fairy AI environment OK'
    } else {
        $launch = [Diagnostics.ProcessStartInfo]::new($windowPython, '-E -m fairy')
        $launch.WorkingDirectory = $project
        $launch.UseShellExecute = $false
        $launch.CreateNoWindow = $true
        [Diagnostics.Process]::Start($launch).Dispose()
    }
} catch {
    [Console]::Error.WriteLine($_.Exception.Message)
    exit 1
} finally {
    if ($acquired) { $mutex.ReleaseMutex() }
    if ($mutex) { $mutex.Dispose() }
}
