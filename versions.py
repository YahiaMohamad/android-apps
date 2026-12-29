"""بيكتب versions.json: آخر إصدار منشور من كل تطبيق في apps.json، عشان التطبيقات تنزّل وتحدّث بعضها من جواها.

بيقرا كل حاجة من ملف الـ APK نفسه. لو تطبيق ماعرفناش نقراه، سطره القديم بيفضل زي ما هو.
"""
import glob, hashlib, json, os, re, subprocess, sys, tempfile, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'versions.json')


def get(url, api=False):
    headers = {'User-Agent': 'android-apps'}
    if api and os.environ.get('GH_TOKEN'):
        headers['Authorization'] = 'Bearer ' + os.environ['GH_TOKEN']
    return urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=120)


def aapt():
    return sorted(glob.glob(os.path.join(os.environ['ANDROID_HOME'], 'build-tools/*/aapt')))[-1]


def latest(app, old):
    repo, name = re.fullmatch(r'https://github\.com/(YahiaMohamad/[\w-]+)/releases/latest/download/([\w.-]+\.apk)', app['apk']).groups()
    release = json.load(get(f'https://api.github.com/repos/{repo}/releases/latest', api=True))
    asset = next(a for a in release['assets'] if a['name'] == name)
    url = asset['browser_download_url']
    if old and old['url'] == url and old['size'] == asset['size']:
        return old
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, 'app.apk')
        data = get(url).read()
        with open(path, 'wb') as f:
            f.write(data)
        info = subprocess.run([aapt(), 'dump', 'badging', path], capture_output=True, text=True).stdout
    package, code, version = re.search(r"^package: name='([^']+)' versionCode='(\d+)' versionName='([^']*)'", info, re.M).groups()
    if package != app['id'] or len(data) != asset['size']:
        raise ValueError(f'unexpected file: {package}, {len(data)} bytes')
    return {'versionCode': int(code), 'versionName': version, 'url': url,
            'sha256': hashlib.sha256(data).hexdigest(), 'size': len(data)}


def main():
    apps = json.load(open(os.path.join(HERE, 'apps.json'), encoding='utf-8'))['apps']
    before = json.load(open(OUT, encoding='utf-8')) if os.path.exists(OUT) else {}
    after, failed = {}, False
    for app in apps:
        old = before.get(app['id'])
        try:
            after[app['id']] = latest(app, old)
        except Exception as e:
            failed = True
            print(f"::error::{app['id']}: {e}")
            if old:
                after[app['id']] = old
        print(app['id'], after.get(app['id'], {}).get('versionCode'))
    if after != before:
        with open(OUT, 'w', encoding='utf-8') as f:
            json.dump(after, f, ensure_ascii=False, indent=2)
            f.write('\n')
    sys.exit(failed)


main()
