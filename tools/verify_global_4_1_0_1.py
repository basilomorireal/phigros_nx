"""Verify locally supplied global 4.1.0.1 files and the loader's address tables."""

import argparse
import hashlib
from pathlib import Path
import re
import struct


HASHES = {
    'libmain.so': '9348cd29bcdec5b677c7124b111a2ebb285bfd6550282619c8fd178f2982eb5d',
    'libunity.so': 'a9bd48c730f223d8001b355a58d91ee2272bea6ba73e890660353a38815001e6',
    'libil2cpp.so': '97c576f40e414124aac69214d74e927229e4c8f3b2cbc56a3329ddab0c0d5a65',
    'libnativeaudioe7.so': '994d86b483b7154f04befecedc6bb30e9de39709238aad45bbc242c4476530d9',
}
METADATA_PATH = 'assets/bin/Data/Managed/Metadata/global-metadata.dat'
METADATA_SHA256 = 'ade18226f94032a99410d063161284fbdda145752122e78f8cc0bba22f24987c'


def verify_file(path, expected):
    with path.open('rb') as stream:
        actual = hashlib.file_digest(stream, 'sha256').hexdigest()
    if actual != expected:
        raise ValueError(f'{path.name}: unsupported SHA256 {actual}')


def data_address(pc, page_instruction, access):
    if page_instruction & 0x9f000000 != 0x90000000:
        raise ValueError('Expected ADRP')
    if page_instruction & 31 != (access >> 5) & 31:
        raise ValueError('Global access uses a different base register')
    immediate = ((page_instruction >> 5) & 0x7ffff) * 4 + ((page_instruction >> 29) & 3)
    if immediate & (1 << 20):
        immediate -= 1 << 21
    page = (pc & ~0xfff) + immediate * 4096
    offset = (access >> 10) & 0xfff
    if access & 0x7f000000 == 0x11000000:
        return page + (offset << (12 if access & (1 << 22) else 0))
    if access & 0x3b000000 == 0x39000000:
        return page + (offset << (access >> 30))
    raise ValueError('Expected ADD or unsigned load/store')


class Elf:
    def __init__(self, data):
        self.data = data
        if len(data) < 64 or data[:6] != b'\x7fELF\x02\x01' or self.unpack('<H', 18)[0] != 183:
            raise ValueError('Expected a little-endian ARM64 ELF')
        self.loads = []
        offset = self.unpack('<Q', 32)[0]
        size, count = self.unpack('<HH', 54)
        if size != 56 or not count:
            raise ValueError('Invalid program header table')
        for index in range(count):
            header = self.unpack('<IIQQQQQQ', offset + index * size)
            kind, flags, file_offset, address, _, file_size, memory_size, _ = header
            if kind == 1:
                if file_size > memory_size or file_offset + file_size > len(data):
                    raise ValueError('Truncated load segment')
                self.loads.append((address, memory_size, file_offset, file_size, flags))
        offset = self.unpack('<Q', 40)[0]
        size, count = self.unpack('<HH', 58)
        if count and size != 64:
            raise ValueError('Invalid section header table')
        self.sections = [self.unpack('<IIQQQQIIQQ', offset + n * size) for n in range(count)]

    def unpack(self, fmt, offset):
        if offset < 0 or offset + struct.calcsize(fmt) > len(self.data):
            raise ValueError('Truncated ELF structure')
        return struct.unpack_from(fmt, self.data, offset)

    def offset(self, address, length=1):
        for start, _, file_offset, file_size, _ in self.loads:
            if start <= address and address + length <= start + file_size:
                return file_offset + address - start
        raise ValueError(f'Address 0x{address:x} is not file-backed')

    def word(self, address):
        return self.unpack('<I', self.offset(address, 4))[0]

    def string(self, address):
        offset = self.offset(address)
        end = self.data.find(b'\0', offset, min(offset + 1024, len(self.data)))
        if end < 0:
            raise ValueError('Unterminated ELF string')
        return self.data[offset:end].decode('ascii')

    def relocations(self):
        result = {}
        for section in self.sections:
            if section[1] == 4:
                if section[9] != 24 or section[5] % 24:
                    raise ValueError('Invalid RELA section')
                for offset in range(section[4], section[4] + section[5], 24):
                    address, info, addend = self.unpack('<QQq', offset)
                    if info & 0xffffffff == 1027:
                        result[address] = addend
        return result

    def natives(self):
        relocs = self.relocations()
        result = {}
        for address, pointer in relocs.items():
            if address + 8 not in relocs or address + 16 not in relocs:
                continue
            try:
                name = self.string(pointer)
                signature = self.string(relocs[address + 8])
            except (ValueError, UnicodeError):
                continue
            if re.fullmatch(r'[A-Za-z_]\w*', name) and signature.startswith('('):
                function = relocs[address + 16]
                self.offset(function, 4)
                if name in result and result[name] != function:
                    raise ValueError(f'Ambiguous JNI method {name}')
                result[name] = function
        return result

    def symbol(self, name):
        for section in self.sections:
            if section[1] == 11:
                if section[9] != 24 or section[5] % 24 or section[6] >= len(self.sections):
                    raise ValueError('Invalid dynamic symbol table')
                strings = self.sections[section[6]]
                for offset in range(section[4], section[4] + section[5], 24):
                    string_offset, _, _, index, address, _ = self.unpack('<IBBHQQ', offset)
                    start = strings[4] + string_offset
                    end = self.data.find(b'\0', start, strings[4] + strings[5])
                    if index and end >= 0 and self.data[start:end] == name.encode():
                        return address
        raise ValueError(f'Missing symbol {name}')


