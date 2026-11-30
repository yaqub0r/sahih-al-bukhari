"""Lossless encoding of duplicated local name rows in B10 audit packets.

This is transport only. It grants no audit credit and changes no source, ledger,
context, occurrence key, fingerprint or semantic requirement.
"""
import copy
import json

ROOTS = {'source','translation','graph','inventory','bookSupplement'}


def need(ok,message):
    if not ok:raise ValueError(message)


def canonical(value):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode('utf8')


def local_row(material,pointer):
    need(type(pointer)is str,'literal pointer')
    parts=pointer.split('/')
    need(parts[0]in ROOTS and parts[0]in material,'local source/English/graph/inventory/supplement root required')
    value=material[parts[0]]
    for part in parts[1:]:
        if type(value)is list:
            need(part.isascii()and part.isdecimal()and str(int(part))==part,'canonical array index')
            index=int(part);need(index<len(value),'index outside local material');value=value[index]
        elif type(value)is dict:
            need(part in value,'missing local field');value=value[part]
        else:raise ValueError('pointer traverses scalar')
    return value


def unpack(wire):
    need(type(wire)is dict and set(wire)=={'version','kind','packet'},'wire shape')
    need(type(wire['version'])is int and wire['version']==1 and wire['kind']=='lossless-isnad-material-pointers-v1','wire version')
    packet=copy.deepcopy(wire['packet'])
    need(type(packet)is dict and type(packet.get('units'))is list,'packet units')
    for unit in packet['units']:
        material=unit['material'];need(type(material.get('names'))is list,'name occurrence inventory')
        for i,row in enumerate(material['names']):
            need(type(row)is dict,'name row')
            if set(row)=={'pointer','local'}:
                need(row['local']is True,'explicit local reference tag')
                target=local_row(material,row['pointer'])
                need(type(target)is dict and 'nameId'in target,'actual name-bearing subtree')
                material['names'][i]={'pointer':row['pointer'],'row':copy.deepcopy(target)}
            else:
                need(set(row)=={'pointer','row'},'literal complete name row required')
    return packet


def pack(packet):
    need(type(packet)is dict and type(packet.get('units'))is list,'packet units')
    value=copy.deepcopy(packet)
    for unit in value['units']:
        material=unit['material'];need(type(material.get('names'))is list,'name occurrence inventory')
        for i,row in enumerate(material['names']):
            need(type(row)is dict and set(row)=={'pointer','row'},'exact original name row')
            pointer=row['pointer'];need(type(pointer)is str,'literal pointer')
            if pointer.split('/')[0]in ROOTS:
                target=local_row(material,pointer)
                need(type(target)is dict and 'nameId'in target and canonical(target)==canonical(row['row']),'duplicate subtree must match exactly')
                material['names'][i]={'pointer':pointer,'local':True}
    wire=dict(version=1,kind='lossless-isnad-material-pointers-v1',packet=value)
    need(canonical(unpack(wire))==canonical(packet),'lossless canonical inverse required')
    return wire
