"""Lossless repeated object-key tables for complete closure evidence; no admission."""
import copy,json,math
from collections import Counter
from scripts import review_context_codec_v1 as context
need,closed=context.need,context.closed


def json_data(value):
    if type(value)is dict:
        need(all(type(key)is str for key in value),'string JSON keys')
        for key,item in value.items():key.encode('utf8');json_data(item)
    elif type(value)is list:
        for item in value:json_data(item)
    elif type(value)is str:value.encode('utf8')
    else:need(value is None or type(value)in (bool,int)or type(value)is float and math.isfinite(value),'finite JSON scalar')


def encoded(value):return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)


def share(value):
    counts=Counter()
    def scan(v):
        if type(v)in (dict,list):
            counts[encoded(v)]+=1
            for item in (v.values()if type(v)is dict else v):scan(item)
    scan(value);selected={key for key,n in counts.items()if n>1 and len(key)>40};indices={};rows=[]
    def enc(v):
        key=encoded(v)if type(v)in (dict,list)else None
        if key in indices:return {'cv':indices[key]}
        transformed={k:enc(item)for k,item in v.items()}if type(v)is dict else [enc(item)for item in v]if type(v)is list else copy.deepcopy(v)
        if key in selected:
            index=len(rows);rows.append(transformed);indices[key]=index;return {'cv':index}
        return transformed
    result=enc(value);return rows,result


def unshare(rows,value):
    need(type(rows)is list,'shared value inventory');decoded=[];used=set()
    def dec(v,limit):
        if type(v)is dict and set(v)=={'cv'}:
            index=v['cv'];need(type(index)is int and 0<=index<limit,'backward typed shared reference')
            used.add(index);return copy.deepcopy(decoded[index])
        if type(v)is dict:return {k:dec(item,limit)for k,item in v.items()}
        if type(v)is list:return [dec(item,limit)for item in v]
        return copy.deepcopy(v)
    for index,row in enumerate(rows):
        need(type(row)in (dict,list),'shared containers only');decoded.append(dec(row,index))
    result=dec(value,len(rows));need(used==set(range(len(rows))),'all shared values reachable and used')
    return result


def pack(value):
    json_data(value)
    counts=Counter()
    def scan(v):
        if type(v)is dict:
            need(all(type(k)is str for k in v),'string object keys')
            counts[tuple(sorted(v))]+=1
            for k in sorted(v):scan(v[k])
        elif type(v)is list:
            for item in v:scan(item)
        else:need(v is None or type(v)in (str,bool,int,float),'JSON scalar')
    scan(value)
    selected={cols for cols,n in counts.items()if cols in (('ct',),('cs',),('cv',))or n>1 and (len(encoded(list(cols)))-2)*n>len(encoded(list(cols)))+14*n}
    schemas=[]
    def enc(v):
        if type(v)is dict:
            cols=tuple(sorted(v))
            if cols in selected:
                if list(cols)not in schemas:schemas.append(list(cols))
                index=schemas.index(list(cols))
                return {'ct':[index,[enc(v[k])for k in cols]]}
            return {k:enc(v[k])for k in sorted(v)}
        if type(v)is list:return [enc(x)for x in v]
        return copy.deepcopy(v)
    transformed=enc(value);shared,transformed=share(transformed)
    wire=context.pack(dict(kind='exact-closure-object-tables-v1',schemas=schemas,shared=shared,value=transformed))
    need(encoded(unpack(wire))==encoded(value),'complete exact closure inverse')
    return wire


def unpack(wire):
    json_data(wire)
    obj=context.unpack(wire);closed(obj,('kind','schemas','shared','value'))
    need(obj['kind']=='exact-closure-object-tables-v1','closure table identity')
    schemas=obj['schemas'];need(type(schemas)is list,'object schema inventory')
    for cols in schemas:need(type(cols)is list and all(type(k)is str for k in cols) and cols==sorted(set(cols)),'unique ordered string columns')
    need(len({tuple(cols)for cols in schemas})==len(schemas),'unique object schemas')
    used=[]
    def dec(v):
        if type(v)is dict and set(v)=={'ct'}:
            row=v['ct'];need(type(row)is list and len(row)==2 and type(row[0])is int and 0<=row[0]<len(schemas) and type(row[1])is list,'typed closure object row')
            index,values=row;cols=schemas[index];need(len(values)==len(cols),'complete exact object row arity')
            if index not in used:used.append(index)
            return {key:dec(item)for key,item in zip(cols,values)}
        if type(v)is dict:return {k:dec(item)for k,item in v.items()}
        if type(v)is list:return [dec(item)for item in v]
        return copy.deepcopy(v)
    result=dec(unshare(obj['shared'],obj['value']));need(used==list(range(len(schemas))),'complete canonical schema use')
    return result