def verify(directory):
    for name, digest in HASHES.items():
        verify_file(directory / name, digest)
    verify_file(directory / METADATA_PATH, METADATA_SHA256)
    unity = Elf((directory / 'libunity.so').read_bytes())
    il2cpp = Elf((directory / 'libil2cpp.so').read_bytes())
    source = Path(__file__).resolve().parents[1] / 'source'
    assets_header = (source / 'phigros_assets.h').read_text()
    runtime_hashes = dict(re.findall(r'\{\s*"([^"]+)",\s*"([0-9a-f]{64})"\s*\}', assets_header))
    if runtime_hashes != HASHES | {METADATA_PATH: METADATA_SHA256}:
        raise ValueError('Runtime fingerprints differ from the verified stock files')
    header = (source / 'nx_patch_phigros.h').read_text()
    table = header.split('PHI_PATCH_WORDS[] = {', 1)[1].split('};', 1)[0]
    patches = re.findall(r'\{\s*(0x[\da-f]+),\s*(0x[\da-f]+),\s*(0x[\da-f]+)\s*\}', table)
    if len(patches) != 23:
        raise ValueError('Expected all 23 allocator patch sites')
    for address, original, _ in patches:
        if unity.word(int(address, 16)) != int(original, 16):
            raise ValueError(f'Allocator instruction mismatch at {address}')
    natives = unity.natives()
    natives['JNI_OnLoad'] = unity.symbol('JNI_OnLoad')
    entries = (source / 'unity_entrypoints.h').read_text()
    for name, address in re.findall(r'^#define\s+OFF_(\w+)\s+(0x[\da-fA-F]+)', entries, re.M):
        if name == 'nativeRestartActivityIndicator':
            if int(address, 16):
                raise ValueError('Absent JNI method must remain disabled')
        elif natives.get(name) != int(address, 16):
            raise ValueError(f'JNI address mismatch for {name}')
    defines = {name: int(value, 16) for name, value in re.findall(
        r'^#define\s+(\w+)\s+(0x[\da-fA-F]+)', header, re.M)}
    anchors = {
        'PHI_IL2CPP_VM_GLOBAL': (0x1b7ef9c, 0x1b7efa4),
        'PHI_IL2CPP_HANDLER_SLOT': (0x1b7e358, 0x1b7e35c),
        'PHI_IL2CPP_HANDLER_FN': (0x1b7ef98, 0x1b7efa0),
        'GC_RETRY_SIGNALS_OFF_PHI': (0x1bfde74, 0x1bfde78),
        'GC_START_ACK_OFF_PHI': (0x1bfde74, 0x1bfde78),
        'GC_SUSPEND_SIG_OFF_PHI': (0x1bfdf10, 0x1bfdf4c),
        'GC_RESTART_SIG_OFF_PHI': (0x1bfe15c, 0x1bfe1b4),
        'GC_ACK_SEM_OFF_PHI': (0x1bfde2c, 0x1bfde30),
        'GC_STOP_COUNT_OFF_PHI': (0x1bfdda0, 0x1bfdda8),
        'GC_THREADS_OFF_PHI': (0x1bfdef8, 0x1bfdf08),
    }
    for name, (page_pc, access_pc) in anchors.items():
        actual = data_address(page_pc, il2cpp.word(page_pc), il2cpp.word(access_pc))
        if defines.get(name) != actual:
            raise ValueError(f'{name}: header does not match disassembly (0x{actual:x})')
    for name, word in [('PHI_PACING_GETTER', 0xa9bf4ffe), ('PHI_FMOD_OUTPUT_SITE', 0x2a1503e1)]:
        if unity.word(defines[name]) != word:
            raise ValueError(f'{name}: patch sentinel mismatch')
    getter = defines.get('PHI_STREAMING_ASSETS_GETTER')
    for name, words in (
        ('PHI_FILE_LOCAL_LOCATION', (0xaa0003e8, 0xf9420800, 0xb4000100, 0xf9400009,
                                     0xaa0303e4, 0xaa0203e3, 0xaa0103e2, 0xf940a525,
                                     0xaa0803e1, 0xd61f00a0, 0xd65f03c0)),
        ('PHI_NATIVE_STRING_ASSIGN', (0xf81d0ffe, 0xa90157f6, 0xa9024ff4, 0x39408008)),
        ('PHI_VIDEO_PROBE_RETURN', (0x2a1803e0, 0x910d43ff, 0xa9464ff4, 0xa94557f6,
                                    0xa9445ff8, 0xa94367fa, 0xa9426ffc, 0xa9417bfd,
                                    0x6cc723e9, 0xd65f03c0)),
        ('PHI_VIDEO_OPEN_RETURN', (0x12000300, 0x910943ff, 0xa9454ff4, 0xa94457f6,
                                   0xa9435ff8, 0xa94267fa, 0xa9416ffc, 0xa8c67bfd,
                                   0xd65f03c0)),
        ('PHI_VIDEO_TRACK_COUNT', (0xaa1303f7, 0xf8420ee8, 0xb9407bf8, 0xf9407508,
                                  0xaa1703e0, 0x2a1803e1, 0xd63f0100)),
        ('PHI_VIDEO_TRACK_INFO', (0xf94037e8, 0xf94002e9, 0x92403f0a, 0xaa1703e0,
                                 0x9b1c215d, 0xb9403ba2, 0xf9407d28, 0x2a1803e1,
                                 0xd63f0100, 0xf94002e8, 0xb9403fa2, 0xaa1703e0,
                                 0x2a1803e1, 0xf9408508, 0xd63f0100, 0xf94002e8,
                                 0x910103a2, 0xaa1703e0, 0x2a1803e1, 0xf9409508,
                                 0xd63f0100)),
    ):
        for index, word in enumerate(words):
            if unity.word(defines[name] + index * 4) != word:
                raise ValueError(f'{name}: video hook instruction mismatch')
    if getter is None:
        raise ValueError('Missing global StreamingAssets getter hook')
    for index, original in enumerate((0xa9bf4ffe, 0xf0004313, 0xf9479e60, 0xb50000a0)):
        if il2cpp.word(getter + index * 4) != original:
            raise ValueError('StreamingAssets getter prologue mismatch')
    il2cpp.symbol('il2cpp_string_new')
    for index, original in enumerate((0xa9424ff4, 0xa94157f6, 0xa8c35ffe, 0xd65f03c0)):
        if il2cpp.word(defines['PHI_BUNDLE_OPTIONS_FAILURE'] + index * 4) != original:
            raise ValueError('Bundle-options failure-path mismatch')
    site = defines['PHI_BUNDLE_OPTIONS_FAILURE']
    for pc in range(0x1d2c400, 0x1d2c67c, 4):
        instruction = il2cpp.word(pc)
        if instruction & 0xfc000000 == 0x14000000:
            offset = instruction & 0x3ffffff
            if offset & 0x2000000:
                offset -= 0x4000000
            if site < pc + offset * 4 < site + 16:
                raise ValueError('Branch enters bundle diagnostic thunk interior')
    if il2cpp.relocations().get(0x418b2e0) != defines['PHI_BUNDLE_OPTIONS_TYPE']:
        raise ValueError('Bundle-options type reference mismatch')
    nativeaudio = Elf((directory / 'libnativeaudioe7.so').read_bytes())
    plugin_header = (source / 'phigros_jni.c').read_text()
    plugin_offsets = dict(re.findall(r'^#define\s+(NA_\w+_OFF)\s+(0x[\da-f]+)', plugin_header, re.M))
    for name, page_pc, access_pc in [
        ('NA_SOURCE_TABLE_OFF', 0x3b58, 0x3b64), ('NA_RATE_OFF', 0x3478, 0x3488),
    ]:
        actual = data_address(page_pc, nativeaudio.word(page_pc), nativeaudio.word(access_pc))
        if int(plugin_offsets[name], 16) != actual:
            raise ValueError(f'{name}: plugin global mismatch')
    print(f'PASS: library identities, {len(patches)} allocator sites, JNI, VM/GC globals, audio/pacing sentinels')
    return unity, il2cpp


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path, help='Directory containing the ARM64 .so files')
    args = parser.parse_args()
    try:
        verify(args.directory)
    except (OSError, ValueError) as error:
        parser.exit(1, f'FAIL: {error}\n')
