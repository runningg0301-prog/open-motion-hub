"""Run with python3 -m motion_hub from the project root."""
import argparse,json,sys,webbrowser
from . import catalog as c
def batch(ids):
 results=[]
 for uid in dict.fromkeys(ids):
  try:results.append(c.fetch(uid,False))
  except Exception as e:results.append(dict(id=uid,error=str(e)))
 c.build();return results
def preview():
 page=(c.ROOT/'动作库.html').as_uri()
 webbrowser.open(page);return page
def rpc(m):
 if 'id' not in m:return
 resp=dict(jsonrpc='2.0',id=m['id']);p=m.get('params',{});method=m.get('method')
 specs={
 'search_motions':(c.search,'按中英文、来源、时长、格式和缓存状态检索，默认不含静态姿势',dict(query='string',source='string',format='string',category='string',limit='integer',offset='integer',poses='boolean',cached='boolean',min_seconds='number',max_seconds='number')),
 'get_motion':(c.get,'查单条详情和来源',dict(id='string')),
 'fetch_motion':(c.fetch,'校验并缓存一条动作到项目 Clips 目录，写入来源记录',dict(id='string')),
 'motion_stats':(c.stats,'查看索引、来源和本地文件计数',{})}
 if method=='initialize':
  v=p.get('protocolVersion')
  resp['result']=dict(protocolVersion=v if v in ['2024-11-05','2025-03-26','2025-06-18','2025-11-25'] else '2025-06-18',capabilities={'tools':{}},serverInfo=dict(name='open-motion-hub',version='0.1.0'))
 elif method=='ping':resp['result']={}
 elif method=='tools/list':
  resp['result']=dict(tools=[dict(name=k,description=desc,inputSchema=dict(type='object',properties={key:dict(type=t) for key,t in args.items()},additionalProperties=False,required=['id'] if 'id' in args else [])) for k,(_,desc,args) in specs.items()])
 elif method=='tools/call':
  try:
   fn,_,allowed=specs[p['name']];args=p.get('arguments',{})
   if not args.keys()<=allowed.keys():raise ValueError('unknown argument')
   text=c.dumps(fn(**args));error=False
  except Exception as e:text=str(e);error=True
  resp['result']=dict(isError=error,content=[dict(type='text',text=text)])
 else:resp['error']=dict(code=-32601,message='Unknown method')
 return resp
def mcp():
 for line in sys.stdin:
  try:r=rpc(json.loads(line))
  except Exception:r=dict(jsonrpc='2.0',id=None,error=dict(code=-32700,message='Invalid request'))
  if r:print(c.dumps(r),flush=True)
def main():
 p=argparse.ArgumentParser(prog='motion_hub');subs=p.add_subparsers(required=True)
 def cmd(name,fn):
  s=subs.add_parser(name);s.set_defaults(fn=fn);return s
 cmd('stats',c.stats);cmd('build',c.build);cmd('preview',preview);cmd('mcp',mcp)
 for name,fn in [('get',c.get),('fetch',c.fetch)]:cmd(name,fn).add_argument('id')
 from .packs import install
 s=cmd('install',install);s.add_argument('sources',nargs='+');s.add_argument('--folder')
 cmd('batch-fetch',batch).add_argument('ids',nargs='+')
 a=cmd('add',c.add);a.add_argument('path');a.add_argument('title');a.add_argument('--licence',default='未核实');a.add_argument('--category',default='本地动作')
 s=cmd('search',c.search);s.add_argument('query',nargs='?',default='')
 for k in ('source','category','format'):s.add_argument('--'+k)
 for k in ('cached','poses'):s.add_argument('--'+k,action='store_true')
 for k in ('min-seconds','max-seconds'):s.add_argument('--'+k,type=float)
 s.add_argument('--limit',type=int,default=20);s.add_argument('--offset',type=int,default=0)
 a=vars(p.parse_args());fn=a.pop('fn');obj=fn(**a)
 if obj is not None:print(json.dumps(obj,ensure_ascii=False,indent=2))
 if fn is batch and any('error' in i for i in obj):sys.exit(1)
if __name__=='__main__':main()
