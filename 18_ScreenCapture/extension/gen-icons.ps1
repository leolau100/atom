Add-Type -AssemblyName System.Drawing

function Add-RoundRect($path,$x,$y,$w,$h,$r){
  if($r*2 -gt $w){$r=[int]($w/2)}
  if($r*2 -gt $h){$r=[int]($h/2)}
  $d=$r*2
  $path.AddArc($x,$y,$d,$d,180,90)
  $path.AddArc($x+$w-$d,$y,$d,$d,270,90)
  $path.AddArc($x+$w-$d,$y+$h-$d,$d,$d,0,90)
  $path.AddArc($x,$y+$h-$d,$d,$d,90,90)
  $path.CloseFigure()
}

function New-Icon([int]$size, [string]$path) {
  $bmp = New-Object System.Drawing.Bitmap($size,$size)
  $g = [System.Drawing.Graphics]::FromImage($bmp)
  $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
  $g.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
  $g.PixelOffsetMode = [System.Drawing.Drawing2D.PixelOffsetMode]::HighQuality
  $g.Clear([System.Drawing.Color]::Transparent)

  $rect = New-Object System.Drawing.Rectangle(0,0,$size,$size)
  $c1 = [System.Drawing.Color]::FromArgb(255,59,130,246)
  $c2 = [System.Drawing.Color]::FromArgb(255,109,92,231)
  $brush = New-Object System.Drawing.Drawing2D.LinearGradientBrush($rect,$c1,$c2,45)
  if ($size -ge 32) {
    $radius = [int]($size * 0.22); $d=$radius*2
    $gp = New-Object System.Drawing.Drawing2D.GraphicsPath
    $gp.AddArc(0,0,$d,$d,180,90)
    $gp.AddArc($size-$d,0,$d,$d,270,90)
    $gp.AddArc($size-$d,$size-$d,$d,$d,0,90)
    $gp.AddArc(0,$size-$d,$d,$d,90,90)
    $gp.CloseFigure()
    $g.FillPath($brush,$gp); $gp.Dispose()
  } else {
    $g.FillRectangle($brush,0,0,$size,$size)
  }
  $brush.Dispose()

  $W=$size
  $white=[System.Drawing.Color]::White
  $wb=New-Object System.Drawing.SolidBrush($white)
  $bw=[int]($W*0.62); $bh=[int]($W*0.44)
  $bx=[int](($W-$bw)/2); $by=[int]($W*0.34)
  $vw=[int]($W*0.26); $vh=[int]($W*0.11)
  $vx=[int]($W*0.30); $vy=[int]($by-$vh+[int]($W*0.03))
  $gb=New-Object System.Drawing.Drawing2D.GraphicsPath
  Add-RoundRect $gb $vx $vy $vw $vh ([int]($W*0.05)); $g.FillPath($wb,$gb); $gb.Dispose()
  $gp2=New-Object System.Drawing.Drawing2D.GraphicsPath
  Add-RoundRect $gp2 $bx $by $bw $bh ([int]($W*0.09)); $g.FillPath($wb,$gp2); $gp2.Dispose()
  $ld=[int]($W*0.30); $lcx=[int]($W/2); $lcy=[int]($by+$bh/2)
  $lb=New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255,55,103,232))
  $g.FillEllipse($lb,($lcx-[int]($ld/2)),($lcy-[int]($ld/2)),$ld,$ld)
  $id=[int]($ld*0.44)
  $g.FillEllipse($wb,($lcx-[int]($id/2)),($lcy-[int]($id/2)),$id,$id)
  $fd=[int]([Math]::Max(2,$W*0.07))
  $g.FillEllipse($lb,($bx+$bw-[int]($W*0.14)),($by+[int]($W*0.08)),$fd,$fd)
  $lb.Dispose(); $wb.Dispose(); $g.Dispose()
  $bmp.Save($path,[System.Drawing.Imaging.ImageFormat]::Png)
  $bmp.Dispose()
  Write-Output ("generated {0}x{0} -> {1}" -f $size,$path)
}

$dir = Join-Path $PSScriptRoot 'icons'
if (-not (Test-Path $dir)) { New-Item -ItemType Directory -Path $dir | Out-Null }
foreach ($s in 16,32,48,128) { New-Icon $s (Join-Path $dir "icon$s.png") }
Write-Output "done."
