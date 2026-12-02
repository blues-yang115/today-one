# 今日一条 · 本机生图
# 安装到：D:\ComfyUI\today_one_gen.ps1
# 仓库里的这份是副本，真正执行时用上面的路径。
#
# 调用：
#   powershell -File D:\ComfyUI\today_one_gen.ps1 -Inbox <inbox.json> -OutDir <out_dir>
#
# 收件箱路径约定（项目侧，不要写进公开页）：
#   /workspace/team/projects/今日一条/inbox/YYYY-MM-DD.json
#
# 本脚本只在生图电脑上运行。它先确认本机生图服务，再调用 D:\ComfyUI\qwen_gen.py。
# 发布脚本不要自己去连生图服务。
#
# qwen_gen.py 把 --out 当作输出目录。把 --out 指到 cover.png 时，该路径会变成目录，
# Test-Path 仍为真，随后 Image.open 对目录报 PermissionError。同一次出图的文件
# 实际落在 ComfyUI 输出目录，名字像 Qwen21_20260922_.png。
# 这里把 --out 指到 OutDir\.qwen-out，再只接受普通图片文件，写成 cover.webp 或 cover.jpg。
#
# 本脚本写出的失败码：
#   SERVICE_NOT_READY   服务在 ReadyTimeoutSec（默认 90）秒内没有就绪
#   GENERATION_ERROR    缺少提示词、程序报错，或没有得到图片
#   GENERATION_TIMEOUT  从开始出图算起超过 GenerateTimeoutSec（默认 1800）秒
# 另外两个失败码由发布脚本写出，不在这里判断：
#   MACHINE_UNREACHABLE 电脑离线，发布脚本不会调用本脚本
#   SYNC_FAILED         图片或状态没有取回

[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$Inbox,
    [Parameter(Mandatory = $true)][string]$OutDir,
    [string]$QwenGen = "D:\ComfyUI\qwen_gen.py",
    [string]$StatsUrl = "http://127.0.0.1:8188/system_stats",
    [int]$ReadyTimeoutSec = 90,
    [int]$GenerateTimeoutSec = 1800,
    [string]$Python = "",
    [string]$ComfyOutput = ""
)

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

$script:WroteStatus = $false
$script:DateValue = $null
$script:StatusPath = Join-Path $OutDir "status.json"
$script:QwenOut = Join-Path $OutDir ".qwen-out"

function Escape-JsonText([string]$Value) {
    if ($null -eq $Value) { return "" }
    $builder = New-Object System.Text.StringBuilder
    foreach ($ch in $Value.ToCharArray()) {
        $code = [int]$ch
        switch ($ch) {
            '"' { [void]$builder.Append('\"') }
            '\' { [void]$builder.Append('\\') }
            "`n" { [void]$builder.Append('\n') }
            "`r" { [void]$builder.Append('\r') }
            "`t" { [void]$builder.Append('\t') }
            default {
                if ($code -lt 32) {
                    [void]$builder.Append('\u')
                    [void]$builder.Append(("{0:x4}" -f $code))
                } else {
                    [void]$builder.Append($ch)
                }
            }
        }
    }
    return $builder.ToString()
}

function Format-JsonString($Value) {
    if ($null -eq $Value) { return "null" }
    $text = [string]$Value
    if ($text.Length -eq 0) { return "null" }
    return '"' + (Escape-JsonText $text) + '"'
}

function Format-JsonNumber($Value) {
    if ($null -eq $Value) { return "null" }
    return ([int]$Value).ToString([System.Globalization.CultureInfo]::InvariantCulture)
}

function Format-JsonBool([bool]$Value) {
    if ($Value) { return "true" }
    return "false"
}

function Limit-Text([string]$Value, [int]$Max = 2000) {
    if ($null -eq $Value) { return $null }
    $text = $Value.Trim()
    if ($text.Length -eq 0) { return $null }
    if ($text.Length -le $Max) { return $text }
    return $text.Substring(0, $Max)
}

