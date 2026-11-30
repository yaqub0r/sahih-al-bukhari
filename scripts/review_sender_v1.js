function sha(s){const b=[];for(const c of s){const n=c.codePointAt(0);if(n<128)b.push(n);else if(n<2048)b.push(192|(n>>6),128|(n&63));else if(n<65536)b.push(224|(n>>12),128|((n>>6)&63),128|(n&63));else b.push(240|(n>>18),128|((n>>12)&63),128|((n>>6)&63),128|(n&63));}const len=b.length,bits=len*8;b.push(128);while(b.length%64!==56)b.push(0);for(let i=7;i>=0;i--)b.push(Math.floor(bits/2**(8*i))&255);const H=[],K=[];for(let n=2;K.length<64;n++){let prime=true;for(let d=2;d*d<=n;d++)if(n%d===0){prime=false;break;}if(prime){if(H.length<8)H.push(Math.floor((Math.sqrt(n)%1)*2**32)|0);K.push(Math.floor((Math.cbrt(n)%1)*2**32)|0);}}const R=(n,x)=>(x>>>n)|(x<<(32-n));for(let o=0;o<b.length;o+=64){const w=[];for(let i=0;i<16;i++)w[i]=(b[o+4*i]<<24)|(b[o+4*i+1]<<16)|(b[o+4*i+2]<<8)|b[o+4*i+3];for(let i=16;i<64;i++){const a=w[i-15],z=w[i-2];w[i]=(w[i-16]+(R(7,a)^R(18,a)^(a>>>3))+w[i-7]+(R(17,z)^R(19,z)^(z>>>10)))|0;}let[a,c,d,e,f,g,h,j]=H;for(let i=0;i<64;i++){const t1=(j+(R(6,f)^R(11,f)^R(25,f))+((f&g)^(~f&h))+K[i]+w[i])|0,t2=((R(2,a)^R(13,a)^R(22,a))+((a&c)^(a&d)^(c&d)))|0;j=h;h=g;g=f;f=(e+t1)|0;e=d;d=c;c=a;a=(t1+t2)|0;}const v=[a,c,d,e,f,g,h,j];for(let i=0;i<8;i++)H[i]=(H[i]+v[i])|0;}return{hash:H.map(v=>(v>>>0).toString(16).padStart(8,'0')).join(''),bytes:len};}function strict(v){if(v===null||typeof v==='string'||typeof v==='boolean'){if(typeof v==='string')for(let i=0;i<v.length;i++){let n=v.charCodeAt(i);if(n>=0xD800&&n<=0xDBFF){if(++i>=v.length||v.charCodeAt(i)<0xDC00||v.charCodeAt(i)>0xDFFF)throw Error('SURROGATE');}else if(n>=0xDC00&&n<=0xDFFF)throw Error('SURROGATE');}return v;}if(typeof v==='number'){if(!Number.isFinite(v))throw Error('NONFINITE');return v;}if(Array.isArray(v)){if(Object.keys(v).length!==v.length)throw Error('SPARSE_OR_EXTRA_ARRAY_KEYS');return Array.from(v,strict);}if(typeof v==='object'&&Object.getPrototypeOf(v)===Object.prototype){if(Object.getOwnPropertySymbols(v).length)throw Error('SYMBOL_KEYS');let o=Object.create(null);for(let k of Object.keys(v).sort()){const d=Object.getOwnPropertyDescriptor(v,k);if(!Object.hasOwn(d,'value'))throw Error('ACCESSOR_NOT_DATA');o[k]=strict(d.value);}return o;}throw Error('NON_JSON_VALUE');}function raw(v){return JSON.stringify(strict(v))+'\n';}function utf8(s){let r=[];for(let c of s){let n=c.codePointAt(0);if(n<128)r.push(n);else if(n<2048)r.push(192|(n>>6),128|(n&63));else if(n<65536)r.push(224|(n>>12),128|((n>>6)&63),128|(n&63));else r.push(240|(n>>18),128|((n>>12)&63),128|((n>>6)&63),128|(n&63));}return r;}function base64(v){const a='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/';let r='';for(let i=0;i<v.length;i+=3){let n=(v[i]<<16)|((v[i+1]||0)<<8)|(v[i+2]||0);r+=a[(n>>>18)&63]+a[(n>>>12)&63]+(i+1<v.length?a[(n>>>6)&63]:'=')+(i+2<v.length?a[n&63]:'=');}return r;}function quote(s){if(typeof s!=='string'||/[\r\n\0]/.test(s))throw Error('ARGUMENT');return"'"+s.replace(/'/g,"''")+"'";}
function plan(value,jobRef,writer){
  if(!/^D:[\\/]Codex[\\/]Bukhari[\\/]/.test(jobRef.path)||!/^[0-9a-f]{64}$/.test(jobRef.sha256))throw Error('JOB_REFERENCE');
  const text=raw(value),meta=sha(text);if(meta.bytes>55000)throw Error('DRAFT_CAP');
  const common="& 'C:/Users/yaqub/AppData/Local/Python/bin/python3.14.exe' -X utf8 "+quote(writer);
  const tail=' --job '+quote(jobRef.path)+' --sha256 '+jobRef.sha256;
  let parts=[],part='',used=0;
  for(const c of text){const n=utf8(c).length;if(used+n>3072){parts.push(part);part='';used=0;}part+=c;used+=n;}
  if(part)parts.push(part);
  let commands=[],offset=0,prefix='';
  for(const p of parts){commands.push(common+' append'+tail+' --total '+meta.bytes+' --final-sha '+meta.hash+' --offset '+offset+' --prefix-sha '+sha(prefix).hash+' --data '+base64(utf8(p)));offset+=utf8(p).length;prefix+=p;}
  commands.push(common+' commit'+tail);if(commands.some(c=>c.length>8000))throw Error('COMMAND_LIMIT');
  return {commands,bytes:meta.bytes,sha256:meta.hash};
}
async function send(p,exec,emit){
  let last;
  for(const cmd of p.commands){const r=await exec({cmd,workdir:'D:/Codex/Bukhari',sandbox_permissions:'require_escalated',max_output_tokens:500});
    if(r.session_id||r.exit_code!==0){emit(r);throw Error('TRANSPORT_HOLD_STOP');}last=r.output;
  }
  emit(last);
}
if(typeof module!=='undefined')module.exports={sha,raw,utf8,base64,plan};
