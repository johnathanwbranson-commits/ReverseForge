"""Check official stable GitHub releases. Never download or run installers."""
import json,re,urllib.request,urllib.error
API="https://api.github.com/repos/johnathanwbranson-commits/ReverseForge/releases/latest"
RELEASES="https://github.com/johnathanwbranson-commits/ReverseForge/releases/latest"
def version(s):
    m=re.fullmatch(r"v?([0-9]+)\.([0-9]+)\.([0-9]+)",str(s))
    if not m:raise ValueError("Unrecognized stable version")
    return tuple(map(int,m.groups()))
def check(current,opener=urllib.request.urlopen):
    req=urllib.request.Request(API,headers={"Accept":"application/vnd.github+json","User-Agent":"ReverseForge-release-check","X-GitHub-Api-Version":"2022-11-28"})
    with opener(req,timeout=10) as response:
        data=json.loads(response.read(1024*1024))
    if data.get("draft") or data.get("prerelease"):raise ValueError("Not a stable release")
    latest=data["tag_name"]
    newer=version(latest)>version(current)
    return {"latest":latest,"newer":newer,"url":RELEASES}
