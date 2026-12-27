Add-Type -AssemblyName System.Drawing
Set-Location $PSScriptRoot
$bitmap = [Drawing.Bitmap]::new(128,128)
$graphics = [Drawing.Graphics]::FromImage($bitmap)
$graphics.SmoothingMode = 'AntiAlias'
function Draw-RecordCircle([string]$color, [int]$margin) {
    $brush = [Drawing.SolidBrush]::new([Drawing.ColorTranslator]::FromHtml($color))
    $graphics.FillEllipse($brush,$margin,$margin,128-2*$margin,128-2*$margin)
    $brush.Dispose()
}
Draw-RecordCircle '#24252a' 2
foreach ($i in 10,18,26,34) {
    Draw-RecordCircle '#43454c' $i
    Draw-RecordCircle '#24252a' ($i+2)
}
Draw-RecordCircle '#e44738' 38
Draw-RecordCircle '#ffffff' 58
$icon = [Drawing.Icon]::FromHandle($bitmap.GetHicon())
$stream = [IO.File]::Create((Join-Path $PSScriptRoot 'PlayerK.ico'))
$icon.Save($stream)
$stream.Close()
$graphics.Dispose()
$bitmap.Dispose()
& "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /target:winexe /out:PlayerK.exe /win32icon:PlayerK.ico /reference:System.Windows.Forms.dll Launcher.cs
