"""Optional Windows RAM guard for a new, explicitly requested timing run."""
import ctypes,sys,time
from pathlib import Path
import model,patient,race,contrast

def available():
    if sys.platform!='win32':raise OSError('Windows only')
    class Status(ctypes.Structure):
        _fields_=[('length',ctypes.c_uint32),('percent',ctypes.c_uint32),
                  ('total',ctypes.c_uint64),('free',ctypes.c_uint64),('others',ctypes.c_uint64*5)]
    info=Status();info.length=ctypes.sizeof(info)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(info)):raise ctypes.WinError()
    return info.free//1048576

def wait_for_memory(root,floor,read=available,sleep=time.sleep,attempts=30):
    for i in range(attempts):
        if (root/'STOP').exists():raise RuntimeError('STOP')
        if read()>=floor:return
        if i==0:print('Waiting for free RAM',floor,'MiB',flush=True)
        sleep(2)
    raise RuntimeError('Low RAM: paused before model request. Replay remains available.')

def run(root,task,floor):
    if floor<=0:raise ValueError('expected positive free MiB')
    class MonitoredPath(type(root)):
        def open(self,*args,**kwargs):
            if self.suffix=='.attempt':wait_for_memory(root,floor)
            return super().open(*args,**kwargs)
    selected={'paired':race,'contrast':contrast}[task]
    wait_for_memory(root,floor)
    old=model.request
    try:
        model.request=patient.request
        return selected.run(MonitoredPath(root),True)
    finally:model.request=old

if __name__=='__main__':
    if len(sys.argv)==1:print('Available MiB',available())
    else:run(Path(sys.argv[2]),sys.argv[1],int(sys.argv[3]))
