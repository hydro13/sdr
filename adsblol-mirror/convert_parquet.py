"""
Turn days of the adsb.lol archive copy into Parquet files that can be searched.

    python convert_parquet.py E:/adsblol

For each complete day it writes, next to the original files:

    parquet/positions/2026-12-30.parquet   every position, sorted by aircraft and time
    parquet/aircraft/2026-12-30.parquet    registration, type and owner per aircraft

Because of the order, a question about some aircraft only reads a small part of
each file. Read them with DuckDB, pandas, Polars, or anything else that knows
Parquet; see README.md for examples.
"""

import argparse
import gzip
import io
import multiprocessing
import os
import re
import shutil
import sys
import tarfile
import tempfile
import time
from datetime import date
from pathlib import Path
from typing import Iterator, List, Tuple

import orjson
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from mirror_adsblol import SUMS, log

POSITIONS = pa.schema([
    ('icao', pa.string()),              # as in the archive: lower case, ~ before it when not a real ICAO address
    ('time', pa.timestamp('ms', 'UTC')),
    ('lat', pa.float32()), ('lon', pa.float32()),
    ('altitude', pa.int32()),           # ft for standard pressure; null on the ground or when unknown
    ('on_ground', pa.bool_()),
    ('speed', pa.int16()),              # kt over the ground
    ('track', pa.int16()),              # degrees; on the ground the heading
    ('climb', pa.int32()),              # ft/min
    ('altitude_geom', pa.int32()),      # ft above the WGS84 ellipsoid
    ('callsign', pa.string()), ('squawk', pa.string()),
    ('qnh', pa.float32()),              # hPa set by the crew
    ('source', pa.string()),            # adsb_icao, mlat, adsc, ...
    ('flags', pa.int16()),              # as in the archive: 1 after a gap, 2 start of a new flight
])
AIRCRAFT = pa.schema([
    ('icao', pa.string()), ('registration', pa.string()), ('type', pa.string()), ('type_name', pa.string()),
    ('owner', pa.string()), ('year', pa.string()), ('military', pa.bool_()), ('positions', pa.int32()),
])
TRACE = re.compile(r'traces/../trace_full_(~?[0-9a-f]{6})\.json$')
BUCKETS = 32                            # parts that fit in memory one by one
ROW_GROUP = 200_000
TEMPORARY = 'adsblol-parquet-'
BATCH = 4_000_000                       # bytes of compressed traces per task


class Pieces(io.RawIOBase):
    """The files of a day as one file."""

    def __init__(self, paths: List[Path]):
        self.files = [open(path, 'rb') for path in paths]
        self.sizes = [path.stat().st_size for path in paths]
        self.position = 0

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.position

    def seek(self, offset, whence=io.SEEK_SET):
        self.position = offset + {io.SEEK_SET: 0, io.SEEK_CUR: self.position, io.SEEK_END: sum(self.sizes)}[whence]
        return self.position

    def readinto(self, buffer):
        start = self.position
        for file, size in zip(self.files, self.sizes):
            if start < size:
                file.seek(start)
                count = file.readinto(memoryview(buffer)[:size - start])
                self.position += count
                return count
            start -= size
        return 0

    def close(self):
        for file in self.files:
            file.close()
        super().close()


def traces(folder: Path) -> Iterator[List[bytes]]:
    """Trace files of a day, in batches."""
    batch, size = [], 0
    with Pieces(sorted(path for path in folder.glob('*.tar*') if path.suffix != '.part')) as file:
        with tarfile.open(fileobj=io.BufferedReader(file, 1 << 20), mode='r:') as archive:
            for member in archive:
                archive.members = []    # tarfile remembers all of them otherwise
                if not TRACE.search(member.name):
                    continue
                batch.append(archive.extractfile(member).read())
                size += member.size
                if size >= BATCH:
                    yield batch
                    batch, size = [], 0
    if batch:
        yield batch


def bucket_of(icao: str) -> int:
    """In the order of the alphabet, so buckets can be written one after the other."""
    return BUCKETS - 1 if icao[0] == '~' else int(icao[:2], 16) * (BUCKETS - 1) // 256


def whole(value):
    return None if value is None else round(value)


def parse(batch: List[bytes]) -> Tuple[dict, bytes]:
    """Positions per bucket, and the aircraft, of some trace files."""
    columns = {}
    aircraft = []
    for data in batch:
        trace = orjson.loads(gzip.decompress(data) if data[:2] == b'\x1f\x8b' else data)
        icao, start = trace['icao'], trace['timestamp']
        rows = columns.setdefault(bucket_of(icao), [[] for _ in POSITIONS])
        callsign = squawk = qnh = None
        for entry in trace['trace']:
            details = entry[8]
            if details:
                callsign = (details.get('flight') or '').strip() or callsign
                squawk = details.get('squawk') or squawk
                qnh = details.get('nav_qnh')
            altitude = entry[3]
            ground = altitude == 'ground'
            values = (icao, round((start + entry[0]) * 1000), entry[1], entry[2],
                      None if ground else whole(altitude), ground, whole(entry[4]), whole(entry[5]),
                      whole(entry[7]), whole(entry[10]) if len(entry) > 10 else None, callsign, squawk, qnh,
                      entry[9] if len(entry) > 9 else None, entry[6])
            for column, value in zip(rows, values):
                column.append(value)
        year = trace.get('year')
        aircraft.append({
            'icao': icao, 'registration': trace.get('r'), 'type': trace.get('t'), 'type_name': trace.get('desc'),
            'owner': trace.get('ownOp'), 'year': None if year is None else str(year),
            'military': bool(trace.get('dbFlags', 0) & 1), 'positions': len(trace['trace'])})

    def pack(table: pa.Table) -> bytes:
        sink = pa.BufferOutputStream()
        with pa.ipc.new_stream(sink, table.schema) as writer:
            writer.write_table(table)
        return sink.getvalue().to_pybytes()

    return ({bucket: pack(pa.table([pa.array(column, field.type) for column, field in zip(rows, POSITIONS)],
                                   schema=POSITIONS)) for bucket, rows in columns.items()},
            pack(pa.Table.from_pylist(aircraft, schema=AIRCRAFT)))


