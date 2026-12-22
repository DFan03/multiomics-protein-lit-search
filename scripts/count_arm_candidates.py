"""Count single-arm candidate papers for the two-arm design (TWO_ARM_PROTOCOL.md).
Filter (exact string match on search/screened.jsonl tags): c2=='yes' and c3!='yes' and c1 in C1_SET.
Primary: C1_SET={'yes'} (57); sensitivity: {'yes','unclear'} (76). Prints counts, writes ids to a TSV."""
import json, collections, sys
R = [json.loads(l) for l in open('search/screened.jsonl')]
out = {}
for name, c1set in [('primary_c1_yes', {'yes'}), ('sensitivity_c1_yes_or_unclear', {'yes', 'unclear'})]:
    S = [r for r in R if r['c1'] in c1set and r['c2'] == 'yes' and r['c3'] != 'yes']
    out[name] = S
    print(name, len(S), dict(collections.Counter(r['model_class'] for r in S)),
          'c4=yes:', sum(r['c4'] == 'yes' for r in S), 'conf=high:', sum(r['confidence'] == 'high' for r in S))
with open('search/arm_candidates.tsv', 'w') as f:
    f.write('citekey\tset\tmodel_class\tc1\tc4\tconfidence\texclude_code\n')
    for name, S in out.items():
        for r in S:
            f.write('\t'.join([r['citekey'], name, r['model_class'], r['c1'], r['c4'], r['confidence'], r['exclude_code']]) + '\n')
