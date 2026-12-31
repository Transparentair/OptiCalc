"""用子进程记录真实测试和 Qt 缩放验证，生成可复查的文本日志。"""
import os,sys,subprocess,platform,time
from pathlib import Path
from importlib.metadata import version

def run()->None:
    """验证开发机模块与界面，非零返回码终止流程。"""
    with Path('docs/tests.txt').open('w',encoding='utf8') as log:
        print(platform.platform(),sys.version,file=log)
        for package in ('PySide6-Essentials','numpy','scipy','pyqtgraph','pytest','pyinstaller'):
            print(package,version(package),file=log)
        for scale in [None,'1','1.25','1.5','1.75','2']:
            args=['main.py','--verify'] if scale else ['-m','pytest','-v','-rs']
            env=os.environ.copy()
            env['PYTHONUTF8']='1'
            if scale:env['QT_SCALE_FACTOR']=scale
            start=time.monotonic()
            print('QT_SCALE_FACTOR',scale,args,file=log,flush=True)
            r=subprocess.run([sys.executable,*args],stdout=log,stderr=subprocess.STDOUT,env=env,timeout=90 if scale else 240)
            print('exit',r.returncode,'elapsed',round(time.monotonic()-start,3),'s',file=log,flush=True)
            r.check_returncode()

if __name__=='__main__':run()