def unpack(data: bytes) -> pa.Table:
    return pa.ipc.open_stream(data).read_all()


def go_second():
    """Leave the processor to other programs, such as a receiver."""
    if sys.platform == 'win32':
        import ctypes
        kernel = ctypes.windll.kernel32
        kernel.GetCurrentProcess.restype = ctypes.c_void_p
        kernel.SetPriorityClass(ctypes.c_void_p(kernel.GetCurrentProcess()), 0x4000)   # below normal
    else:
        os.nice(10)


def convert_day(folder: Path, output: Path, workers: int, scratch: Path = None) -> int:
    """Write the two files of a day and return the number of positions."""
    name = f'{folder.name}.parquet'
    for kind in ('positions', 'aircraft'):
        (output / kind).mkdir(parents=True, exist_ok=True)
    temporary = Path(tempfile.mkdtemp(prefix=TEMPORARY, dir=scratch))
    try:
        buckets, aircraft = {}, []
        with multiprocessing.Pool(workers, go_second) as pool:
            # Not more in memory than the workers can take on
            waiting, source = [], traces(folder)
            for batch in source:
                waiting.append(pool.apply_async(parse, (batch,)))
                while len(waiting) > 2 * workers:
                    collect(waiting.pop(0).get(), buckets, aircraft, temporary)
            for result in waiting:
                collect(result.get(), buckets, aircraft, temporary)
        for writer, sink in buckets.values():
            writer.close()
            sink.close()

        count = 0
        part = output / 'positions' / f'{name}.part'
        with pq.ParquetWriter(part, POSITIONS, compression='zstd', compression_level=6,
                              use_dictionary=['icao', 'callsign', 'squawk', 'source', 'qnh'],
                              column_encoding={
                                  'lat': 'BYTE_STREAM_SPLIT', 'lon': 'BYTE_STREAM_SPLIT',
                                  **{column: 'DELTA_BINARY_PACKED' for column in (
                                      'time', 'altitude', 'speed', 'track', 'climb', 'altitude_geom', 'flags')}},
                              sorting_columns=[pq.SortingColumn(0), pq.SortingColumn(1)]) as writer:
            for bucket in sorted(buckets):
                with pa.OSFile(str(temporary / f'{bucket}.arrow')) as stream:
                    table = pa.ipc.open_stream(stream).read_all()
                    table = table.take(pc.sort_indices(table, [('icao', 'ascending'), ('time', 'ascending')]))
                writer.write_table(table, row_group_size=ROW_GROUP)
                count += table.num_rows
                del table
        table = pa.concat_tables(aircraft).sort_by('icao')
        pq.write_table(table, output / 'aircraft' / name, compression='zstd')
        part.replace(output / 'positions' / name)      # last, so its presence means the day is complete
        return count
    finally:
        shutil.rmtree(temporary, ignore_errors=True)


def collect(result, buckets: dict, aircraft: list, temporary: Path):
    parts, found = result
    for bucket, data in parts.items():
        if bucket not in buckets:
            sink = pa.OSFile(str(temporary / f'{bucket}.arrow'), 'wb')
            buckets[bucket] = (pa.ipc.new_stream(sink, POSITIONS), sink)
        buckets[bucket][0].write_table(unpack(data))
    aircraft.append(unpack(found))


def main():
    parser = argparse.ArgumentParser(description='Turn days of the adsb.lol archive copy into Parquet files.')
    parser.add_argument('source', type=Path, help='folder of mirror_adsblol.py')
    parser.add_argument('first', type=date.fromisoformat, nargs='?', default=date.min, help='day as YYYY-MM-DD')
    parser.add_argument('last', type=date.fromisoformat, nargs='?', help='last day, without it: the first, or all')
    parser.add_argument('--workers', type=int, default=3)
    parser.add_argument('--scratch', type=Path, help='folder for about 8 GB of temporary files')
    parser.add_argument('--log', help='write to the end of this file instead of the screen')
    options = parser.parse_args()
    if options.log:
        sys.stdout = sys.stderr = open(options.log, 'a', encoding='utf-8')
    if not options.source.is_dir():
        sys.exit(f'{options.source} does not exist. Is the disk connected?')
    go_second()
    last = options.last or (date.max if options.first == date.min else options.first)
    # Left behind when the computer stopped halfway
    for folder in Path(options.scratch or tempfile.gettempdir()).glob(f'{TEMPORARY}*'):
        shutil.rmtree(folder, ignore_errors=True)
    output = options.source / 'parquet'
    days = [path.parent for path in options.source.glob(f'*/*/{SUMS}')
            if options.first.isoformat() <= path.parent.name <= last.isoformat()
            and not (output / 'positions' / f'{path.parent.name}.parquet').exists()]
    for folder in sorted(days, reverse=True):
        began = time.monotonic()
        count = convert_day(folder, output, options.workers, options.scratch)
        size = (output / 'positions' / f'{folder.name}.parquet').stat().st_size
        log(f'{folder.name}: {count / 1e6:.1f} million positions, {size / 1e9:.2f} GB, '
            f'in {(time.monotonic() - began) / 60:.0f} minutes')


if __name__ == '__main__':
    main()
