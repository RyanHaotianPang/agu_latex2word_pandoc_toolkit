# AGU LaTeX to Word Toolkit

Small Pandoc-based helpers for converting AGU `agujournal2019` and `agutexSI2019` LaTeX manuscripts to Word `.docx`.

This repository is intended for local manuscript-format conversion only. It is not an AGU official tool and it does not replace journal submission checks.

## What It Does

- Converts an AGU main manuscript `.tex` file to `.docx`.
- Converts an AGU supporting information `.tex` file to `.docx`.
- Keeps figure captions while omitting image bodies from Word output.
- Converts AGU-style `\cite{}` and `\citeA{}` to Pandoc/citeproc citations.
- Uses a BibTeX `.bib` file for references.
- Forces Word fonts to Times New Roman.
- For the main manuscript only, optionally applies double spacing and Word line numbers.
- For supporting information, keeps ordinary spacing by default and preserves basic `Text S`, `Table S`, `Figure S`, and equation numbering.

## Requirements

- Windows PowerShell
- Conda with Python available
- Pandoc available on `PATH`
- A BibTeX bibliography file
- Optional CSL file, for example an AGU, APA, or author-date CSL

The scripts use this Windows conda activation pattern:

```powershell
& 'D:\anaconda\shell\condabin\conda-hook.ps1'
conda activate base
```

If your conda installation is elsewhere, edit the conda hook path in the PowerShell scripts.

## Files

- `Convert-AGU-TexToWord.ps1`: convert a main AGU manuscript.
- `Convert-AGU-SI-TexToWord.ps1`: convert AGU supporting information.
- `scripts/prepare_agu_tex_for_pandoc.py`: prepares main-manuscript LaTeX for Pandoc.
- `scripts/prepare_agu_si_tex_for_pandoc.py`: prepares SI LaTeX for Pandoc.
- `scripts/postprocess_docx.py`: patches DOCX fonts and optional manuscript layout settings.
- `reference-times-new-roman.docx`: generic reference DOCX for Pandoc.
- `examples/`: fake example files only.

## Main Manuscript Example

```powershell
.\Convert-AGU-TexToWord.ps1 `
  -MainTex .\examples\example-agujournal.tex `
  -Bibliography .\examples\example-references.bib `
  -Output .\example-main.docx
```

The main-manuscript conversion applies Times New Roman, double spacing, Word line numbering, heading bolding, citation hyperlinks, and blank image bodies.

## Supporting Information Example

```powershell
.\Convert-AGU-SI-TexToWord.ps1 `
  -SITex .\examples\example-si.tex `
  -Bibliography .\examples\example-references.bib `
  -Output .\example-si.docx
```

The SI conversion applies Times New Roman and basic heading/font cleanup, but it does not apply double spacing or line numbering.

## Notes

- The submitted AGU `.tex` file is not modified. The scripts create a temporary Markdown file for Pandoc and delete it unless `-KeepTemp` is used.
- Equation numbering is converted to visible Word/OMML math numbering, not native Word equation cross-reference fields.
- Citations are Pandoc/citeproc hyperlinks, not EndNote fields.
- Complex custom LaTeX macros are intentionally unsupported. For best results, keep the AGU `.tex` close to the official template conventions.