function Save-RunStatus {
    param(
        [bool]$Ok,
        [string]$ImageFile,
        $Elapsed,
        $Seed,
        [string]$Code,
        [string]$Detail,
        [string]$Date
    )
    $json = @"
{
  "date": $(Format-JsonString $Date),
  "ok": $(Format-JsonBool $Ok),
  "image_file": $(Format-JsonString $ImageFile),
  "elapsed_seconds": $(Format-JsonNumber $Elapsed),
  "seed": $(Format-JsonNumber $Seed),
  "error_code": $(Format-JsonString $Code),
  "error_detail": $(Format-JsonString (Limit-Text $Detail))
}
"@
    $utf8 = New-Object System.Text.UTF8Encoding $false
    [System.IO.File]::WriteAllText($script:StatusPath, ($json.Trim() + "`n"), $utf8)
    $script:WroteStatus = $true
}

function Resolve-PythonExe([string]$Preferred) {
    if ($Preferred) { return $Preferred }
    $embedded = "D:\ComfyUI\python_embeded\python.exe"
    if (Test-Path -LiteralPath $embedded) { return $embedded }
    $cmd = Get-Command python -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    $py = Get-Command py -ErrorAction SilentlyContinue
    if ($py) { return $py.Source }
    return "python"
}

function Quote-WinArg([string]$Value) {
    if ($null -eq $Value) { return '""' }
    if ($Value -notmatch '[\s"]') { return $Value }
    $builder = New-Object System.Text.StringBuilder
    [void]$builder.Append('"')
    $slashes = 0
    foreach ($ch in $Value.ToCharArray()) {
        if ($ch -eq '\') {
            $slashes++
            continue
        }
        if ($ch -eq '"') {
            [void]$builder.Append('\', (($slashes * 2) + 1))
            [void]$builder.Append('"')
            $slashes = 0
            continue
        }
        if ($slashes -gt 0) {
            [void]$builder.Append('\', $slashes)
            $slashes = 0
        }
        [void]$builder.Append($ch)
    }
    if ($slashes -gt 0) {
        [void]$builder.Append('\', ($slashes * 2))
    }
    [void]$builder.Append('"')
    return $builder.ToString()
}

function Remove-TempFiles {
    param([string[]]$Paths)
    foreach ($path in $Paths) {
        if ($path -and (Test-Path -LiteralPath $path)) {
            Remove-Item -LiteralPath $path -Force -ErrorAction SilentlyContinue
        }
    }
}

function Read-Seed([string]$Text) {
    if ([string]::IsNullOrEmpty($Text)) { return $null }
    $match = [regex]::Match($Text, '(?i)\bseed\b[^0-9]{0,16}(\d+)')
    if ($match.Success) { return [int]$match.Groups[1].Value }
    return $null
}

function Test-ImageFile([string]$Path) {
    if ([string]::IsNullOrWhiteSpace($Path)) { return $false }
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) { return $false }
    $info = $null
    try {
        $info = Get-Item -LiteralPath $Path -Force -ErrorAction Stop
    } catch {
        return $false
    }
    if ($null -eq $info -or $info.PSIsContainer) { return $false }
    if ($info.Length -lt 24) { return $false }
    $ext = $info.Extension.ToLowerInvariant()
    if ($ext -ne ".png" -and $ext -ne ".jpg" -and $ext -ne ".jpeg" -and $ext -ne ".webp") {
        return $false
    }
    $stream = $null
    $read = 0
    $buf = New-Object byte[] 16
    try {
        $stream = [System.IO.File]::Open($Path, [System.IO.FileMode]::Open, [System.IO.FileAccess]::Read, [System.IO.FileShare]::ReadWrite)
        $read = $stream.Read($buf, 0, 16)
    } catch {
        return $false
    } finally {
        if ($null -ne $stream) { $stream.Dispose() }
    }
    if ($read -lt 12) { return $false }
    $isPng = ($buf[0] -eq 137 -and $buf[1] -eq 80 -and $buf[2] -eq 78 -and $buf[3] -eq 71)
    $isJpg = ($buf[0] -eq 255 -and $buf[1] -eq 216)
    $isWebp = ($buf[0] -eq 82 -and $buf[1] -eq 73 -and $buf[2] -eq 70 -and $buf[3] -eq 70 -and $buf[8] -eq 87 -and $buf[9] -eq 69 -and $buf[10] -eq 66 -and $buf[11] -eq 80)
    return ($isPng -or $isJpg -or $isWebp)
}

function Add-RecentImages {
    param(
        $List,
        [string]$Root,
        [datetime]$NotBeforeUtc
    )
    if ([string]::IsNullOrWhiteSpace($Root)) { return }
    # 缺少的盘符在 PowerShell 里会抛错，不能当成“目录不存在”。
    $rootItem = $null
    try {
        if (-not (Test-Path -LiteralPath $Root -ErrorAction Stop)) { return }
        $rootItem = Get-Item -LiteralPath $Root -Force -ErrorAction Stop
    } catch {
        return
    }
    if ($null -eq $rootItem) { return }
    $files = @()
    if ($rootItem.PSIsContainer) {
        $files = @(Get-ChildItem -LiteralPath $rootItem.FullName -Recurse -Force -File -ErrorAction SilentlyContinue)
    } else {
        $files = @($rootItem)
    }
    foreach ($file in $files) {
        if ($null -eq $file -or $file.PSIsContainer) { continue }
        if ($file.LastWriteTimeUtc -lt $NotBeforeUtc) { continue }
        if (Test-ImageFile $file.FullName) {
            [void]$List.Add($file)
        }
    }
}

function Select-NewestPath {
    param(
        $Files,
        [switch]$PreferQwen21
    )
    $pool = New-Object System.Collections.Generic.List[System.IO.FileInfo]
    if ($PreferQwen21) {
        foreach ($file in $Files) {
            if ($file -isnot [System.IO.FileInfo]) { continue }
            if ($file.Name.StartsWith("Qwen21")) {
                [void]$pool.Add($file)
            }
        }
    }
    if ($pool.Count -eq 0) {
        foreach ($file in $Files) {
            if ($file -is [System.IO.FileInfo]) { [void]$pool.Add($file) }
        }
    }
    $best = $null
    foreach ($file in $pool) {
        if ($null -eq $best -or $file.LastWriteTimeUtc -gt $best.LastWriteTimeUtc) {
            $best = $file
        }
    }
    if ($null -eq $best) { return "" }
    return [string]$best.FullName
}

function Remove-CoverPngDirectories([string]$Root) {
    if ([string]::IsNullOrWhiteSpace($Root)) { return }
    if (-not (Test-Path -LiteralPath $Root)) { return }
    $direct = Join-Path $Root "cover.png"
    $nested = @()
    if (Test-Path -LiteralPath $Root -PathType Container) {
        $nested = @(Get-ChildItem -LiteralPath $Root -Recurse -Force -Directory -ErrorAction SilentlyContinue | Where-Object { $_.Name -eq "cover.png" })
    }
    $ordered = @($nested | Sort-Object { $_.FullName.Length } -Descending)
    foreach ($dir in $ordered) {
        if ($null -eq $dir) { continue }
        if (Test-Path -LiteralPath $dir.FullName -PathType Container) {
            Remove-Item -LiteralPath $dir.FullName -Recurse -Force -ErrorAction SilentlyContinue
        }
    }
    if (Test-Path -LiteralPath $direct -PathType Container) {
        Remove-Item -LiteralPath $direct -Recurse -Force -ErrorAction SilentlyContinue
    }
}

function Invoke-Native {
    param(
        [string]$FileName,
        [string[]]$Arguments,
        [string]$WorkDir,
        [string]$StdoutPath,
        [string]$StderrPath,
        [int]$TimeoutMs
    )
    # Windows PowerShell 5.1 wants one already-quoted argument string.
    # PowerShell 7 passes an array through as separate arguments.
    # -WindowStyle exists on Windows only.
    $startParams = @{
        FilePath = $FileName
        WorkingDirectory = $WorkDir
        PassThru = $true
        RedirectStandardOutput = $StdoutPath
        RedirectStandardError = $StderrPath
    }
    if ($PSVersionTable.PSVersion.Major -ge 6) {
        $startParams.ArgumentList = $Arguments
    } else {
        $startParams.ArgumentList = ($Arguments | ForEach-Object { Quote-WinArg $_ }) -join " "
    }
    if (-not $PSVersionTable.Platform -or $PSVersionTable.Platform -eq "Win32NT") {
        $startParams.WindowStyle = "Hidden"
    }
    $proc = Start-Process @startParams
    $exited = $proc.WaitForExit($TimeoutMs)
    if (-not $exited) {
        try { $proc.Kill() } catch {}
        try { $proc.WaitForExit() } catch {}
        return $null
    }
    try { $proc.WaitForExit() } catch {}
    return [int]$proc.ExitCode
}

New-Item -ItemType Directory -Force -Path $OutDir | Out-Null

$promptPath = Join-Path $OutDir ".image_prompt.txt"
$launcherPath = Join-Path $OutDir ".run_qwen.py"
$convertPath = Join-Path $OutDir ".convert_cover.py"
$stdoutPath = Join-Path $OutDir ".gen.stdout.txt"
$stderrPath = Join-Path $OutDir ".gen.stderr.txt"
$convertOut = Join-Path $OutDir ".convert.stdout.txt"
$convertErr = Join-Path $OutDir ".convert.stderr.txt"
$tempPaths = @($promptPath, $launcherPath, $convertPath, $stdoutPath, $stderrPath, $convertOut, $convertErr)

try {
    if (-not (Test-Path -LiteralPath $Inbox)) {
        Save-RunStatus -Ok $false -ImageFile $null -Elapsed 0 -Seed $null -Code "GENERATION_ERROR" -Detail "找不到收件箱文件" -Date $null
        exit 3
    }

    $raw = [System.IO.File]::ReadAllText($Inbox)
    $inboxObj = $raw | ConvertFrom-Json
    $script:DateValue = [string]$inboxObj.date
    if ($script:DateValue -notmatch '^\d{4}-\d{2}-\d{2}$') {
        Save-RunStatus -Ok $false -ImageFile $null -Elapsed 0 -Seed $null -Code "GENERATION_ERROR" -Detail "收件箱缺少日期" -Date $null
        exit 3
    }
    $prompt = [string]$inboxObj.image_prompt
    if ([string]::IsNullOrWhiteSpace($prompt)) {
        Save-RunStatus -Ok $false -ImageFile $null -Elapsed 0 -Seed $null -Code "GENERATION_ERROR" -Detail "缺少提示词" -Date $script:DateValue
        exit 3
    }
    if (-not (Test-Path -LiteralPath $QwenGen)) {
        Save-RunStatus -Ok $false -ImageFile $null -Elapsed 0 -Seed $null -Code "GENERATION_ERROR" -Detail ("找不到生图程序 " + $QwenGen) -Date $script:DateValue
        exit 3
    }

    $readySw = [System.Diagnostics.Stopwatch]::StartNew()
    $ready = $false
    while ($readySw.Elapsed.TotalSeconds -lt $ReadyTimeoutSec) {
        $remain = $ReadyTimeoutSec - $readySw.Elapsed.TotalSeconds
        if ($remain -le 0) { break }
        $reqTimeout = [Math]::Max(1, [Math]::Min(5, [int][Math]::Floor($remain)))
        try {
            $resp = Invoke-WebRequest -Uri $StatsUrl -UseBasicParsing -TimeoutSec $reqTimeout
            if ($resp.StatusCode -ge 200 -and $resp.StatusCode -lt 300) {
                $ready = $true
                break
            }
        } catch {
            # 服务还没起来，继续等到时限。
        }
        $remain = $ReadyTimeoutSec - $readySw.Elapsed.TotalSeconds
        if ($remain -le 0) { break }
        Start-Sleep -Milliseconds ([int]([Math]::Min(2.0, $remain) * 1000))
    }
    if (-not $ready) {
        $waited = [int][Math]::Round($readySw.Elapsed.TotalSeconds)
        if ($waited -lt 1) { $waited = $ReadyTimeoutSec }
        Save-RunStatus -Ok $false -ImageFile $null -Elapsed $waited -Seed $null -Code "SERVICE_NOT_READY" -Detail "生图服务在时限内未就绪" -Date $script:DateValue
        exit 2
    }

    $pythonExe = Resolve-PythonExe $Python
    $utf8 = New-Object System.Text.UTF8Encoding $false
    [System.IO.File]::WriteAllText($promptPath, $prompt, $utf8)
    $launcher = @'
import subprocess
import sys

prompt = open(sys.argv[1], "r", encoding="utf-8").read()
command = [sys.executable, sys.argv[2], prompt, "--size", "1024x1024", "--steps", "25", "--out", sys.argv[3]]
raise SystemExit(subprocess.call(command))
'@
    [System.IO.File]::WriteAllText($launcherPath, $launcher.Replace("`r`n", "`n"), $utf8)

    # --out 必须是目录。cover.png 这个名字留给压缩结果之前的清理，不能再交给生图程序。
    Remove-CoverPngDirectories $OutDir
    if (Test-Path -LiteralPath $script:QwenOut) {
        Remove-Item -LiteralPath $script:QwenOut -Recurse -Force -ErrorAction SilentlyContinue
    }
    New-Item -ItemType Directory -Force -Path $script:QwenOut | Out-Null
    $genSw = [System.Diagnostics.Stopwatch]::StartNew()
    $notBefore = [datetime]::UtcNow.AddSeconds(-3)
    $exitCode = Invoke-Native -FileName $pythonExe -Arguments @($launcherPath, $promptPath, $QwenGen, $script:QwenOut) -WorkDir $OutDir -StdoutPath $stdoutPath -StderrPath $stderrPath -TimeoutMs ($GenerateTimeoutSec * 1000)
    $elapsed = [int][Math]::Round($genSw.Elapsed.TotalSeconds)
    if ($null -eq $exitCode) {
        Save-RunStatus -Ok $false -ImageFile $null -Elapsed $GenerateTimeoutSec -Seed $null -Code "GENERATION_TIMEOUT" -Detail "出图超过时限" -Date $script:DateValue
        exit 4
    }

    $stdoutText = ""
    $stderrText = ""
    if (Test-Path -LiteralPath $stdoutPath) { $stdoutText = [System.IO.File]::ReadAllText($stdoutPath) }
    if (Test-Path -LiteralPath $stderrPath) { $stderrText = [System.IO.File]::ReadAllText($stderrPath) }
    $seed = Read-Seed ($stdoutText + "`n" + $stderrText)

    $source = ""
    if ($exitCode -eq 0) {
        $localImages = New-Object System.Collections.Generic.List[System.IO.FileInfo]
        Add-RecentImages -List $localImages -Root $OutDir -NotBeforeUtc $notBefore
        $source = Select-NewestPath -Files $localImages
        if ([string]::IsNullOrWhiteSpace($source)) {
            $fromComfy = New-Object System.Collections.Generic.List[System.IO.FileInfo]
            $comfyRoots = New-Object System.Collections.Generic.List[string]
            if (-not [string]::IsNullOrWhiteSpace($ComfyOutput)) {
                [void]$comfyRoots.Add($ComfyOutput)
            }
            $qwenDir = Split-Path -Parent $QwenGen
            if (-not [string]::IsNullOrWhiteSpace($qwenDir)) {
                [void]$comfyRoots.Add((Join-Path $qwenDir "output"))
                [void]$comfyRoots.Add((Join-Path (Join-Path $qwenDir "ComfyUI") "output"))
            }
            [void]$comfyRoots.Add("D:\ComfyUI\output")
            [void]$comfyRoots.Add("D:\ComfyUI\ComfyUI\output")
            $seenRoots = @{}
            foreach ($root in $comfyRoots) {
                if ([string]::IsNullOrWhiteSpace($root)) { continue }
                $key = $root.ToLowerInvariant()
                if ($seenRoots.ContainsKey($key)) { continue }
                $seenRoots[$key] = $true
                Add-RecentImages -List $fromComfy -Root $root -NotBeforeUtc $notBefore
            }
            $source = Select-NewestPath -Files $fromComfy -PreferQwen21
        }
    }

    if ($exitCode -ne 0 -or [string]::IsNullOrWhiteSpace($source) -or -not (Test-ImageFile $source)) {
        $detail = $null
        if ($exitCode -ne 0) {
            $detail = $stderrText
            if ([string]::IsNullOrWhiteSpace($detail)) { $detail = $stdoutText }
            if ([string]::IsNullOrWhiteSpace($detail)) { $detail = "生图程序退出码 $exitCode" }
        } else {
            $coverDir = Join-Path $OutDir "cover.png"
            if (Test-Path -LiteralPath $coverDir -PathType Container) {
                $detail = "生图结果是目录而不是图片文件"
            } else {
                $detail = "生图程序没有写出可用的图片文件"
            }
        }
        Save-RunStatus -Ok $false -ImageFile $null -Elapsed $elapsed -Seed $seed -Code "GENERATION_ERROR" -Detail $detail -Date $script:DateValue
        exit 3
    }

    $ext = [System.IO.Path]::GetExtension($source)
    if ([string]::IsNullOrWhiteSpace($ext)) { $ext = ".png" }
    $sourceCopy = Join-Path $OutDir (".source-cover" + $ext)
    if (Test-Path -LiteralPath $sourceCopy) {
        Remove-Item -LiteralPath $sourceCopy -Force -ErrorAction SilentlyContinue
    }
    [System.IO.File]::Copy($source, $sourceCopy, $true)
    $tempPaths += $sourceCopy
    if (-not (Test-ImageFile $sourceCopy)) {
        Save-RunStatus -Ok $false -ImageFile $null -Elapsed $elapsed -Seed $seed -Code "GENERATION_ERROR" -Detail "生图结果不是图片文件" -Date $script:DateValue
        exit 3
    }
    # 图片已经复制成普通文件。删掉 cover.png 目录，避免压缩步骤再去打开它。
    Remove-CoverPngDirectories $OutDir

    $webpPath = Join-Path $OutDir "cover.webp"
    $jpgPath = Join-Path $OutDir "cover.jpg"
    $converter = @'
import os
import sys
from PIL import Image

src, webp_path, jpg_path = sys.argv[1:4]
if not os.path.isfile(src):
    sys.stderr.write("source is not a regular image file\n")
    raise SystemExit(2)
image = Image.open(src).convert("RGB")
image.thumbnail((1024, 1024))
try:
    image.save(webp_path, "WEBP", quality=90, method=6)
    print("FORMAT=webp")
except Exception:
    image.save(jpg_path, "JPEG", quality=92, optimize=True)
    print("FORMAT=jpeg")
'@
    [System.IO.File]::WriteAllText($convertPath, $converter.Replace("`r`n", "`n"), $utf8)
    $convertCode = Invoke-Native -FileName $pythonExe -Arguments @($convertPath, $sourceCopy, $webpPath, $jpgPath) -WorkDir $OutDir -StdoutPath $convertOut -StderrPath $convertErr -TimeoutMs 120000

    $imageName = $null
    if ((Test-Path -LiteralPath $webpPath -PathType Leaf) -and (Test-ImageFile $webpPath)) {
        $imageName = "cover.webp"
    } elseif ((Test-Path -LiteralPath $jpgPath -PathType Leaf) -and (Test-ImageFile $jpgPath)) {
        $imageName = "cover.jpg"
    } else {
        $ffmpeg = Get-Command ffmpeg -ErrorAction SilentlyContinue
        if ($ffmpeg) {
            & $ffmpeg.Source -y -i $sourceCopy -vf "scale='min(1024,iw)':-2" -c:v libwebp -quality 90 $webpPath
            if ((Test-Path -LiteralPath $webpPath -PathType Leaf) -and (Test-ImageFile $webpPath)) {
                $imageName = "cover.webp"
            } else {
                & $ffmpeg.Source -y -i $sourceCopy -vf "scale='min(1024,iw)':-2" -q:v 2 $jpgPath
                if ((Test-Path -LiteralPath $jpgPath -PathType Leaf) -and (Test-ImageFile $jpgPath)) {
                    $imageName = "cover.jpg"
                }
            }
        }
    }
    if (-not $imageName) {
        $convertDetail = ""
        if (Test-Path -LiteralPath $convertErr) { $convertDetail = [System.IO.File]::ReadAllText($convertErr) }
        if ([string]::IsNullOrWhiteSpace($convertDetail) -and $null -ne $convertCode) {
            $convertDetail = "图片压缩失败，退出码 $convertCode"
        }
        if ([string]::IsNullOrWhiteSpace($convertDetail)) { $convertDetail = "图片压缩失败" }
        Save-RunStatus -Ok $false -ImageFile $null -Elapsed $elapsed -Seed $seed -Code "GENERATION_ERROR" -Detail $convertDetail -Date $script:DateValue
        exit 3
    }

    Save-RunStatus -Ok $true -ImageFile $imageName -Elapsed $elapsed -Seed $seed -Code $null -Detail $null -Date $script:DateValue
    exit 0
} catch {
    if (-not $script:WroteStatus) {
        $message = $_.Exception.Message
        if ([string]::IsNullOrWhiteSpace($message)) { $message = "生图脚本失败" }
        Save-RunStatus -Ok $false -ImageFile $null -Elapsed 0 -Seed $null -Code "GENERATION_ERROR" -Detail $message -Date $script:DateValue
    }
    exit 1
} finally {
    Remove-TempFiles $tempPaths
    Remove-CoverPngDirectories $OutDir
    if ($script:QwenOut -and (Test-Path -LiteralPath $script:QwenOut)) {
        Remove-Item -LiteralPath $script:QwenOut -Recurse -Force -ErrorAction SilentlyContinue
    }
}
