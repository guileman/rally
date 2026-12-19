import asyncio, zipfile, time
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox","--use-gl=angle","--use-angle=swiftshader","--enable-unsafe-swiftshader","--ignore-gpu-blocklist"])
        pg = await b.new_page(viewport={"width":1200,"height":800}, accept_downloads=True)
        errs=[]
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.goto("file:///home/claude/rally/index.html")
        await pg.wait_for_selector("#btnOpenMap")
        await pg.evaluate("document.querySelector('#btnOpenMap').click()")
        await pg.wait_for_timeout(800)
        await pg.evaluate("document.querySelector('#srcDemo').click()")
        await pg.wait_for_timeout(1500)
        box = await pg.evaluate("(()=>{const r=document.querySelector('#mapHost').getBoundingClientRect();return [r.x,r.y,r.width,r.height]})()")
        print("mapHost",box)
        x0,y0,w,h = box
        import math
        pts=[(0.25,0.7),(0.35,0.45),(0.5,0.35),(0.62,0.5),(0.55,0.65),(0.68,0.78),(0.8,0.6)]
        for fx,fy in pts:
            await pg.mouse.click(x0+fx*w, y0+fy*h)
            await pg.wait_for_timeout(250)
        await pg.screenshot(path="/tmp/map.png")
        await pg.evaluate("document.querySelector('#btnGenerate').click()")
        t0=time.time()
        await pg.wait_for_function("window.__rally && window.__rally.game", timeout=500000)
        print("mundo listo en", round(time.time()-t0,1),"s")
        await pg.evaluate("document.querySelector('#btnExport').click()")
        async with pg.expect_download(timeout=500000) as dl:
            await pg.evaluate("document.querySelector('#expGo').click()")
        d = await dl.value
        await d.save_as("/tmp/export2.zip")
        print("info:", await pg.evaluate("document.querySelector('#expInfo').textContent"))
        zipfile.ZipFile("/tmp/export2.zip").extractall("/tmp/exp2")
        print("errores:", errs[:5])
        await b.close()
asyncio.run(main())
