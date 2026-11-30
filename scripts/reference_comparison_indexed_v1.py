"""Mechanical offsets and compact decisions for reference comparison.

Offsets and numbered-reference suggestions are data, never semantic matches.
No agreement/default verdict is generated. Expansion preserves worker choices.
"""
import re
from scripts import reference_comparison_v1 as base


def word_spans(text):
    return [[m.start(), m.end(), m.group()] for m in re.finditer(r'\S+', text)]


def reference_blocks(text):
    starts = list(re.finditer(r'(?m)^(?:([0-9]+)\. |([IVXLCDM]+):)', text))
    result = [{'id': 'title', 'start': 0, 'end': starts[0].start() if starts else len(text)}]
    for index, match in enumerate(starts):
        key = 'report-' + match[1] if match[1] else 'heading-' + match[2]
        result.append(dict(id=key, start=match.start(), end=starts[index+1].start() if index+1<len(starts) else len(text)))
    base.need(len({r['id'] for r in result}) == len(result), 'ambiguous reference labels')
    base.need(all(r['start'] < r['end'] for r in result), 'nonempty reference blocks')
    base.need(''.join(text[r['start']:r['end']] for r in result) == text, 'lossless reference indexing')
    return result


def expand(compact, block_index):
    base.closed(compact, 'version kind inputSha256 witnessId sourceUnitIds units findings verdict limits')
    base.need(type(compact['version']) is int and compact['version'] == 1
              and compact['kind'] == 'private-indexed-reference-comparison-v1', 'indexed review identity')
    blocks = {r['id']: r for r in block_index}
    base.need(len(blocks) == len(block_index), 'unique block identifiers')
    units = []
    base.need(type(compact['units']) is list, 'explicit unit rows')
    for row in compact['units']:
        base.need(type(row) is list and len(row) == 2 and type(row[1]) is list, 'unit row [unitId, clauses]')
        clauses = []
        for clause in row[1]:
            base.need(type(clause) is list and len(clause) == 6, 'clause row [start,end,referenceId,status,findingIds,note]')
            start,end,key,status,findings,note = clause
            if key is None:
                a = z = None
            else:
                base.need(type(key) is str and key in blocks, 'unknown reference location')
                a,z = blocks[key]['start'],blocks[key]['end']
            clauses.append(dict(start=start,end=end,referenceStart=a,referenceEnd=z,
                                status=status,findingIds=findings,note=note))
        units.append(dict(unitId=row[0],clauses=clauses))
    return {**compact,'kind':'private-english-reference-comparison-v1','units':units}


def validate(compact, source, candidate, reference, *, input_sha256, witness_id):
    expanded = expand(compact, reference_blocks(reference))
    result = base.validate_review(expanded,source,candidate,reference,
                                  input_sha256=input_sha256,witness_id=witness_id)
    return expanded,result
