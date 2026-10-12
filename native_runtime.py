"""Use app-local MSVC libraries instead of silently relying on the host."""
import ctypes
import os
from pathlib import Path

_HANDLES = []


def prepare(root):
    python = Path(root) / 'runtime/python'
    if os.name != 'nt' or not (python / 'python.exe').is_file():
        return
    libraries = python / 'Lib/site-packages/faiss_cpu.libs'
    for directory in (python, libraries):
        if directory.is_dir():
            _HANDLES.append(os.add_dll_directory(str(directory)))
    for file in (python / 'vcruntime140.dll', python / 'vcruntime140_1.dll',
                 libraries / 'msvcp140.dll', libraries / 'vcomp140.dll'):
        if not file.is_file():
            raise RuntimeError(f'Bundled native runtime missing: {file}. Reinstall the offline package.')
        _HANDLES.append(ctypes.WinDLL(str(file), winmode=0x1100))


def module_path(name):
    if os.name != 'nt':
        return None
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.GetModuleHandleW.argtypes = [ctypes.c_wchar_p]
    kernel.GetModuleHandleW.restype = ctypes.c_void_p
    kernel.GetModuleFileNameW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_uint]
    handle = kernel.GetModuleHandleW(name)
    if not handle:
        return None
    buffer = ctypes.create_unicode_buffer(32768)
    if not kernel.GetModuleFileNameW(handle, buffer, len(buffer)):
        raise ctypes.WinError(ctypes.get_last_error())
    return Path(buffer.value).resolve()
