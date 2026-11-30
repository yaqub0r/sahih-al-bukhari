"""Lossless bilingual audit packing; all decoded material remains exact."""
import copy
from scripts import isnad_review_wire_v1 as local
from scripts import review_graph_codec_v1 as graph_codec
need,canonical=local.need,local.canonical

def pack(packet,codebook,*,graph_version):
    need(type(graph_version)is int and type(codebook['metadata']['graph']['version'])is int and graph_version==codebook['metadata']['graph']['version'],'exact graph version')
    wire=local.pack(packet);schemas=[];graphs=[]
    for index,unit in enumerate(wire['packet']['units']):
        material=unit['material'];graphs.append(material['graph']);material['graph']={'graphRow':index}
        need(material['translation']['arabic']==material['source']['arabic'],'exact duplicate Arabic only')
        material['translation']['arabic']={'sameAsSourceArabic':True}
        for n,row in enumerate(material['names']):
            if set(row)=={'pointer','row'}:
                need(type(row['row'])is dict,'literal global name row');columns=sorted(row['row'])
                if columns not in schemas:schemas.append(columns)
                material['names'][n]={'pointer':row['pointer'],'schema':schemas.index(columns),'values':[copy.deepcopy(row['row'][key])for key in columns]}
    packed_book=copy.deepcopy(codebook)
    packed_book['ledger']['identities']=graph_codec.pack_identities(codebook['ledger']['identities'])
    result=dict(version=2,kind='lossless-bilingual-audit-wire-v2',nameSchemas=schemas,localWire=wire,
                graph=graph_codec.pack_graph(dict(version=graph_version,units=graphs)),codebook=packed_book,
                identityColumns=list(graph_codec.IDENTITY_COLUMNS),renderingColumns=list(graph_codec.RENDERING_COLUMNS))
    restored,book=unpack(result)
    need(canonical(restored)==canonical(packet) and canonical(book)==canonical(codebook),'exact complete audit material inverse')
    return result

def unpack(value):
    need(type(value)is dict and set(value)=={'version','kind','nameSchemas','localWire','graph','codebook','identityColumns','renderingColumns'},'closed bilingual wire')
    need(type(value['version'])is int and value['version']==2 and value['kind']=='lossless-bilingual-audit-wire-v2','wire identity')
    need(value['identityColumns']==graph_codec.IDENTITY_COLUMNS and value['renderingColumns']==graph_codec.RENDERING_COLUMNS,'explicit exact identity columns')
    schemas=value['nameSchemas'];need(type(schemas)is list,'name schemas')
    for cols in schemas:need(type(cols)is list and all(type(k)is str for k in cols) and cols==sorted(set(cols)),'unique sorted name columns')
    need(len({canonical(cols)for cols in schemas})==len(schemas),'unique name schemas')
    wire=copy.deepcopy(value['localWire']);graph_root=graph_codec.unpack_graph(value['graph']);graphs=graph_root['units'];used_schemas=set()
    need(type(value['codebook']['metadata']['graph']['version'])is int and graph_root['version']==value['codebook']['metadata']['graph']['version'],'graph table/codebook version binding')
    need(len(graphs)==len(wire['packet']['units']),'complete graph rows')
    for index,(unit,graph)in enumerate(zip(wire['packet']['units'],graphs)):
        material=unit['material'];need(type(material['graph'].get('graphRow'))is int and material['graph']=={'graphRow':index} and graph['id']==unit['id'],'exact ordered graph row identity');material['graph']=graph
        need(type(material['translation']['arabic'])is dict and material['translation']['arabic'].get('sameAsSourceArabic')is True and material['translation']['arabic']=={'sameAsSourceArabic':True},'exact source Arabic link');material['translation']['arabic']=material['source']['arabic']
        for n,row in enumerate(material['names']):
            if 'schema'in row:
                need(set(row)=={'pointer','schema','values'} and type(row['schema'])is int and 0<=row['schema']<len(schemas),'strict name schema index')
                used_schemas.add(row['schema']);columns=schemas[row['schema']];need(type(row['values'])is list and len(row['values'])==len(columns),'complete name field arity')
                material['names'][n]={'pointer':row['pointer'],'row':dict(zip(columns,copy.deepcopy(row['values'])))}
    need(used_schemas==set(range(len(schemas))),'every declared name schema used')
    book=copy.deepcopy(value['codebook']);book['ledger']['identities']=graph_codec.unpack_identities(book['ledger']['identities'])
    return local.unpack(wire),book
