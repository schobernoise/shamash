.PHONY: install shared dev build start

WEB_PUBLIC := ../server/web/public

install:
	npm install

shared:
	rm -rf shared
	mkdir -p shared/fonts
	cp $(WEB_PUBLIC)/fonts/3270-Regular.woff $(WEB_PUBLIC)/fonts/LICENSE-3270.txt shared/fonts/
	cp $(WEB_PUBLIC)/favicon.png shared/
	cp -r $(WEB_PUBLIC)/docs shared/docs

dev: shared
	npm run dev

build: shared
	npm run build

start: build
	npm start
