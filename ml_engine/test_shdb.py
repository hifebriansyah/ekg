import urllib.request
import re

url = 'https://physionet.org/files/shdb-af/1.0.1/'
try:
    html = urllib.request.urlopen(url).read().decode('utf-8')
    files = re.findall(r'href="([^"]+\.hea|[^"]+\.dat|[^"]+RECORDS|[^"]+\.atr|[^"]+\.csv)"', html)
    print("Files in shdb-af:", list(set(files))[:20])
except Exception as e:
    print("Error:", e)
