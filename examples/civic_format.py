"""Optional local diagnostic. Compare JSON formats on frozen Qwen prompts without casting votes."""
import argparse
from contextlib import closing
import csv
import json
from pathlib import Path
from time import perf_counter

from examples.auto_consult import api
from examples.civic_audit import read_only, replay
from examples.civic_cases import LIMIT, LOCAL, messages, parse
from examples.civic_compare import trials
from examples.civic_run import read_design
from open_roundtable.local_model import installed_profile

SCHEMA = dict(type='object', additionalProperties=False, required=['vote', 'facts', 'reason'],
              properties=dict(vote=dict(type='string', enum=['A', 'B']),
                              facts=dict(type='string', pattern='^[TFU]{3}$'),
                              reason=dict(type='string')))
FIELDS = ('issue', 'repeat', 'arm', 'variant', 'seed', 'status', 'input', 'output', 'ms')


def requests(rows):
    index = 0
    for trial in trials(rows):
        for turn in trial.rows:
            if turn['member'] != LOCAL or not turn['attempted']:
                continue
            msg = messages(trial.issue, trial.repeat, turn['arm'], LOCAL, trial.answers['first'])
            variants = ('json', 'schema')
            for variant in variants if index % 2 == 0 else variants[::-1]:
                seed = 30000 + index
                params = dict(model=LOCAL, messages=msg, think=False, stream=False,
                              format='json' if variant == 'json' else SCHEMA,
                              options=dict(num_ctx=4096, temperature=0.5, num_predict=LIMIT, seed=seed))
                tag = dict(issue=trial.issue.name, repeat=trial.repeat, arm=turn['arm'],
                           variant=variant, seed=seed)
                yield tag, params
            index += 1


def classify(data):
    if data['model'] != LOCAL or not data['done']:
        raise ValueError('unexpected local model response')
    if data.get('done_reason') != 'stop':
        return 'unfinished'
    text = data['message']['content']
    try:
        parse(text)
        return 'ok'
    except (TypeError, ValueError):
        try:
            fields = json.loads(text)
        except (TypeError, ValueError):
            return 'invalid_json'
        if type(fields) is not dict or set(fields) != set(SCHEMA['required']):
            return 'field_set'
        if any(not isinstance(v, str) for v in fields.values()):
            return 'field_type'
        return 'field_content'


def run(source, output):
    rows = replay(source)
    with closing(read_only(source / 'receipts.sqlite3')) as db:
        pinned = read_design(db)
    if installed_profile(api, LOCAL)['digest'] != pinned:
        raise ValueError('choose the original local model')
    with output.open('x', encoding='utf8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS, lineterminator='\n')
        writer.writeheader()
        for tag, params in requests(rows):
            start = perf_counter()
            result = api('/api/chat', params)
            writer.writerow(dict(tag, status=classify(result), ms=round((perf_counter()-start)*1000),
                                 input=result['prompt_eval_count'], output=result['eval_count']))
            f.flush()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--live-local', action='store_true', required=True)
    args = parser.parse_args()
    run(args.source, args.output)


if __name__ == '__main__':
    main()
