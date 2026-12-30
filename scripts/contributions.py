"""Render the public GitHub calendar in the profile's palette. No user token required."""
from datetime import date, datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen
import re


class Calendar(HTMLParser):
    def __init__(self):
        super().__init__()
        self.days = {}
        self.summary = ''
        self.in_heading = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'h2' and attrs.get('id') == 'js-contribution-activity-description':
            self.in_heading = True
        if tag == 'td' and 'data-date' in attrs:
            day = date.fromisoformat(attrs['data-date'])
            level = int(attrs['data-level'])
            if day in self.days or level not in range(5):
                raise ValueError('Unexpected calendar cell')
            self.days[day] = level

    def handle_data(self, data):
        if self.in_heading:
            self.summary += data

    def handle_endtag(self, tag):
        if tag == 'h2':
            self.in_heading = False


def fetch(year):
    url = f'https://github.com/users/zzyuqi/contributions?from={year}-01-01&to={year}-12-31'
    page = Calendar()
    with urlopen(Request(url, headers={'User-Agent': 'zzyuqi-profile-calendar', 'Accept-Language': 'en-US'}), timeout=25) as response:
        page.feed(response.read().decode())
    count = re.search(r'([\d,]+|No) contributions? in ' + str(year), ' '.join(page.summary.split()))
    start = date(year, 1, 1)
    expected = {start + timedelta(days=n) for n in range((date(year+1, 1, 1)-start).days)}
    if not count or set(page.days) != expected:
        raise ValueError('Incomplete year, keeping the previous calendar')
    total = 0 if count[1] == 'No' else int(count[1].replace(',', ''))
    if bool(total) != any(page.days.values()):
        raise ValueError('Inconsistent contribution counts')
    return total, page.days


def svg(year, total, days, mobile):
    start = date(year, 1, 1)
    offset = (start.weekday()+1) % 7
    weeks = ((max(days)-start).days + offset) // 7 + 1
    width, height, left, top, step, size = (636, 173, 23, 77, 11, 9) if mobile else (960, 195, 68, 68, 16, 13)
    colors = ['#263a59', '#275d78', '#268eaa', '#40d5da', '#95fff0']
    title = f"{total:,} contribution{'s' if total != 1 else ''} in {year}"
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{title}">',
           '<defs><linearGradient id="bg" x2="1" y2=".4"><stop stop-color="#142d4b"/><stop offset="1" stop-color="#111b38"/></linearGradient></defs>',
           '<rect width="100%" height="100%" rx="15" fill="url(#bg)"/>',
           '<g font-family="Segoe UI,Arial,sans-serif" fill="#adc6e1" font-size="14">']
    def label(x,y,txt,attrs=''):
        out.append(f'<text x="{x}" y="{y}" {attrs}>{txt}</text>')
    def cell(x,y,level,s):
        out.append(f'<rect x="{x}" y="{y}" width="{s}" height="{s}" rx="2" fill="{colors[level]}"/>')
    label(22, 36 if mobile else 32, title, f'font-size="{25 if mobile else 21}" fill="#f3f7ff" font-weight="600"')
    if not mobile:
        for row, name in [(1,'Mon'), (3,'Wed'), (5,'Fri')]:
            label(22,top+row*step+11,name)
        label(width-195,31,'Less')
        label(width-60,31,'More')
    for level in range(5):
        cell(width-(113 if mobile else 154)+level*18, 22 if mobile else 19, level, 13)
    for month, name in enumerate('Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(), 1):
        column = ((date(year,month,1)-start).days+offset)//7
        label(left+column*step,top-10,name, 'font-size="16"' if mobile else '')
    for day, level in sorted(days.items()):
        col,row = divmod((day-start).days+offset,7)
        cell(left+col*step,top+row*step,level,size)
    if left + weeks*step > width:
        raise ValueError('Calendar overflow')
    return '\n'.join(out+['</g></svg>', ''])


if __name__ == '__main__':
    year = datetime.now(timezone(timedelta(hours=8))).year
    total, days = fetch(year)
    for suffix in ('', '-m'):
        path = Path(__file__).resolve().parents[1] / 'assets' / f'contributions{suffix}.svg'
        path.write_bytes(svg(year, total, days, bool(suffix)).encode())
    print(year, total, len(days))
