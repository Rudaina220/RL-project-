"""Extract anonymized room-level records from the first seven timetable pages."""
import re, json, sys
from pathlib import Path
import fitz

def extract(path):
    rows = []
    for day, page in enumerate(fitz.open(path)):
        if day == 7: break
        words = page.get_text('words')
        rooms = [( (x0+x1)/2, word) for x0,y0,x1,y1,word,*_ in words if re.fullmatch(r'[A-Z]\d{3}-[A-Z]', word)]
        blocks = page.get_text('blocks')
        starts = [(b[1], b[4].strip()[:-1]) for b in blocks if re.fullmatch(r'\d\d:\d\d-\s*', b[4])]
        ends = [(b[1], b[4].strip()) for b in blocks if re.fullmatch(r'\d\d:\d\d\s*', b[4])]
        for b in blocks:
            m = re.search(r'Students:\s*(\d+)', b[4])
            if not m: continue
            y, start = min(starts, key=lambda t:abs(t[0]-b[1]))
            end = min(ends,key=lambda t:abs(t[0]-y))[1]
            room = min(rooms,key=lambda t:abs(t[0]-(b[0]+20)))[1]
            rows.append(dict(day=day,start=start,end=end,course=b[4].splitlines()[0],room=room,students=int(m[1]),historical_staff=re.findall(r'P\d{2}',b[4])))
    return rows

if __name__ == '__main__':
    root = Path(__file__).resolve().parent
    pdf = Path(sys.argv[1]) if len(sys.argv) > 1 else root / 'data/CSAI_Midterm_Exams_Fall2026_Protecting_Schedule.pdf'
    rows = extract(pdf)
    if not rows:
        raise ValueError('No exam records extracted. Check the PDF layout.')
    output = root / 'data/timetable.json'
    output.write_text(json.dumps(rows, indent=2), encoding='utf-8')
    print('Saved', len(rows), 'exam-room records to', output)
