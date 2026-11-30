[CmdletBinding()]
param (
    [Parameter(Mandatory)] [string] $GameDirectory,
    [string] $JdkDirectory
)
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$gameJar = Join-Path (Resolve-Path -LiteralPath $GameDirectory).Path 'projectzomboid.jar'
if (-not (Test-Path -LiteralPath $gameJar -PathType Leaf)) { throw 'projectzomboid.jar is missing.' }
$buddyJar = Join-Path (Split-Path -Parent $gameJar) 'ZombieBuddy.jar'
if (-not (Test-Path -LiteralPath $buddyJar -PathType Leaf)) { throw 'ZombieBuddy.jar is missing.' }
$classpath = $gameJar + [IO.Path]::PathSeparator + $buddyJar
$compiler = 'javac'
$archiver = 'jar'
if ($JdkDirectory) {
    $compiler = Join-Path $JdkDirectory 'bin/javac'
    $archiver = Join-Path $JdkDirectory 'bin/jar'
}
$classes = New-Item -ItemType Directory -Path (Join-Path $repo 'build/java/classes') -Force
$javaSource = Join-Path $repo 'src/java/aces/railroaded/AircraftRailCargo.java'
& $compiler --release 21 -g:none -encoding UTF-8 -cp $classpath -d $classes.FullName $javaSource
if ($LASTEXITCODE -ne 0) { throw 'Railroaded Java compilation failed.' }
$media = Join-Path $repo 'Contents/mods/AceProjectRailroaded/42/media/java'
New-Item -ItemType Directory -Force -Path $media | Out-Null
& $archiver --create --no-manifest --date=2020-01-01T00:00:00Z --file (Join-Path $media 'AcesRailroaded.jar') -C $classes.FullName aces/railroaded
if ($LASTEXITCODE -ne 0) { throw 'Railroaded JAR packaging failed.' }
