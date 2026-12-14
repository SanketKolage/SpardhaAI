"""Deterministic personal revision, based on actual attempts; no model or prediction."""
from collections import defaultdict
from datetime import timedelta

INTERVALS = (1, 3, 7, 14, 30)


def summary(bank, attempts, now):
    """bank: {question_id: subject}; attempts: newest-first (id, correct, UTC time).
    Use latest distinct question results and at most five consecutive correct answers.
    """
    histories = defaultdict(list)
    for qid, correct, at in attempts:
        if qid in bank and len(histories[qid]) < 5:
            histories[qid].append((bool(correct), at))
    subjects = defaultdict(lambda: {'available': 0, 'attempted': 0, 'correct': 0, 'due': 0, 'unseen': 0})
    due = []
    unseen = []
    for qid, subject in bank.items():
        stats = subjects[subject]
        stats['available'] += 1
        history = histories.get(qid)
        if not history:
            stats['unseen'] += 1
            unseen.append(qid)
            continue
        correct, last = history[0]
        stats['attempted'] += 1
        stats['correct'] += int(correct)
        days = set()
        for ok, at in history:
            if not ok:
                break
            days.add((at + timedelta(hours=5, minutes=30)).date())
        streak = len(days)
        # Latest incorrect answers are due now; successive correct attempts
        # earn wider intervals measured from the latest actual answer.
        when = last + timedelta(days=INTERVALS[streak-1] if streak else 0)
        if when <= now:
            stats['due'] += 1
            due.append((qid, correct, when))
    rows = []
    for subject, stats in subjects.items():
        n = stats['attempted']
        accuracy = round(100 * stats['correct'] / n) if n else None
        rows.append({'subject': subject, **stats, 'accuracy': accuracy,
                     'status': 'needs_attention' if n >= 3 and accuracy < 60 else
                               'low_evidence' if n < 3 else 'developing' if accuracy < 80 else 'strong'})
    # Rank weak evidence-supported subjects before cold starts. Do not claim
    # mastery from three questions; the displayed accuracy is descriptive.
    rows.sort(key=lambda r: (0 if r['status']=='needs_attention' else 1 if r['status']=='developing' else 2 if r['status']=='low_evidence' else 3,
                             r['accuracy'] if r['accuracy'] is not None else 50, r['subject']))
    due.sort(key=lambda x: (x[1], x[2], x[0]))  # missed questions first, then oldest due
    return rows, [x[0] for x in due], unseen


def select(bank, rows, due, unseen, count, mode='mixed'):
    if mode == 'revision':
        return [(qid, 'revision') for qid in due[:count]]
    from collections import deque
    queues = defaultdict(deque)
    for qid in sorted(unseen):
        queues[bank[qid]].append(qid)
    # Half the slots are reserved for revision if new items exist.
    review_count = min(len(due), (count + 1)//2 if unseen else count)
    result = [(qid, 'revision') for qid in due[:review_count]]
    order = [r['subject'] for r in rows]
    while len(result) < count and any(queues.values()):
        for subject in order:
            if len(result) >= count:
                break
            if queues[subject]:
                result.append((queues[subject].popleft(), 'new'))
    result.extend((qid,'revision') for qid in due[review_count:review_count+count-len(result)])
    return result
