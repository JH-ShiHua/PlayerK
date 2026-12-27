from concurrent.futures import ThreadPoolExecutor
from player import SITES, extract

def check(site):
    rows = extract(SITES[site]+"3:rain nature sounds",True)
    print(site, len(rows), flush=True)
    assert rows, site
    title, link, opts = extract(rows[0][1])
    assert link.startswith(("http://","https://"))
    print(site, "stream resolved", flush=True)

if __name__=="__main__":
    with ThreadPoolExecutor(3) as pool:
        tasks = [pool.submit(check,site) for site in SITES]
        for task in tasks:
            if task.exception():
                print(str(task.exception())[:300])
        assert all(not task.exception() for task in tasks)
