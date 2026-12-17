LaTeX source of the final report (two-column REVTeX 4.2, APS reprint style).

Build:   pdflatex main.tex && pdflatex main.tex      (or: latexmk -pdf main.tex)
Needs:   revtex4-2 (included in TeX Live full, MiKTeX and Overleaf; on Debian/Ubuntu: sudo apt-get install texlive-publishers),
         plus graphicx, array, tikz, listings, xurl, hyperref. No BibTeX run is needed (the bibliography is inline).

figures/ fig_results.pdf and fig_tuning_timing.pdf are generated from the run logs by
         Code/scripts/make_report_figures.py --out <this folder>/figures
         fig_board_photo.jpg is a photo of the setup; fig_demo_resnet.png and fig_ch16_terminal.png are frames of the
         two demo videos in Presentation/.
