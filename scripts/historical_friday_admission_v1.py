"""Requalify the immutable historical Friday epoch under its actual old method."""
import importlib
import sys
from pathlib import Path
from scripts import review_capture_compat_v1 as current
ROOT = Path(__file__).resolve().parents[1]
AUDIT_SHA = 'c500e427fc573ee3f386515514dad0d07e28d7f396ccdd3fb41ac9fbdab3d7f1'
HOST_SHA = '5c88278f3d34afee2ffa372df0a3d78bd5a67e6651d8603b1e1590ebd1b758ae'

def engine():
    directory = ROOT / '.runtime/continuation-v1'
    current.h.need(current.j.ref(directory/'bounded_isnad_audit_v10.py')['sha256'] == AUDIT_SHA and current.j.ref(directory/'bounded_isnad_host_v6.py')['sha256'] == HOST_SHA, 'frozen historical validators')
    if str(directory) not in sys.path: sys.path.insert(0,str(directory))
    module = importlib.import_module('bounded_isnad_audit_v10')
    current.h.need(Path(module.__file__).resolve() == (directory/'bounded_isnad_audit_v10.py').resolve() and Path(module.host.__file__).resolve() == (directory/'bounded_isnad_host_v6.py').resolve(), 'actual historical module paths')
    current.h.need(current.j.ref(module.__file__)['sha256'] == AUDIT_SHA and current.j.ref(module.host.__file__)['sha256'] == HOST_SHA, 'actual imported historical code pins')
    return module

def qualify(policy, old_plan_ref):
    a = engine(); plan = current.h.parse(policy.readref(old_plan_ref,private=True))
    historical = a.host.Policy(policy.root,policy.sessions_root,{'provider':'openai','model':'gpt-6.1-sol','reasoning':'low'})
    with a.QualificationBatch(historical,purpose='Immutable historical extraction and empty book evidence',expected_refs=list(plan['wholeInput']['artifacts'].values())) as batch:
        data = a.validate_whole(historical,plan['wholeInput'],batch=batch)
        a.need(hasattr(data,'book'), 'historical source/names supplement qualification required')
        epoch = data['extractorEvidence']
        a.validate_extraction_endpoint(historical,plan['wholeInput'],data.book,epoch['host'],epoch['receipt'],batch=batch)
        a.need(data.book['compiled']['units'] == [], 'only proven empty book supplement can use this compatibility path')
        return dict(plan=plan,data=data,book=data.book,sessionIds=sorted(a.semantic_sessions(data)),
                    oldPlan=old_plan_ref,validator=historical.ref(Path(a.__file__),private=True),hostValidator=historical.ref(Path(a.host.__file__),private=True))
