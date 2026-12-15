"""Compare two private CSV snapshots produced by recovery_fingerprint.sql."""
import argparse
import csv
import re
from pathlib import Path

SQL = Path(__file__).with_name('recovery_fingerprint.sql')
TABLES = set(re.findall(r"SELECT '([a-z_]+)' AS table_name", SQL.read_text()))

def read_snapshot(path):
    data = {}
    with open(path, newline='', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        if set(reader.fieldnames or []) != {'table_name','row_count','content_digest'}:
            raise ValueError('Expected table_name,row_count,content_digest columns')
        for row in reader:
            name, count, digest = row['table_name'], row['row_count'], row['content_digest']
            if name in data or name not in TABLES:
                raise ValueError('Duplicate or unexpected table')
            if not re.fullmatch(r'\d+', count or '') or not re.fullmatch(r'[0-9a-f]{64}', digest or ''):
                raise ValueError('Invalid row count or fingerprint')
            data[name] = (int(count),digest)
    if set(data) != TABLES:
        raise ValueError('Incomplete snapshot')
    return data

def compare(source, recovery):
    if set(source) != TABLES or set(recovery) != TABLES:
        raise ValueError('Incomplete snapshot')
    return sorted(name for name in TABLES if source[name] != recovery[name])

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source')
    parser.add_argument('recovery')
    args = parser.parse_args()
    if Path(args.source).resolve() == Path(args.recovery).resolve():
        parser.error('Use reports independently obtained from two distinct databases')
    try:
        differences = compare(read_snapshot(args.source), read_snapshot(args.recovery))
    except (ValueError, OSError) as exc:
        print('INVALID:',str(exc))
        return 2
    if differences:
        print('DIFFERENT TABLES:',', '.join(differences))
        return 1
    print(f'MATCH: all {len(TABLES)} table counts and content digests agree.')
    print('This does not prove the reports came from distinct databases, or verify restore retention, schema or provider availability.')
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
