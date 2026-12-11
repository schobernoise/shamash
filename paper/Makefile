PYTHON ?= ../../core/venv/bin/python
RUN ?= run/earth

.PHONY: pdf figures clean

pdf:
	latexmk -pdf -interaction=nonstopmode -halt-on-error shamash-methoden.tex

figures:
	$(PYTHON) figures.py $(RUN)

clean:
	latexmk -C shamash-methoden.tex
	rm -f shamash-methoden.bbl shamash-methoden.run.xml
