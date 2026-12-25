"""Bounded session archive, with independently recorded permanent logs."""
from collections import OrderedDict, deque
from pathlib import Path
import struct
import shutil
import os


class PortLogStorage:
    PAGE = 1000
    MAX_BYTES = 8 * 1024 * 1024
    INDEX = struct.Struct('<QQ')

    def __init__(self, directory, archive_limit=100*1024**2):
        self.directory = Path(directory)
        self.directory.mkdir(exist_ok=True)
        self.archive_limit = archive_limit
        self.recording = None
        self.record_paused = False
        self.record_size = 0
        self.record_error = None
        self.clear()

    def clear(self):
        for pattern in ('.port_history_*.tmp', '.port_history_*.idx', '.port_history.tmp', '.port_history.idx'):
            for path in self.directory.glob(pattern):
                path.unlink()
        self.segments = deque()
        self.serial = 0
        self.recent = []
        self.recent_bytes = self.archived = self.archive_bytes = self.first_id = 0
        self.cache = OrderedDict()

    def __len__(self):
        return self.archived + len(self.recent)

    def _drop(self):
        path, idx, size, count = self.segments[0]
        path.unlink()
        idx.unlink()
        self.segments.popleft()
        self.archive_bytes -= size
        self.archived -= count
        self.first_id += count
        self.cache.clear()

    def set_limit(self, limit):
        if limit < 5:
            raise ValueError('Invalid archive limit')
        self.archive_limit = limit
        while self.segments and (self.archive_bytes > limit or len(self.segments)>5):
            self._drop()

    def append(self, timestamp, direction, message):
        line = f'[{timestamp}] [{direction.upper()}] {message}'.replace('\r', r'\r').replace('\n', r'\n').encode('utf-8') + b'\n'
        if self.recording is not None and not self.record_paused:
            try:
                self.recording.write(line)
            except OSError as exc:
                self.record_error = str(exc)
                try:
                    self.stop_recording()
                except OSError:
                    pass
        self.recent.append(line)
        self.recent_bytes += len(line)
        while len(self.recent) >= 3*self.PAGE or self.recent_bytes > self.MAX_BYTES:
            self.flush(min(self.PAGE, len(self.recent)))

    def flush(self, count=None):
        count = len(self.recent) if count is None else min(count,len(self.recent))
        for _ in range(count):
            line = self.recent[0]
            # Oversize individual records cannot fit the archive; discard older history
            # as well to keep the logical sequence contiguous.
            if len(line)>self.archive_limit:
                while self.segments:
                    self._drop()
                self.first_id += 1
            else:
                cap = max(self.archive_limit//5, len(line))
                if not self.segments or self.segments[-1][2]+len(line)>cap:
                    while len(self.segments)>=5:
                        self._drop()
                    self.serial += 1
                    path = self.directory / f'.port_history_{self.serial}.tmp'
                    idx = path.with_suffix('.idx')
                    path.touch(); idx.touch()
                    self.segments.append([path,idx,0,0])
                while self.archive_bytes+len(line)>self.archive_limit and len(self.segments)>1:
                    self._drop()
                seg = self.segments[-1]
                path,idx,size,n = seg
                with path.open('r+b') as data, idx.open('r+b') as index:
                    data.seek(size); index.seek(n*self.INDEX.size)
                    try:
                        data.write(line); index.write(self.INDEX.pack(size,len(line)))
                        data.flush(); index.flush()
                    except OSError:
                        data.truncate(size); index.truncate(n*self.INDEX.size)
                        raise
                seg[2]+=len(line); seg[3]+=1
                self.archived+=1; self.archive_bytes+=len(line)
                self.cache.pop((path,n//self.PAGE),None)
            self.recent_bytes-=len(line)
            del self.recent[0]

    def line(self,row):
        if not 0<=row<len(self): return ''
        if row>=self.archived:
            return self.recent[row-self.archived].decode('utf-8').rstrip('\n')
        for path,idx,size,n in self.segments:
            if row>=n:
                row-=n; continue
            page=row//self.PAGE; key=(path,page)
            if key not in self.cache:
                start=page*self.PAGE
                with idx.open('rb') as index,path.open('rb') as data:
                    index.seek(start*self.INDEX.size)
                    offset,_=self.INDEX.unpack(index.read(self.INDEX.size))
                    data.seek(offset)
                    self.cache[key]=[data.readline() for _ in range(min(self.PAGE,n-start))]
                while len(self.cache)>3 or (len(self.cache)>1 and sum(len(s) for p in self.cache.values() for s in p)>self.MAX_BYTES):
                    self.cache.popitem(last=False)
            self.cache.move_to_end(key)
            return self.cache[key][row%self.PAGE].decode('utf-8').rstrip('\n')
        return ''

    def start_recording(self,target):
        if self.recording is not None: raise RuntimeError('Already recording')
        target=Path(target)
        out=target.open('xb')
        try:
            for path,_,_,_ in self.segments:
                with path.open('rb') as inp: shutil.copyfileobj(inp,out,65536)
            out.writelines(self.recent)
            out.flush()
        except BaseException:
            out.close(); target.unlink(); raise
        self.recording=out
        self.record_paused=False
        self.record_size=os.fstat(out.fileno()).st_size
        self.record_error=None

    def refresh_record_size(self):
        if self.recording is not None:
            self.recording.flush()
            self.record_size = os.fstat(self.recording.fileno()).st_size
        return self.record_size

    def toggle_record_pause(self):
        if self.recording is None:
            return
        self.refresh_record_size()
        self.record_paused = not self.record_paused

    def stop_recording(self):
        out,self.recording=self.recording,None
        self.record_paused=False
        if out is not None:
            try:
                out.flush()
                self.record_size=os.fstat(out.fileno()).st_size
            finally:
                out.close()
