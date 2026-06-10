param(
  [string]$MainTex = ".\examples\example-agujournal.tex",
  [string]$Bibliography = ".\examples\example-references.bib",
  [string]$Csl = "",
  [string]$ReferenceDoc = ".\reference-times-new-roman.docx",
  [string]$Output = ".\example-main.docx",
  [switch]$KeepTemp,
  [switch]$NoClickableCitations
)

$ErrorActionPreference = "Stop"
$Root = $PSScriptRoot

& 'D:\anaconda\shell\condabin\conda-hook.ps1'
conda activate base
$PythonExe = (Get-Command python -CommandType Application | Select-Object -First 1).Source

foreach ($name in @('MainTex', 'Bibliography', 'ReferenceDoc', 'Output')) {
  $value = Get-Variable -Name $name -ValueOnly
  if (-not [System.IO.Path]::IsPathRooted($value)) {
    Set-Variable -Name $name -Value (Join-Path $Root $value)
  }
}
if ($Csl -and -not [System.IO.Path]::IsPathRooted($Csl)) {
  $Csl = Join-Path $Root $Csl
}

if (-not (Test-Path -LiteralPath $MainTex)) { throw "MainTeX not found: $MainTex" }
if (-not (Test-Path -LiteralPath $Bibliography)) { throw "Bibliography not found: $Bibliography" }
if (-not (Test-Path -LiteralPath $ReferenceDoc)) { throw "Reference DOCX not found: $ReferenceDoc" }
if ($Csl -and -not (Test-Path -LiteralPath $Csl)) { throw "CSL not found: $Csl" }

$PrepScript = Join-Path $Root 'scripts\prepare_agu_tex_for_pandoc.py'
$PostScript = Join-Path $Root 'scripts\postprocess_docx.py'
$TempMarkdown = Join-Path $Root '_pandoc_agu_main.tmp.md'

& $PythonExe $PrepScript $MainTex $TempMarkdown

$argsList = @(
  $TempMarkdown,
  '--from', 'markdown+tex_math_dollars+tex_math_single_backslash+raw_tex',
  '--to', 'docx',
  '--resource-path', (Split-Path -Parent $MainTex),
  '--citeproc',
  '--bibliography', $Bibliography,
  '--reference-doc', $ReferenceDoc,
  '-o', $Output
)
if ($Csl) {
  $outIndex = [Array]::IndexOf($argsList, '-o')
  $argsList = @($argsList[0..($outIndex - 1)]) + @('--csl', $Csl) + @($argsList[$outIndex..($argsList.Count - 1)])
}
if (-not $NoClickableCitations) {
  $argsList = $argsList + @('-M', 'link-citations=true')
}

try {
  & pandoc @argsList
  if ($LASTEXITCODE -ne 0) { throw "Pandoc failed with exit code $LASTEXITCODE." }
} finally {
  if ((-not $KeepTemp) -and (Test-Path -LiteralPath $TempMarkdown)) {
    Remove-Item -LiteralPath $TempMarkdown -Force
  }
}

& $PythonExe $PostScript $Output --font 'Times New Roman' --double-spacing --line-numbers
Write-Host "Done: $Output"

