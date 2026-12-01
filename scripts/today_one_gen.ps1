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
    [string]$Python = ""
)

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

$script:WroteStatus = $false
$script:DateValue = $null
$script:StatusPath = Join-Path $OutDir "status.json"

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

    $pngPath = Join-Path $OutDir "cover.png"
    $genSw = [System.Diagnostics.Stopwatch]::StartNew()
    $exitCode = Invoke-Native -FileName $pythonExe -Arguments @($launcherPath, $promptPath, $QwenGen, $pngPath) -WorkDir $OutDir -StdoutPath $stdoutPath -StderrPath $stderrPath -TimeoutMs ($GenerateTimeoutSec * 1000)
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

    if ($exitCode -ne 0 -or -not (Test-Path -LiteralPath $pngPath)) {
        $detail = $stderrText
        if ([string]::IsNullOrWhiteSpace($detail)) { $detail = $stdoutText }
        if ([string]::IsNullOrWhiteSpace($detail)) { $detail = "生图程序退出码 $exitCode" }
        Save-RunStatus -Ok $false -ImageFile $null -Elapsed $elapsed -Seed $seed -Code "GENERATION_ERROR" -Detail $detail -Date $script:DateValue
        exit 3
    }

    $webpPath = Join-Path $OutDir "cover.webp"
    $jpgPath = Join-Path $OutDir "cover.jpg"
    $converter = @'
import sys
from PIL import Image

src, webp_path, jpg_path = sys.argv[1:4]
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
    $convertCode = Invoke-Native -FileName $pythonExe -Arguments @($convertPath, $pngPath, $webpPath, $jpgPath) -WorkDir $OutDir -StdoutPath $convertOut -StderrPath $convertErr -TimeoutMs 120000

    $imageName = $null
    if (Test-Path -LiteralPath $webpPath) {
        $imageName = "cover.webp"
    } elseif (Test-Path -LiteralPath $jpgPath) {
        $imageName = "cover.jpg"
    } else {
        $ffmpeg = Get-Command ffmpeg -ErrorAction SilentlyContinue
        if ($ffmpeg) {
            & $ffmpeg.Source -y -i $pngPath -vf "scale='min(1024,iw)':-2" -c:v libwebp -quality 90 $webpPath
            if (Test-Path -LiteralPath $webpPath) {
                $imageName = "cover.webp"
            } else {
                & $ffmpeg.Source -y -i $pngPath -vf "scale='min(1024,iw)':-2" -q:v 2 $jpgPath
                if (Test-Path -LiteralPath $jpgPath) { $imageName = "cover.jpg" }
            }
        }
    }
    if (-not $imageName) {
        $convertDetail = ""
        if (Test-Path -LiteralPath $convertErr) { $convertDetail = [System.IO.File]::ReadAllText($convertErr) }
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
}
