"""Build the offline bilingual explorer for the two checked 4B exports."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from examples.cr01_catalog import FAMILIES
from examples.cr01_report import online, position_pairs, read_rows
from examples.cr01_search import ROUTES


HERE = Path(__file__).resolve().parent
FIELDS = ('size order case family rules route answerable recall3 menu_hit first_solved solved '
          'wrong refusal delegated chat_calls embed_calls credits input_tokens output_tokens '
          'embed_tokens first_menu first_rank first_status first_path status final_path '
          'first_wrong first_refusal retrieved_recall3 components').split()


def _cohort(prefix):
    path = HERE/(prefix+'_metrics.csv')
    metadata = json.loads((HERE/(prefix+'_run.json')).read_text(encoding='utf8'))
    if sha256(path.read_text(encoding='utf8').encode()).hexdigest()!=metadata['csv_sha256_lf']:
        raise ValueError('measurement checksum mismatch')
    rows = read_rows(path)
    if (len(rows)!=metadata['rows'] or metadata['chooser']['model']!='qwen3.5:4b'
            or metadata['scope']['credit_cap']!=7):
        raise ValueError('unexpected measurement profile')
    return rows


def render():
    main,swapped = map(_cohort,('cr01','cr01_position'))
    position_pairs(main,swapped)

    def pack(rows):
        return [[*[r[name] for name in FIELDS],online(r)] for r in rows]

    data = dict(routes=ROUTES,families=FAMILIES,fields=FIELDS+['seconds'],
                main=pack(main),swapped=pack(swapped))
    payload = json.dumps(data,separators=(',',':'),allow_nan=False).replace('<',r'\u003c')
    template = (HERE/'cr01_view.html.in').read_text(encoding='utf8')
    if template.count('/*DATA*/')!=1:
        raise ValueError('unexpected report template')
    return template.replace('/*DATA*/',payload)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path,help='a new .html file')
    path = p.parse_args().output
    if path.suffix.lower()!='.html':
        p.error('choose a .html path')
    try:
        text = render()
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('x',encoding='utf8',newline='\n') as out:
            out.write(text)
    except (OSError,ValueError,KeyError) as exc:
        p.error(str(exc))
    print(path)


if __name__=='__main__':
    main()
